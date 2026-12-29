#!/usr/bin/env python3
"""PreToolUse hook: WARN (never block) when a command deletes a branch that open
stacked child PRs are based on: `gh pr merge --delete-branch`, or a separate
`gh api -X DELETE .../git/refs/heads/<branch>`.

GitHub documents retargeting (2020-05-19 changelog): a head branch merged then
deleted should retarget open PRs based on it. MEASURED otherwise on gh's own
deletion path: `gh pr merge --delete-branch` CLOSED the dependent PR (in
the canonical repo, 2026-08-14) — the API deletion lands before any retarget,
and GitHub refuses to reopen a PR whose base branch is gone ("Cannot change
the base branch of a closed pull request"). Recovery exists (restore the base
branch from the merge commit's second parent, reopen, retarget) but is manual.

So the safe order is retarget-first: point each child at the base BEFORE the
parent's branch is deleted (or keep the branch and delete it later).
Second hazard, independent of the first: a SQUASH merge rewrites the parent's
commits, so a surviving child re-shows the parent's whole diff and its own
merge conflicts. A stack lands with `--merge`.

Detection: the Bash command runs `gh pr merge ... --delete-branch` (or `-d`), whose
branch is the merged PR's head, or a `gh api` DELETE of a branch, in the spellings
of the method, the route and the program that the merge guard reads
(`_destructive_git_rules._api_merges`). The open PRs based on that branch are then
read through the scripts' shared reader, `_shared/scripts/_github.py`.

This hook only WARNS (exit 0). Stacked PRs are a legitimate flow and the fix is
the user's call, so a hard block would over-fire. When it matched a deletion and
could not find out whether anything is stacked (gh missing, offline, an unclear
answer, the time limit, a branch written as a variable), it says so and why.

Known misses, stated rather than implied: `git push origin --delete`, `--repo` and a
branch-name or URL target on `gh pr merge`, and a `gh api` route that is wholly a variable.
"""

from __future__ import annotations

# What the dispatcher needs to know about this guard (`_dispatch_lib.read_declaration`).
HOOK_CLASS = "warn"
# One limit across every git and gh call of a run, `_TIME_LIMIT_SECONDS` plus the time to
# stop a call that reached it. The only guard that leaves the machine, and the reason it
# stays a warning.
HOOK_WORST_CASE_SECONDS = 8.0

import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

# See the sibling git hooks: the `_dispatch_lib` import resolves through
# `sys.path`, which standalone runs populate only via `sys.path[0]`.
_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _destructive_git_rules import (  # noqa: E402
    _ALL_EXPANSION, _API_READ_FLOOR, _API_READ_LIMIT, _GH_API, _HARD_QUOTING, _PS_CONTINUATION,
    _PS_ESCAPED_QUOTE, _PS_HERE_STRING, _QUOTING, _TICK, _api_call, _expands,
)
from _shell_read import _command_words, _nested_word_end, _unquote, _word_end  # noqa: E402
from _shell_text import strip_quoted_spans  # noqa: E402


# Spelled the same way as `ask-destructive-git._GH_PR_MERGE`, which had the
# extension and case forms while this one -- the last bare command-token regex
# in the tree -- did not. `gh.exe pr merge` therefore prompted under
# ask-destructive-git and was invisible here, in the tool this plugin uses for
# every PR operation. Advisory hook, so the blast radius was low; the
# inconsistency was not.
#
# The escaped dot sits OUTSIDE the case-folding group for the reason
# `_GH_PR_MERGE` documents: with it inside, the source text would contain a
# letter-colon-backslash run that the conformance guard reads as a hardcoded
# Windows path. Same match either way.
_GH_MERGE = re.compile(r"\b(?i:gh)(?:\.(?i:exe|cmd|bat|com|ps1))?\s+pr\s+merge\b")
# gh parses flags with pflag, so short boolean flags cluster: `-sd`, `-ds`, `-md` all delete the
# branch. Only the boolean merge-mode flags (-s, -m, -r) may sit before the `d`; after a value
# flag such as `-b`, the rest of the token is its value, so `-bd` is a body of "d", not a delete.
_DELETE_BRANCH = re.compile(r"(?:^|\s)(?:--delete-branch(?=\s|=|$)|-[smr]*d\S*(?=\s|$))")
# A standalone PR-number token after `gh pr merge` (whitespace-bounded so a branch
# name like `feature/foo-2` is not misread as PR "2"). Absent → current-branch PR.
_PR_NUMBER = re.compile(r"(?:^|\s)(\d+)(?:\s|$)")


# This hook is the only network-bound one in the tree, inside a handler shared with
# the BLOCKING guards, so a slow GitHub must not get the whole Bash dispatcher
# killed. `_dispatch_lib.Deadline` covers the aggregate case where earlier hooks
# have already spent most of the budget.
_TIME_LIMIT_SECONDS = 7.0

# A branch deletion's route. `gh` takes it with a leading slash or as a full URL.
_REFS = re.compile(r"(?i)(.*?)/?git/refs/heads/(.+)", re.S)
_ROUTE_REPO = re.compile(r"(?i)(?:https?://([^/]+?)(?:/api/v3)?)?/?repos/([^/]+)/([^/]+)")
_MAY_DELETE = re.compile(r"(?i)refs/heads/")
_DELETE_TEXT = re.compile(r"(?i)(?:-X|--method)[ \t=]*['\"]?DELETE\b")
# A deletion whose quoting no reader could follow to its route.
_UNREAD = (None, "")
_NAME = re.compile(r"[\w.-]+", re.A)
# What `gh api` itself fills in, in both its spellings.
_OWNER, _REPO, _BRANCH = ("{owner}", ":owner"), ("{repo}", ":repo"), ("{branch}", ":branch")


class _Unsure(Exception):
    """The check could not run; the message says why."""


def _reader(cwd: str | None, deadline: float):
    """The scripts' `_github` module and a reader for `cwd`. Loaded here, not at import, so
    only a command that deletes a branch pays for it."""
    scripts = str(Path(__file__).resolve().parents[1] / "skills" / "_shared" / "scripts")
    wrote = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # none into the installed plugin
    if scripts not in sys.path:
        sys.path.append(scripts)  # last, so it can shadow nothing a guard imports
    try:
        import _github
    finally:
        sys.dont_write_bytecode = wrote
    return _github, _github.Reader(cwd or str(Path.cwd()), deadline=deadline)


def _current_branch(cwd: str | None, deadline: float) -> str:
    """The SESSION's current branch, not the hook process's.

    `cwd` is `payload["cwd"]`, already parsed here for the command. Without
    `-C` a session in a worktree resolved the primary clone's HEAD, so the
    stacked-PR check compared the wrong branch — silently, and in the worktree
    flow this plugin promotes.
    """
    try:
        r = subprocess.run(
            ["git", *(["-C", cwd] if cwd else []), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=max(0.1, min(3, deadline - time.monotonic())),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise _Unsure(f"git could not name the current branch ({type(exc).__name__})") from None
    branch = r.stdout.strip() if r.returncode == 0 else ""
    if not branch or branch == "HEAD":
        raise _Unsure("the checkout is on no branch")
    return branch


def _wants_stacked_check(cmd: str) -> bool:
    """True iff `cmd` is a `gh pr merge … --delete-branch` with deletion NOT disabled.

    `--delete-branch=false` / `=0` / `=no` explicitly keeps the branch, so it is not
    a stacked-child hazard and must not warn.
    """
    if not _GH_MERGE.search(cmd) or not _DELETE_BRANCH.search(cmd):
        return False
    if re.search(r"--delete-branch=(?:false|0|no)\b", cmd):
        return False
    return True


def _target_pr_number(cmd: str) -> str | None:
    """The explicit PR number in the `gh pr merge` sub-command, or None.

    Scoped to the merge sub-command (cut at the first shell operator) so a bare
    integer in a chained `&& …` / `; …` command is not misread as the merge target.
    Branch-name and URL targets carry no whitespace-bounded bare integer and yield
    None — best-effort: the caller then checks the CURRENT branch, which may differ
    from a URL/branch target (a missed or mis-aimed warning, never a block).
    """
    m = _GH_MERGE.search(cmd)
    if not m:
        return None
    sub = re.split(r"\s*(?:&&|\|\||;|\|)\s*", cmd[m.end():], maxsplit=1)[0]
    num = _PR_NUMBER.search(sub)
    return num.group(1) if num else None


def _deletion(words: list[str]) -> tuple[str | None, str] | None:
    """(`--hostname`, route) when one `gh api` call's unquoted words delete a branch."""
    operands, method, _ = _api_call(words)
    route = next((o for o in operands if _REFS.fullmatch(o)), None)
    if route is None:
        return None
    if method is None:
        # A word that is all expansion may hold the method (`gh api $OPTS <route>`).
        if not any(_ALL_EXPANSION.match(o) and o != route for o in operands):
            return None
    elif method.strip().upper() != "DELETE" and not _expands(method):
        return None
    host = None
    for k, word in enumerate(words):
        if word == "--hostname":
            host = words[k + 1] if k + 1 < len(words) else None
        elif word.startswith("--hostname="):
            host = word.partition("=")[2]
    return host, route


def _api_deletions(command: str) -> list[tuple[str | None, str]]:
    """The branch deletions through `gh api` in `command`, read as the merge guard reads a merge:
    each call from its own name, with both word readers, inside a backtick span or not, and as
    PowerShell. `_UNREAD` stands for one whose quoting hides the route. Raises `_Unsure` when the command is too long to read to its end."""
    if not _MAY_DELETE.search(command) and not _MAY_DELETE.search(_QUOTING.sub("", command)):
        return []
    ps = _PS_HERE_STRING.sub(lambda m: "'" + "x" * (len(m.group()) - 2) + "'", command)
    ps = _PS_CONTINUATION.sub(r"\\", ps)
    texts = list(dict.fromkeys((command, ps, ps.replace(_PS_ESCAPED_QUOTE, "xx"))))
    left = max(_API_READ_LIMIT * len(command), _API_READ_FLOOR)
    found: list[tuple[str | None, str]] = []
    calls = list(_GH_API.finditer(strip_quoted_spans(command)))
    for k, m in enumerate(calls):
        start = m.end(1)
        tick = _TICK.search(command, start)
        readings = [(command, tick.start())] if tick else []
        readings += [(text, None) for text in texts]
        seen = []
        for text, limit in readings:
            for word_end in (_word_end, _nested_word_end):
                words, before = [], start
                for a, b in _command_words(text, start, limit, word_end):
                    if "<" not in text[before:a] and ">" not in text[before:a]:  # not a redirection's target
                        words.append(_unquote(text[a:b]))
                    before = b
                left -= before - start
                if left < 0:
                    raise _Unsure("the command is too long to read to its end")
                deletion = _deletion(words)
                if deletion is not None:
                    seen.append(deletion)
        # A reading that lost its place can glue shell syntax to the route; one that did not wins.
        clean = [d for d in seen if not _expands(d[1])]
        rest = command[start:calls[k + 1].start() if k + 1 < len(calls) else len(command)]
        if not seen and _HARD_QUOTING.search(rest) and _DELETE_TEXT.search(rest) and _MAY_DELETE.search(rest):
            seen.append(_UNREAD)
        found += (clean or seen)[:1]
    return list(dict.fromkeys(found))


def _api_target(host: str | None, route: str, github, gh, cwd: str | None, deadline: float):
    """(branch, repository) of one deletion through `gh api`."""
    if (host, route) == _UNREAD:
        raise _Unsure("the call's quoting could not be read to its end")
    prefix, branch = _REFS.fullmatch(re.split(r"[?#]", route, maxsplit=1)[0].rstrip("/")).groups()
    if branch in _BRANCH:
        branch = _current_branch(cwd, deadline)
    elif _expands(branch):
        raise _Unsure(f"the branch to delete is written as {branch!r}, which only the shell can fill in")
    repo = _ROUTE_REPO.fullmatch(prefix)
    if repo is None:
        raise _Unsure(f"the repository is written as {prefix!r}")
    url_host, owner, name = repo.groups()
    if url_host:
        host = "github.com" if url_host.lower() == "api.github.com" else url_host
    # `gh api` fills these in from the checkout, but still calls its own default host.
    if owner in _OWNER:
        owner = gh.repo().owner
    if name in _REPO:
        name = gh.repo().name
    if not (_NAME.fullmatch(owner) and _NAME.fullmatch(name)) or (host and _expands(host)):
        raise _Unsure(f"the repository is written as {prefix!r}")
    return urllib.parse.unquote(branch), github.Repo(host, owner, name)


def _warn_if_stacked(cwd: str | None, deadline: float, number: str | None = None,
                     deletion: tuple[str | None, str] | None = None) -> None:
    """Warn when an open PR is based on the branch the command deletes: that of `deletion`, of PR
    `number`, or the current one. Raises when it cannot tell."""
    github, gh = _reader(cwd, deadline)
    repo = None
    if deletion is not None:
        head, repo = _api_target(*deletion, github, gh, cwd, deadline)
    elif number:
        head = gh.pull(int(number)).head_ref
    else:
        head = _current_branch(cwd, deadline)
    children = gh.open_pulls_onto(head, repo)
    if not children:
        return
    listed = ", ".join(f"#{c.number}" for c in children)
    deletes, then = (
        ("Deleting that branch", "delete it") if deletion is not None else ("gh's --delete-branch", "merge")
    )
    print(
        f"[warn-stacked-pr-merge] '{head}' is the base of open PR(s) {listed}. "
        f"{deletes} CLOSES them before any retarget (measured; GitHub "
        f"refuses to reopen). Retarget FIRST: gh api -X PATCH "
        f"repos/<owner>/<repo>/pulls/<child> -f base=<base>, "
        f"then {then} — and use --merge, not squash: a squash makes a surviving "
        f"child re-show this branch's whole diff and conflict.",
        file=sys.stderr,
    )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(payload, dict):
        return 0
    # `tool_input` needs its own isinstance check, not just `or {}` — a non-dict
    # value (a string, a list) passes that truthiness test and then raises
    # AttributeError on `.get`. `_dispatch_lib.run_hook` catches it and the
    # dispatcher exits 1, so every Bash call in the session gets a hook-error
    # traceback — from a hook whose only job is to print a warning. The four
    # sibling hooks already guard this; this one was missed.
    tool_input = payload.get("tool_input")
    cmd = tool_input.get("command", "") if isinstance(tool_input, dict) else ""
    if not isinstance(cmd, str) or not cmd:
        return 0

    deadline = time.monotonic() + _TIME_LIMIT_SECONDS
    cwd = payload.get("cwd")
    cwd = cwd if isinstance(cwd, str) and cwd else None
    checks: list[dict] = []
    reasons: list[str] = []
    if _wants_stacked_check(cmd):
        # An explicit number names that PR; no target means the current branch's PR.
        checks.append({"number": _target_pr_number(cmd)})
    try:
        checks += [{"deletion": d} for d in _api_deletions(cmd)]
    except _Unsure as exc:
        reasons.append(str(exc))
    for check in checks:
        try:
            _warn_if_stacked(cwd, deadline, **check)
        except Exception as exc:  # noqa: BLE001 -- a check that broke did not run, and never blocks
            # `_Unsure` and the reader's `NotChecked` and `NotFound` carry a sentence of their own.
            own = type(exc).__name__ in ("_Unsure", "NotChecked", "NotFound")
            reasons.append(str(exc) if own else f"{type(exc).__name__}: {exc}")
    for why in dict.fromkeys(reasons):
        print(
            f"[warn-stacked-pr-merge] could not check whether open PRs are based on the branch this "
            f"command deletes: {why}. Deleting such a branch closes them, and GitHub refuses to "
            f"reopen them, so look before going on.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
