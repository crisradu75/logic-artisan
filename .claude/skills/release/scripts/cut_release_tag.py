#!/usr/bin/env python3
"""Check a release commit, then create and push its `cla--v<version>` tag.

WHY THIS EXISTS. A Claude Code cloud session cannot push a tag, so
`.github/workflows/release-tag.yml` runs this on GitHub's side when `/release`
Step 4 starts it. A published tag is never moved, and anyone who can start the
workflow can name any commit, so every condition is checked here, by the copy of
this script on the default branch, rather than trusted to the caller.

The commit is read with `git show` and `git diff`; it is never checked out.
The caller must have fetched the remote's branches (`fetch-depth: 0`).

THE TAG IS CREATED ONLY WHEN:

  - the commit is the head of `release/<version>` on the remote, where
    `<version>` is what its plugin manifest says;
  - all five copies of the version agree at that commit;
  - the version is higher than the default branch's;
  - it differs from the default branch only in the files a release commit edits,
    and in the five version files only by the version itself, so unreviewed work
    cannot ride into a tag;
  - the remote has no tag of that name. One already on this same commit is a
    success, so a run whose answer was lost can be started again.

EXIT CONTRACT:

    0  the tag is on the remote at this commit (or, without `--push`, would be)
    1  refused: a condition does not hold; the reason is printed, nothing pushed
    2  could not check or could not push; whether the tag exists is then for
       `check_catalog_tags.py --expect` to say

On GitHub the reason for a 1 or 2 is also written as an `::error::` annotation,
which `/release` can read over REST.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_CANNOT_RUN = 2

GIT_TIMEOUT = 120

MANIFESTS = (
    ".claude/plugins/cla/.claude-plugin/plugin.json",
    ".claude/plugins/cla/plugin.json",
)
CATALOGS = (
    ".claude-plugin/marketplace.json",
    ".github/plugin/marketplace.json",
)
RELEASE_LINE_FILE = "CLAUDE.md"
# What `/release` Step 3 commits: the five version files, the changelog, the stamp.
RELEASE_FILES = frozenset(
    (*MANIFESTS, *CATALOGS, RELEASE_LINE_FILE, "CHANGELOG.md", "cla.io/setup-stamp.json")
)

_SHA = re.compile(r"[0-9a-f]{40}")
_VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
_RELEASE_LINE = re.compile(r"\*\*Current release: `([^`]+)`")


class Refused(Exception):
    """A condition for the tag does not hold."""


class Unchecked(Exception):
    """git could not answer; never a pass."""


def git(root: Path, *args: str) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True,
            encoding="utf-8", errors="replace", env=env, timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unchecked(f"`git {args[0]}` did not run: {exc}") from None
    if r.returncode != 0:
        raise Unchecked(f"`git {' '.join(args)}` exited {r.returncode}: {r.stderr.strip()}")
    return r.stdout


def _text_at(root: Path, commit: str, path: str) -> str:
    if not git(root, "ls-tree", commit, "--", path):
        raise Refused(f"{path} is missing at {commit[:12]}")
    return git(root, "show", f"{commit}:{path}")


def _json_at(root: Path, commit: str, path: str) -> dict:
    try:
        data = json.loads(_text_at(root, commit, path))
    except ValueError as exc:
        raise Refused(f"{path} at {commit[:12]} is not JSON: {exc}") from None
    if not isinstance(data, dict):
        raise Refused(f"{path} at {commit[:12]} is not a JSON object")
    return data


def _parse(version: object, where: str) -> tuple[int, ...]:
    match = _VERSION.fullmatch(version) if isinstance(version, str) else None
    if not match:
        raise Refused(f"{where} holds {version!r}, which is not an x.y.z version")
    return tuple(int(part) for part in match.groups())


def _catalog_ref(root: Path, commit: str, path: str) -> object:
    plugins = _json_at(root, commit, path).get("plugins")
    entries = [p for p in plugins if isinstance(p, dict) and p.get("name") == "cla"] \
        if isinstance(plugins, list) else []
    if len(entries) != 1 or not isinstance(entries[0].get("source"), dict):
        raise Refused(f"{path} at {commit[:12]} does not hold exactly one `cla` entry with a source")
    return entries[0]["source"].get("ref")


def agreed_version(root: Path, commit: str) -> str:
    """The version at `commit`, once all five copies hold it."""
    version = _json_at(root, commit, MANIFESTS[0]).get("version")
    _parse(version, MANIFESTS[0])
    line = _RELEASE_LINE.search(_text_at(root, commit, RELEASE_LINE_FILE))
    copies = {
        MANIFESTS[1]: (_json_at(root, commit, MANIFESTS[1]).get("version"), version),
        RELEASE_LINE_FILE: (line.group(1) if line else None, f"cla--v{version}"),
    }
    for path in CATALOGS:
        copies[path] = (_catalog_ref(root, commit, path), f"cla--v{version}")
    wrong = [f"{path} holds {got!r}" for path, (got, want) in copies.items() if got != want]
    if wrong:
        raise Refused(f"{MANIFESTS[0]} says {version}, but {'; '.join(wrong)}")
    return str(version)


def only_the_version_changed(root: Path, fork: str, commit: str, version: str) -> None:
    """Refuse when a version file differs from `fork` by anything but the version.

    These files ship or steer sessions (a manifest can declare hooks), so a name
    on the release's file list is not enough.
    """
    old = _json_at(root, fork, MANIFESTS[0]).get("version")
    shapes = {
        **dict.fromkeys(MANIFESTS, '"version": "{}"'),
        **dict.fromkeys(CATALOGS, '"ref": "cla--v{}"'),
        RELEASE_LINE_FILE: "**Current release: `cla--v{}`",
    }
    for path, shape in shapes.items():
        # The mode comes first: a file turned into a symlink keeps the same text.
        modes = [git(root, "ls-tree", at, "--", path).split(" ", 1)[0] for at in (fork, commit)]
        if modes[0] != modes[1]:
            raise Refused(f"{path} changes its file mode from {modes[0]} to {modes[1]}")
        before = _text_at(root, fork, path)
        if before.replace(shape.format(old), shape.format(version), 1) != _text_at(root, commit, path):
            raise Refused(f"{path} changes more than the version from {old} to {version}")


def remote_refs(root: Path, remote: str, *names: str) -> dict[str, str]:
    refs: dict[str, str] = {}
    for line in git(root, "ls-remote", remote, *names).splitlines():
        sha, _, name = line.partition("\t")
        refs[name] = sha
    return refs


def check(root: Path, commit: str, remote: str, base: str) -> tuple[str, bool]:
    """`(tag, already published on this commit)`. Raises Refused or Unchecked."""
    if not _SHA.fullmatch(commit):
        raise Refused("--commit must be a full 40-character lowercase sha")
    git(root, "cat-file", "-e", f"{commit}^{{commit}}")
    version = agreed_version(root, commit)
    tag = f"cla--v{version}"
    branch_ref = f"refs/heads/release/{version}"
    base_ref = f"refs/heads/{base}"
    tag_ref = f"refs/tags/{tag}"
    refs = remote_refs(root, remote, branch_ref, base_ref, tag_ref, f"{tag_ref}^{{}}")

    if tag_ref in refs:
        # An annotated tag's own sha is the tag object; `^{}` is the commit it marks.
        at = refs.get(f"{tag_ref}^{{}}", refs[tag_ref])
        if at == commit:
            return tag, True
        raise Refused(f"{tag} is already published on {at}; a published tag is never moved")
    if refs.get(branch_ref) != commit:
        raise Refused(
            f"release/{version} on {remote} is at {refs.get(branch_ref, 'no commit')}, not {commit}")
    if base_ref not in refs:
        raise Unchecked(f"{remote} has no branch {base}")
    base_sha = refs[base_ref]

    base_version = _json_at(root, base_sha, MANIFESTS[0]).get("version")
    if _parse(version, "the release") <= _parse(base_version, f"{base}'s {MANIFESTS[0]}"):
        raise Refused(f"{version} is not higher than {base}'s {base_version}")
    fork = git(root, "merge-base", base_sha, commit).strip()
    changed = git(root, "diff", "--name-only", "--no-renames", "-z", fork, commit).split("\0")
    extra = sorted(path for path in changed if path and path not in RELEASE_FILES)
    if extra:
        raise Refused(f"the release changes files a release commit does not: {', '.join(extra)}")
    only_the_version_changed(root, fork, commit, version)
    return tag, False


def report(message: str) -> None:
    print(f"cut_release_tag: {message}")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        # GitHub ends an annotation at a newline, so the rest is escaped as it documents.
        escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error::{escaped}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--commit", required=True, help="full sha of the release PR's head")
    parser.add_argument("--push", action="store_true",
                        help="create and push the tag; without it, only check")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[4]))
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--base", default="main", help="default branch (default: main)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        tag, published = check(root, args.commit, args.remote, args.base)
        if published:
            print(f"cut_release_tag: {tag} is already on {args.remote} at {args.commit}")
            return EXIT_OK
        if not args.push:
            print(f"cut_release_tag: {tag} can be cut at {args.commit} (nothing pushed)")
            return EXIT_OK
        git(root, "tag", "-a", tag, "-m", f"cla {tag.removeprefix('cla--v')}", args.commit)
        # No force: the remote refuses this push if the tag appeared meanwhile.
        git(root, "push", args.remote, f"refs/tags/{tag}")
    except Refused as exc:
        report(f"REFUSED: {exc}")
        return EXIT_REFUSED
    except Unchecked as exc:
        report(f"NOT DONE: {exc}")
        return EXIT_CANNOT_RUN
    print(f"cut_release_tag: pushed {tag} at {args.commit}")
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
