#!/usr/bin/env python3
r"""The history rules of `ask-destructive-git.py`: a rebase, a rebasing
`git pull`, a branch reset (`switch -C`, `checkout -B`) and a merging switch.

Pure text: the matchers, the option tables, and the functions that read a tail's
words, a rebase's range, a pull's mode and a branch reset's target. Nothing here
runs git; `_destructive_git_probes._history_reasons` does, with what these
return. Every matcher reads text that hook's `_scan` has already quote-stripped,
part by part.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Loaded by path, like every hook: the sibling imports below are made explicit
# rather than left to how the process happened to start.
_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _shell_text import GitInvocation  # noqa: E402
from _shell_read import _SEP, _TAIL, _abbrev, _unquote  # noqa: E402

# --- History rewrites and branch changes git does not refuse -------------------
# A rebase (or a rebasing `git pull`) of commits already on a remote-tracking
# branch, a `switch -C`/`checkout -B` over a branch whose commits are nowhere
# else, and a merging switch (`-m`, `--merge`, `--conflict`) over staged work.
# Each is CONDITIONAL, like the discards (`_destructive_git_discards.py`): the same
# commands are routine when nothing is at stake, so each probes first.
#
# A probe that cannot run (no git, a timeout, the deadline spent, a directory
# that is not there) and an exception ASK, as `HISTORY_UNCHECKED_REASON`. They were silence once, because
# the reflog keeps what these protect; but on a loaded machine the probes run
# out of time, and a rebase of pushed commits then went through as if it had
# been checked. A refusal by git in a directory that exists, and a repository
# this hook cannot name (`--git-dir`, `GIT_DIR=`), are still silence.
#
# NO TEXT FROM THE COMMAND REACHES GIT AS AN ARGUMENT, except as the value of an
# `=` option or behind `--end-of-options`. A quoted `"--output=<file>"` operand
# once reached `git rev-list` bare, and rev-list opened that file for writing:
# the hook truncated a file before the user was asked anything. Every revision
# is first resolved to a commit SHA by `rev-parse --end-of-options`, only SHAs
# reach the other probes, and an operand starting with `-` is silence. The
# probes, and the deadline they share, are in `_destructive_git_probes.py`.
_REBASE = GitInvocation(r"rebase\b" + _TAIL, capture_opts=True)
_PULL = GitInvocation(r"pull\b" + _TAIL, capture_opts=True)
# Group 1 the global options, 2 the subcommand word, 3 the tail.
_BRANCH_CHANGE = GitInvocation(r"(checkout|switch)\b" + _TAIL, capture_opts=True)

# Every pattern below is FULL-matched against one word's unquoted text, with any
# `=value` cut off first, so `"-i"` and `-i` read alike.
#
# `--continue`, `--abort`, `--skip`, `--quit`, `--edit-todo` and
# `--show-current-patch` act on a rebase already under way and rewrite nothing
# new. Floors read off `git rebase -h` (2.43) and checked against real git:
# `--co` is ambiguous with `--committer-date-is-author-date`, `--qui` with
# `--quiet`; `--ab`, `--sk`, `--ed` and `--sh` resolve.
_REBASE_ACTION = re.compile("--(?:" + "|".join((
    _abbrev("continue", 3), _abbrev("abort", 2), _abbrev("skip", 2), "quit",
    _abbrev("edit-todo", 2), _abbrev("show-current-patch", 2),
)) + ")")
_REBASE_ROOT = re.compile("--" + _abbrev("root", 2))
# The up-to-date shortcut (an upstream that is already an ancestor of the branch
# replays nothing) holds only when EVERY option is one of these, each measured on
# git 2.43 against an up-to-date branch whose author and committer dates differ:
# none of them moved HEAD. Any other option turns the shortcut off, so an option
# nobody measured asks instead of passing (`--whitespace=fix`, `--ignore-date`
# and `--committer-date-is-author-date` all replayed it; a list of replaying
# options missed those). Full spellings only: an abbreviation asks.
_REBASE_NO_REPLAY_LONG = frozenset({
    "--rebase-merges", "--no-rebase-merges", "--keep-base", "--no-keep-base",
    "--autosquash", "--no-autosquash", "--quiet", "--verbose", "--stat", "--no-stat",
    "--update-refs", "--no-update-refs", "--strategy", "--strategy-option",
    "--autostash", "--no-autostash", "--verify", "--no-verify", "--ff",
    "--fork-point", "--no-fork-point", "--rerere-autoupdate", "--no-rerere-autoupdate",
    "--merge",
})
_REBASE_NO_REPLAY_SHORT = "rqvnsXm"
# Long options whose value is the NEXT word, so that word is not an operand.
# `--strategy` has no abbreviation: every prefix is shared with
# `--strategy-option`, whose own floor is `--strategy-`.
_REBASE_VALUE_LONG = re.compile("--(?:" + "|".join((
    _abbrev("onto", 1), _abbrev("exec", 2), "strategy",
    _abbrev("strategy-option", 9), _abbrev("whitespace", 1), _abbrev("empty", 2),
)) + ")")
# Short options: these take a required value (attached, or the next word) ...
_REBASE_VALUE_SHORT = "CxsX"
# ... and these an optional one, attached only (`-Skey`, `-rcousins`).
_REBASE_OPTIONAL_SHORT = "Sr"

# `git pull`: `-r`/`--rebase[=<mode>]` rebases, `--no-rebase` merges, and with
# neither the `branch.<name>.rebase` / `pull.rebase` settings decide. Floors:
# `--re` is ambiguous with `--recurse-submodules` and `--refmap`.
_PULL_REBASE = re.compile("--" + _abbrev("rebase", 3))
_PULL_NO_REBASE = re.compile("--" + _abbrev("no-rebase", 6))
_PULL_VALUE_LONG = frozenset({
    "--strategy", "--strategy-option", "--depth", "--deepen", "--shallow-since",
    "--shallow-exclude", "--server-option", "--upload-pack", "--refmap",
    "--negotiation-tip",
})
_PULL_VALUE_SHORT = "sXo"
_PULL_OPTIONAL_SHORT = "rjS"
# The values git reads as "do not rebase" for `--rebase=` and the settings, and as
# false for `rebase.forkPoint`. An empty setting is false as well.
_NOT_REBASE = frozenset({"false", "no", "off", "0"})
# `git -c <key>=<value>`, which outranks the repository's own config.
_DASH_LOWER_C = re.compile(r"(?<![\w-])-c" + _SEP + r"""((?:"[^"]*"|'[^']*'|[^\s"'])+)""")

# `-C <name>`/`--force-create <name>` (switch only) and `-B <name>` (checkout)
# reset an existing branch to the start point. `--force-` is the floor: `--forc`
# is ambiguous with `--force`, measured.
_FORCE_CREATE_LONG = re.compile("--" + _abbrev("force-create", 6))
_BRANCH_VALUE_LONG = frozenset({"--create", "--orphan", "--conflict", "--pathspec-from-file"})
# `--conflict=<style>` implies `--merge`. Floors: `--m` resolves for both
# commands; `--c` resolves for checkout and is ambiguous for switch (git refuses
# it there, so matching it costs nothing).
_MERGE_SWITCH_LONG = re.compile("--(?:" + _abbrev("merge", 1) + "|" + _abbrev("conflict", 1) + ")")
_REDIRECT = re.compile(r"\d*(?:>>?|<<?|>&|<&|>\|)")


def _words(scanned_tail: str, raw_tail: str) -> list[str]:
    """A tail's shell words, unquoted, minus what is not an argument: a `#`
    comment ends the list, and a redirection drops out with its target
    (`2> log`, `>out`). Both are recognised on the quote-stripped text, so a
    quoted `"#x"` or `">"` stays a word."""
    words: list[str] = []
    target = False
    for m in re.finditer(r"\S+", scanned_tail):
        flag = scanned_tail[m.start():m.end()]
        real = _unquote(raw_tail[m.start():m.end()].rstrip("\\)`"))
        if not real:
            continue
        if target:
            target = False
        elif flag.startswith("#"):
            break
        elif (redirect := _REDIRECT.match(flag)) is not None:
            target = redirect.end() == len(flag)
        else:
            words.append(real)
    return words


def _config_overrides(opts: str) -> dict[str, str]:
    """`git -c <key>=<value>` settings from an invocation's raw global options,
    keyed as `_config_key` spells them. A bare `-c <key>` is true."""
    found: dict[str, str] = {}
    for m in _DASH_LOWER_C.finditer(opts):
        key, eq, value = _unquote(m.group(1)).partition("=")
        found[_config_key(key)] = value if eq else "true"
    return found


def _config_key(key: str) -> str:
    """A config key as git compares it: section and name ignore case, a
    subsection (`branch.<name>.rebase`) does not."""
    parts = key.split(".")
    return ".".join([parts[0].lower(), *parts[1:-1], parts[-1].lower()])


def _cluster(letters: str, required: str, optional: str) -> bool:
    """True when a short-option cluster ends in an option whose value is the
    next word (`-ix`), not attached (`-xmake`) or optional (`-ri`)."""
    for i, ch in enumerate(letters):
        if ch in optional:
            return False
        if ch in required:
            return i == len(letters) - 1
    return False


def _rebase_range(words: list[str]) -> tuple[str, str | None, bool, bool | None] | None:
    """`(branch, upstream, rewrites, fork_point)` for the commits a rebase
    rewrites, `upstream..branch`; `upstream` is None under `--root`, where it is
    all of `branch`. `rewrites` is True unless every option is in the measured
    no-replay set. `fork_point` is the explicit `--[no-]fork-point`, else False
    with an upstream operand and None (the settings decide) without one, which
    is git's own default. None for an action on a rebase already under way.

    `git rebase [<upstream> [<branch>]]`: the upstream defaults to the current
    branch's `@{upstream}` and the branch to HEAD; `--onto` moves where the
    commits land, not which ones are rewritten. `-` is git's `@{-1}`.
    """
    operands: list[str] = []
    root = rewrites = skip = False
    fork_point: bool | None = None
    for word in words:
        key = word.partition("=")[0]
        if skip:
            skip = False
        elif word.startswith("--"):
            if _REBASE_ACTION.fullmatch(key):
                return None
            root = root or _REBASE_ROOT.fullmatch(key) is not None
            rewrites = rewrites or key not in _REBASE_NO_REPLAY_LONG
            fork_point = {"--fork-point": True, "--no-fork-point": False}.get(key, fork_point)
            skip = key == word and _REBASE_VALUE_LONG.fullmatch(key) is not None
        elif word.startswith("-") and word != "-":
            letters = word[1:]
            for ch in letters:
                rewrites = rewrites or ch not in _REBASE_NO_REPLAY_SHORT
                if ch in _REBASE_VALUE_SHORT + _REBASE_OPTIONAL_SHORT:
                    break
            skip = _cluster(letters, _REBASE_VALUE_SHORT, _REBASE_OPTIONAL_SHORT)
        else:
            operands.append("@{-1}" if word == "-" else word)
    if root:
        return (operands[0] if operands else "HEAD"), None, True, False
    if fork_point is None and operands:
        fork_point = False
    return (
        operands[1] if len(operands) > 1 else "HEAD",
        operands[0] if operands else "@{upstream}",
        rewrites,
        fork_point,
    )


def _pull_rebase(words: list[str]) -> tuple[bool | None, list[str]]:
    """`(rebase, operands)` of a `git pull`: `rebase` True or False when the
    command says, None when the settings decide."""
    rebase: bool | None = None
    operands: list[str] = []
    skip = False
    for word in words:
        key, eq, value = word.partition("=")
        if skip:
            skip = False
        elif word.startswith("--"):
            if _PULL_REBASE.fullmatch(key):
                rebase = value.lower() not in _NOT_REBASE if eq else True
            elif _PULL_NO_REBASE.fullmatch(key):
                rebase = False
            else:
                skip = not eq and key in _PULL_VALUE_LONG
        elif word.startswith("-"):
            letters = word[1:]
            r = letters.find("r")
            if r >= 0 and not any(ch in _PULL_VALUE_SHORT + _PULL_OPTIONAL_SHORT for ch in letters[:r]):
                rebase = letters[r + 1:].lower() not in _NOT_REBASE
            skip = _cluster(letters, _PULL_VALUE_SHORT, _PULL_OPTIONAL_SHORT)
        else:
            operands.append(word)
    return rebase, operands


def _pull_upstream(operands: list[str]) -> str | None:
    """What a rebasing pull rebases onto, as the refs stand BEFORE its fetch:
    `<remote>/<branch>` for `git pull <remote> <branch>`, else `@{upstream}`.
    None for more than one branch, which git refuses to rebase onto."""
    if len(operands) > 2:
        return None
    if len(operands) < 2:
        return "@{upstream}"
    branch = operands[1].lstrip("+").partition(":")[0]
    if operands[0] == ".":
        # `.` is this repository: the pull rebases onto the local branch, the
        # same rewrite as `git rebase <branch>`, so it is probed the same way.
        return branch
    if branch.startswith("refs/heads/"):
        branch = branch[len("refs/heads/"):]
    return "refs/remotes/" + operands[0] + "/" + branch


def _reset_target(words: list[str], subcommand: str) -> tuple[str, str] | None:
    """`(name, start point)` of a `switch -C`/`checkout -B`, else None.

    A short cluster is read letter by letter: the first value-taking letter owns
    the rest of the cluster or the next word, so `-cC` creates a branch named
    `C` rather than resetting one. The start point is the first operand, HEAD
    when there is none. A name or start point git would reject is passed on as
    it is: resolving it fails the same way, which is silence.
    """
    values = "cC" if subcommand == "switch" else "bB"
    reset = values[1]
    name: str | None = None
    operands: list[str] = []
    i = 0
    while i < len(words):
        word = words[i]
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if word.startswith("--"):
            key, eq, value = word.partition("=")
            if subcommand == "switch" and _FORCE_CREATE_LONG.fullmatch(key):
                name, i = (value, i) if eq else (nxt, i + 1)
            elif word in _BRANCH_VALUE_LONG:
                i += 1
        elif word.startswith("-"):
            for j, ch in enumerate(word[1:]):
                if ch in values:
                    value = word[j + 2:]
                    if not value:
                        value, i = nxt, i + 1
                    if ch == reset:
                        name = value
                    break
        else:
            operands.append(word)
        i += 1
    if not name:
        return None
    return name, (operands[0] if operands else "HEAD")


def _merges_on_switch(words: list[str], subcommand: str) -> bool:
    """True for a branch change with `-m`, `--merge` or `--conflict`. A
    `checkout -m -- <path>` re-creates a conflict in a path instead, which the
    discard check already covers, so the `--` form is left to it."""
    if "--" in words:
        return False
    values = "cC" if subcommand == "switch" else "bB"
    for word in words:
        if word.startswith("--"):
            if _MERGE_SWITCH_LONG.fullmatch(word.partition("=")[0]):
                return True
        elif word.startswith("-"):
            for ch in word[1:]:
                if ch == "m":
                    return True
                if ch in values:
                    break
    return False
