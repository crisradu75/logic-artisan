#!/usr/bin/env python3
r"""The branch-delete and stash rules of `ask-destructive-git.py`: which
`git branch` tails force-delete a branch, and which directories a saving
`git stash` would run in.

Pure text: nothing here runs git. Whether a merge is in progress in one of those
directories is `_destructive_git_probes._operation_in_progress`'s question. A
branch RESET (`switch -C`, `checkout -B`) is in `_destructive_git_history.py`.
Every matcher reads text that hook's `_scan` has already quote-stripped.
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
from _destructive_git_common import _END, _SHORT_END, _invocation_dir  # noqa: E402
from _shell_read import _TAIL  # noqa: E402

# Force-deleting a branch is the same hazard class as `reset --hard`: on a branch
# whose commit exists nowhere else it destroys that commit outright, recoverable
# only from the reflog, inside its expiry window, and only by someone who thinks
# to look.
#
# The predicate is DELETE-flag AND FORCE-flag, not "contains a capital D". An
# earlier cut matched only `-D` and the literal `--delete`+`--force` pair, which
# is 3 of the 8 spellings of the same act: `-d -f`, `-df`, `-fd`, `-d --force`
# and `--delete -f` all force-delete and all went unmatched. `git-branch(1)`
# states the relation outright — "`-D`: Shortcut for `--delete --force`", and
# `--force` "in combination with `-d` (or `--delete`), allow deleting the branch
# irrespective of its merged status". `-D` is shorthand for the pair; encoding
# the shorthand as if it were the operation is what left the gap.
#
# Bare `-d` stays unmatched, and that IS a considered exclusion rather than an
# oversight: `git-branch(1)` says a `--delete` without force must be "fully
# merged in its upstream branch, or in `HEAD` if no upstream was set", so git
# itself refuses the destructive case. Adding force is what overrides that
# refusal, which is why force is half the predicate.
# Both boundaries are ZERO-WIDTH, and that is load-bearing rather than stylistic.
# A consuming `(?:^|\s)...(?:\s|$)` eats the separator between two clusters, so
# `findall` resumes past it and the next cluster has no leading whitespace left
# to match: `-d -f` yielded only `-d`, and the pair went unmatched while the
# bundled `-df` was caught.
#
# The terminator admits a backslash as well as whitespace: the shell strips
# `\`+newline before word-splitting, so `git branch -D\`+newline+`  feat` is an
# ordinary force-delete, and a bare `(?=\s|$)` rejected it because the `\` sits
# directly against the `D`. `_SHORT_END` holds the full set, a redirection
# (`git branch -D>log feat`) included.
_SHORT_CLUSTER = re.compile(r"(?<!\S)-([A-Za-z]+)(?=" + _SHORT_END + ")")

# `git branch`'s complete short-option alphabet, from `git branch -h`:
# -a -c -C -d -D -f -i -l -m -M -q -r -t -u -v. A dash-prefixed token whose
# letters are not all drawn from this set is NOT an option cluster — it is an
# option's ARGUMENT that merely looks like one, and treating it as flags is a
# false-positive machine. Measured, each verified against real git as harmless:
# `git branch -uDev feat` (the `-u` value supplies a capital D), `git branch
# --sort -HEAD` (the sort key does), `git branch -f -tdirect newb main` (the
# `-t` value supplies the `d`). Filtering on the alphabet drops all three and
# loses none of the sixteen genuine force-delete spellings.
_BRANCH_SHORT_OPTS = frozenset("acCdDfilmMqrtuv")
# Long-option prefixes, because git accepts any UNAMBIGUOUS abbreviation.
# `--delete` is the only `--d*` option `git branch` has, so every prefix down to
# `--d` resolves to it. `--force` shares `--fo` with `--format`, so `--forc` is
# the shortest unambiguous one — a looser `--fo[a-z]*` would fire on the
# perfectly ordinary `git branch --format=...`.
# The terminators admit `\` for the same reason `_SHORT_CLUSTER`'s does — a
# backslash continuation abutting the flag is an ordinary multi-line command,
# not a malformed one. All three patterns carry it; fixing only the short-flag
# one left `--delete\`+newline+`--force` silently unmatched.
_DELETE_LONG = re.compile(r"(?:^|\s)--d(?:e(?:l(?:e(?:t(?:e)?)?)?)?)?" + _END)
_FORCE_LONG = re.compile(r"(?:^|\s)--forc(?:e)?" + _END)


def _force_deletes_a_branch(tail: str) -> bool:
    """True when `tail` carries both a delete flag and a force flag.

    Short flags are gathered across every cluster in the tail, so `-df`, `-d -f`
    and `-f -d` are one case rather than three. A branch NAME cannot contribute:
    the cluster must be `-`-prefixed, which is also why a branch called
    `featureD` does not read as `-D`.
    """
    clusters = "".join(
        c for c in _SHORT_CLUSTER.findall(tail) if set(c) <= _BRANCH_SHORT_OPTS
    )
    if "D" in clusters:
        return True  # the documented shortcut, carrying both halves at once
    deleting = "d" in clusters or _DELETE_LONG.search(tail) is not None
    forcing = "f" in clusters or _FORCE_LONG.search(tail) is not None
    return deleting and forcing


# Group 1 is the global options (for `-C`), group 2 the tail.
_STASH = GitInvocation(r"stash\b" + _TAIL, capture_opts=True)
# These stash subcommands do not save-and-reset the tree. Anything else does,
# including operand-less `git stash`, `push`, `save`, option-only forms, and a
# tail the matcher cannot read (`2>&1`, `)`, `# note`): an allow-list of saving
# shapes would stay silent on every shape nobody listed.
_STASH_NON_SAVING = re.compile(
    r"[\s\\]*(?:list|show|pop|apply|drop|clear|create|store|branch)\b"
)
_OPERATION_MARKERS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD")


def _stash_dirs(scanned: str, command: str, cwd: str) -> list[str | None]:
    """Distinct directories a saving `git stash` in `command` would run in.

    Each `git -C <dir>` moves the directory, relative to the one before it, the
    way git applies repeated `-C`. `None` stands for a stash whose repository
    this hook cannot name: `--git-dir`/`--work-tree` or `GIT_DIR=`. (A `-C`
    value the shell expands names no real directory, which the probe reports as
    "could not check" rather than as a refusal.)
    """
    dirs: list[str | None] = []
    for m in _STASH.finditer(scanned):
        if _STASH_NON_SAVING.match(m.group(2)):
            continue
        d = _invocation_dir(command[m.start(1):m.end(1)], scanned, cwd)
        if d not in dirs:
            dirs.append(d)
    return dirs
