"""Read GitHub for the plugin's shipped checks: the one place that decides what an answer means.

Every read goes through `gh api`, because a cloud session refuses the GraphQL calls behind `gh pr`
and `gh repo`. The only other `gh` command used is `gh browse -n`, which prints the address of the
repository `gh` itself resolves for a checkout, host included. `gh auth status` is never asked: it
can call a working sign-in invalid.

A read ends in one of three ways, and each caller maps them to its own exit code or warning:

- **an answer**: checked field by field, so a missing or wrongly typed one is never read as "no";
- **`NotFound`**: GitHub says there is none;
- **`NotChecked`**: anything else (a refusal, a limit, a timeout, unreadable output), with a reason.

A 404 alone is not "there is none", because GitHub also answers 404 for what the sign-in may not
see. `Reader.pull` settles it by listing the repository's pull requests.

Query values are passed as `-X GET -f key=value`, never in the route: a `gh.cmd` shim on Windows
refuses an argument holding `&` (`_proc.cmd_shim_refusal`). Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, NamedTuple

sys.dont_write_bytecode = True
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import _proc  # noqa: E402

PAGE = 100
MAX_PAGES = 10
CALL_TIMEOUT = 60.0

_NAME = r"[A-Za-z0-9_.-]+"
_REPO_URL = re.compile(rf"https?://([A-Za-z0-9.-]+(?::\d+)?)/({_NAME})/({_NAME})/?")
# What git pushes to: a URL with a scheme and a host, or `[user@]host:path`. Only the last two path
# parts count, so a proxy's prefix does not matter. A Windows path with a drive letter is neither.
_PUSH_URL = re.compile(rf"(?:(?:https?|ssh|git)://[^/]+/|(?:[^/@:\\]+@)?[^/@:\\]{{2,}}:(?!//))(?:[^\\]*/)?({_NAME})/({_NAME})/?")
_HTTP_STATUS = re.compile(r"\(HTTP (\d{3})\)")
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class NotChecked(Exception):
    """GitHub gave no clear answer; the message says why."""


class NotFound(Exception):
    """GitHub answered, and there is no such thing."""


class _Http404(NotChecked):
    """A 404: "none", or "not for you". Only a caller that can tell which may read it as "none"."""


class Repo(NamedTuple):
    """A repository. With no `host`, `gh api` uses its own default host."""

    host: str | None
    owner: str
    name: str


class Pull(NamedTuple):
    number: int
    state: str  # OPEN, CLOSED or MERGED
    url: str
    head_oid: str
    head_ref: str
    head_repo: str | None  # "owner/name"; None when that repository was deleted
    base_ref: str
    base_repo: str
    merge_commit: str | None  # only for MERGED: GitHub also keeps a trial merge on an open one
    auto_merge: bool

    @property
    def cross_repo(self) -> bool:
        """True for a pull request from a fork. Raises `NotChecked` when GitHub no longer says."""
        if self.head_repo is None:
            raise NotChecked(f"GitHub no longer names the repository #{self.number}'s head branch is in")
        return self.head_repo.lower() != self.base_repo.lower()


_TYPES = {str: "text", int: "a number", bool: "true or false", dict: "an object", list: "a list"}


def field(data: Any, path: str, kind: type, *, null: bool = False) -> Any:
    """The value at dotted `path`, which must be of type `kind` (or null where `null` allows it)."""
    value = data
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise NotChecked(f"GitHub's answer has no {path}")
        value = value[part]
    if value is None and null:
        return None
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise NotChecked(f"{path} in GitHub's answer is {value!r}, not {_TYPES[kind]}")
    return value


def _text(data: Any, path: str) -> str:
    value = field(data, path, str)
    if not value:
        raise NotChecked(f"{path} in GitHub's answer is empty")
    return value


def _sha(data: Any, path: str) -> str:
    value = _text(data, path).lower()
    if not _SHA.fullmatch(value):
        raise NotChecked(f"{path} in GitHub's answer is {value!r}, not a commit id")
    return value


def read_pull(data: Any) -> Pull:
    """A `Pull` from a single or a listed pull request. A listed one has no `merged` field."""
    state = _text(data, "state")
    if state not in ("open", "closed"):
        raise NotChecked(f"GitHub's answer has an unknown state {state!r}")
    if isinstance(data, dict) and "merged" in data:
        merged = field(data, "merged", bool)
    else:
        merged = field(data, "merged_at", str, null=True) is not None
    commit = None
    if merged and field(data, "merge_commit_sha", str, null=True):
        commit = _sha(data, "merge_commit_sha")
    head_repo = field(data, "head.repo", dict, null=True)
    return Pull(
        number=field(data, "number", int),
        state="MERGED" if merged else state.upper(),
        url=_text(data, "html_url"),
        head_oid=_sha(data, "head.sha"),
        head_ref=_text(data, "head.ref"),
        head_repo=None if head_repo is None else _text(data, "head.repo.full_name"),
        base_ref=_text(data, "base.ref"),
        base_repo=_text(data, "base.repo.full_name"),
        merge_commit=commit,
        auto_merge=field(data, "auto_merge", dict, null=True) is not None,
    )


def _said(r: subprocess.CompletedProcess[str]) -> str:
    text = " ".join((r.stderr or r.stdout or "").split())
    return (text[:300] + "...") if len(text) > 300 else text or f"exit {r.returncode}"


class Reader:
    """Reads for the checkout at `root`.

    `deadline`, a time on `clock`, bounds every call made while it is set; each call is also bounded
    by `call_timeout`.
    """

    def __init__(self, root: Path | str, *, call_timeout: float = CALL_TIMEOUT,
                 deadline: float | None = None, clock=time.monotonic) -> None:
        self.root = root
        self.call_timeout = call_timeout
        self.deadline = deadline
        self.clock = clock
        self._repo: Repo | None = None

    # -- starting git and gh

    def _run(self, tool: str, args: list[str]) -> subprocess.CompletedProcess[str]:
        timeout = self.call_timeout
        if self.deadline is not None:
            timeout = min(timeout, self.deadline - self.clock())
            if timeout <= 0:
                raise NotChecked("the time limit for this check ran out")
        shown = f"{tool} {' '.join(args)}"
        if tool == "gh" and _proc.find_program("gh") is None:
            raise NotChecked("gh was not found on PATH")
        env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", NO_COLOR="1")
        # Either would put colour codes into output that is read here, not shown.
        env.pop("GH_FORCE_TTY", None)
        env.pop("CLICOLOR_FORCE", None)
        try:
            return _proc.run(tool, args, cwd=self.root, timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            raise NotChecked(f"'{shown}' did not finish in {timeout:.0f}s") from None
        except OSError as exc:
            raise NotChecked(f"{tool} could not be started: {exc}") from None

    def _git(self, *args: str, none_is: tuple[int, ...] = ()) -> str:
        r = self._run("git", list(args))
        if r.returncode in none_is:
            return ""
        if r.returncode != 0:
            raise NotChecked(f"'git {' '.join(args)}' failed: {_said(r)}")
        return r.stdout.strip()

    # -- which repository

    def repo(self) -> Repo:
        """The repository and host `gh` resolves for the checkout, asked once."""
        if self._repo is None:
            r = self._run("gh", ["browse", "-n"])
            if r.returncode != 0:
                raise NotChecked(f"gh could not tell which repository this is: {_said(r)}")
            m = _REPO_URL.fullmatch(r.stdout.strip())
            if m is None:
                raise NotChecked(f"'gh browse -n' printed no repository address: {r.stdout.strip()[:200]!r}")
            self._repo = Repo(*m.groups())
        return self._repo

    def has_remote(self) -> bool:
        return bool(self._git("remote"))

    def _pushed_to(self, branch: str) -> tuple[list[Repo], bool]:
        """The repositories `branch` was pushed to, as GitHub names them now, and whether git is sure.

        That is its push remote, and every remote with a remote-tracking ref of the same name:
        the push remote alone misses a branch cut from `upstream/main` and pushed to a fork by
        name. Only a tracking ref proves a push: the push remote is where one would go. With
        neither, the repository `gh` resolves.
        """
        # A `*` never matches a `/`, and a remote's name may hold one, so compare whole refs.
        names = [self._git("for-each-ref", "--format=%(push:remotename)", f"refs/heads/{branch}")]
        refs = set(self._git("for-each-ref", "--format=%(refname)", "refs/remotes").splitlines())
        remotes = self._git("remote").splitlines()
        tracked = [name for name in remotes if f"refs/remotes/{name}/{branch}" in refs]
        names += tracked
        repos: list[Repo] = []
        # "." is a branch that tracks another local branch.
        for name in dict.fromkeys(n for n in names if n and n != "."):
            # A push remote may also be a bare URL.
            repo = self._remote_repo(name) if name in remotes else self._url_repo(name)
            if repo is None:
                raise NotChecked(f"the remote {name!r}, which {branch!r} was pushed to, is not a GitHub address")
            repos.append(repo)
        return self._named_now(repos or [self.repo()]), bool(tracked)

    def _url_repo(self, url: str) -> Repo | None:
        m = _PUSH_URL.fullmatch(url)
        return m and Repo(self.repo().host, m.group(1), re.sub(r"\.git$", "", m.group(2)))

    def _remote_repo(self, name: str) -> Repo | None:
        return self._url_repo(self._git("remote", "get-url", "--push", "--", name).splitlines()[0])

    def _named_now(self, repos: list[Repo], *, gone_as_written: bool = False) -> list[Repo]:
        """Each repository once, under the owner GitHub gives it: after a transfer, the old one
        still in a remote's URL would match nothing."""
        answers: dict[str, Repo] = {}
        for repo in dict.fromkeys(repos):
            try:
                data = self.get(f"repos/{repo.owner}/{repo.name}", host=repo.host)
            except _Http404:
                if not gone_as_written:
                    raise
                now = repo  # its pull requests are listed elsewhere, under this owner
            else:
                now = Repo(repo.host, _text(data, "owner.login"), _text(data, "name"))
            answers.setdefault(f"{now.owner}/{now.name}".lower(), now)
        return list(answers.values())

    # -- GitHub

    def get(self, route: str, fields: dict[str, str] | None = None, *, host: str | None) -> Any:
        """The parsed answer of one GET. Raises `NotChecked` for anything but a JSON answer."""
        args = ["api"] + (["--hostname", host] if host else []) + ["-X", "GET", route]
        for key, value in (fields or {}).items():
            args += ["-f", f"{key}={value}"]
        r = self._run("gh", args)
        if r.returncode != 0:
            reason = f"'gh api {route}' failed: {_said(r)}"
            raise (_Http404 if _HTTP_STATUS.findall(r.stderr or "")[-1:] == ["404"] else NotChecked)(reason)
        try:
            return json.loads(r.stdout)
        except ValueError:
            raise NotChecked(f"'gh api {route}' did not answer with JSON") from None

    def _in_repo(self, repo: Repo | None, route: str, fields: dict[str, str] | None = None) -> Any:
        repo = repo or self.repo()
        return self.get(f"repos/{repo.owner}/{repo.name}/{route}", fields, host=repo.host)

    def pull(self, number: int, repo: Repo | None = None) -> Pull:
        """Pull request `number` of `repo`, by default the checkout's. `NotFound` only when the repository's pull requests can be read."""
        try:
            data = self._in_repo(repo, f"pulls/{number}")
        except _Http404:
            listed = self._in_repo(repo, "pulls", {"state": "all", "per_page": "1"})
            if not isinstance(listed, list):
                raise NotChecked("GitHub's list of pull requests is not a list") from None
            raise NotFound(f"GitHub has no pull request #{number}") from None
        pull = read_pull(data)
        if pull.number != number:
            raise NotChecked(f"asked for #{number}, GitHub answered with #{pull.number}")
        return pull

    def _pulls(self, repo: Repo | None, fields: dict[str, str]) -> list[Pull]:
        pulls: list[Pull] = []
        for page in range(1, MAX_PAGES + 1):
            data = self._in_repo(repo, "pulls", {**fields, "per_page": str(PAGE), "page": str(page)})
            if not isinstance(data, list):
                raise NotChecked("GitHub's list of pull requests is not a list")
            pulls += [read_pull(item) for item in data]
            if len(data) < PAGE:
                return pulls
        raise NotChecked(f"GitHub lists more than {PAGE * MAX_PAGES} pull requests")

    def pulls_from(self, branch: str) -> Pull | None:
        """The pull request opened from `branch`, or None when GitHub says there is none.

        The open one wins, then the newest. Only one from a repository `branch` was pushed to
        counts, so another person's branch of the same name never does. When git does not prove
        where it was pushed, an open one from another remote's repository raises, because it may be
        this branch's.
        """
        pushed_to, sure = self._pushed_to(branch)
        pull = self._newest_from(pushed_to, branch)
        if sure or (pull is not None and pull.state == "OPEN"):
            return pull
        remotes = [self._remote_repo(name) for name in self._git("remote").splitlines()]
        others = self._named_now([r for r in remotes if r is not None], gone_as_written=True)
        other = self._newest_from([r for r in others if r not in pushed_to], branch)
        if other is not None and other.state == "OPEN":
            raise NotChecked(f"#{other.number} is open from {branch!r} in {other.head_repo}, and git does not show "
                             f"whether this branch was pushed there. If it was, run 'git fetch <remote> "
                             f"{branch}:refs/remotes/<remote>/{branch}' with that remote; if not, rename this branch")
        return pull

    def _newest_from(self, sources: list[Repo], branch: str) -> Pull | None:
        closed: list[Pull] = []
        for source in sources:
            pulls = self._pulls(None, {"state": "all", "head": f"{source.owner}:{branch}"})
            for pull in pulls:
                # Without a filter it accepts, GitHub lists every pull request.
                if pull.head_ref != branch:
                    raise NotChecked(f"asked for {branch!r}, GitHub answered with #{pull.number} from {pull.head_ref!r}")
                if pull.head_repo is None:
                    if pull.state == "OPEN":
                        raise NotChecked(f"GitHub no longer names the repository #{pull.number}'s head branch is in")
                    continue
                if pull.head_repo.lower() != f"{source.owner}/{source.name}".lower():
                    continue
                if pull.state == "OPEN":
                    return pull
                closed.append(pull)
        return max(closed, key=lambda p: p.number, default=None)

    def open_pulls_onto(self, branch: str, repo: Repo | None = None) -> list[Pull]:
        """The open pull requests based on `branch`."""
        pulls = self._pulls(repo, {"state": "open", "base": branch})
        for pull in pulls:
            if pull.base_ref != branch or pull.state != "OPEN":
                raise NotChecked(f"asked for open pull requests onto {branch!r}, GitHub answered with #{pull.number}, "
                                 f"{pull.state} onto {pull.base_ref!r}")
        return pulls

    def merge_result(self, number: int, uuid: str) -> Any:
        """GitHub's answer about an asynchronous merge. `NotFound` once it no longer has it."""
        try:
            return self._in_repo(None, f"pulls/{number}/merge-async/{uuid}")
        except _Http404:
            raise NotFound(f"GitHub no longer has the merge request {uuid} of #{number}") from None

    def commit_list(self, commit: str, route: str, key: str) -> tuple[list[dict], str | None]:
        """Every entry under `key` of a counted list about `commit`, and why it is not complete.

        The entries read are returned either way, because one of them may settle the question.
        """
        items: dict[int, dict] = {}
        try:
            for page in range(1, MAX_PAGES + 1):
                data = self._in_repo(None, f"commits/{commit}/{route}", {"per_page": str(PAGE), "page": str(page)})
                total = field(data, "total_count", int)
                listed = field(data, key, list)
                for item in listed:
                    items[field(item, "id", int)] = item
                if len(items) >= total:
                    return list(items.values()), None
                if not listed:
                    break
        except NotChecked as exc:
            return list(items.values()), str(exc)
        return list(items.values()), f"GitHub counts {total} {key} and listed {len(items)}"
