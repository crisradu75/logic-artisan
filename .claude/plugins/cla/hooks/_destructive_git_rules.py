#!/usr/bin/env python3
r"""The rule tables and text classifiers of `ask-destructive-git.py`.

Pure text: the matchers, flag patterns and reason strings for each shape that
hook asks about, and the functions that read an invocation's words (operands,
option clusters, a rebase's range, a pull's mode, a branch reset's target). No
function here runs git, and none reads the filesystem except `_drive_path` and
`_probe_paths`, which ask whether a path exists; the probes live in `_destructive_git_probes.py` and the
decision in `ask-destructive-git.py`, whose module docstring states the
detection scope these tables implement. Every matcher reads text that hook's
`_scan` has already quote-stripped, part by part.

Split out of that hook, which had grown past 2,400 lines. The hook imports only
the names its decision uses; a test or mutant batch reaches every name here.
"""

from __future__ import annotations

import functools
import os
import re
import sys
from pathlib import Path

# Loaded by path, like every hook: the sibling imports below are made explicit
# rather than left to how the process happened to start.
_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _shell_text import GitInvocation  # noqa: E402
from _shell_read import (  # noqa: E402
    _SEP, _TAIL, _abbrev, _command_words, _nested_word_end, _unquote, _word_end,
)

# Group 1 is the global options (for `-C`), group 2 the tail.
_STASH = GitInvocation(r"stash\b" + _TAIL, capture_opts=True)
# The value is the whole shell word, quoted anywhere in it (`"/repo"/sub`).
_DASH_C = re.compile(r"(?<![\w-])-C" + _SEP + r"""((?:"[^"]*"|'[^']*'|\S)+)""")
# These stash subcommands do not save-and-reset the tree. Anything else does,
# including operand-less `git stash`, `push`, `save`, option-only forms, and a
# tail the matcher cannot read (`2>&1`, `)`, `# note`): an allow-list of saving
# shapes would stay silent on every shape nobody listed.
_STASH_NON_SAVING = re.compile(
    r"[\s\\]*(?:list|show|pop|apply|drop|clear|create|store|branch)\b"
)
# Env vars that point git at a repository other than the one at the cwd.
_GIT_ENV_REPO = re.compile(r"(?:^|[\s;&|(])GIT_(?:DIR|WORK_TREE)=")


@functools.lru_cache(maxsize=4)
def _names_a_git_env_repo(scanned: str) -> bool:
    """Whether the command sets `GIT_DIR` or `GIT_WORK_TREE`. Cached: it is asked once
    per git call in the text, and searching each time took a long chain of
    `git checkout -- f` past the hook timeout."""
    return _GIT_ENV_REPO.search(scanned) is not None


_OPERATION_MARKERS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD")


# What may follow a flag. `\\` is in the set because the shell strips
# `\`+newline before word-splitting, so `git reset --hard\`+newline+`  HEAD~1`
# is an ordinary hard reset — and a terminator of `(?:\s|=|$)` rejected it,
# because the `\` sits directly against the `d`. That was fixed for
# `git branch -D` and NOT carried to `--force`/`--hard`, which left the two
# oldest and most-cited rules in this file bypassable by a line continuation
# long after the same bug was closed one rule over. `)` and a backtick end a flag
# too: `echo "$(git reset --hard)"` closes the substitution right against it. So
# does a redirection: `git reset --hard>log`.
_END = r"(?:[\s\\)`<>]|=|$)"

# Two shapes force a push. The long flag, where the terminator is what spares
# `--force-with-lease` / `--force-if-includes` (both are followed by `-`, which
# the boundary rejects); and a bundled short cluster containing `f`. The
# `-[A-Za-z]*f[A-Za-z]*` arm cannot reach into `--force-with-lease`, because the
# character after the leading `-` there is another `-`, not a letter.
#
# `--force` stays spelled OUT here, and that is a measured exception rather than
# an oversight: `git push` also has `--follow-tags`, `--force-with-lease` and
# `--force-if-includes`, so `--f`, `--fo`, `--for` and `--forc` are all
# ambiguous and git refuses them. There is no shorter spelling to miss.
_FORCE_FLAG = re.compile(
    r"(?:^|\s)(?:--force" + _END + r"|-[A-Za-z]*f[A-Za-z]*(?:[\s\\)`]|$))"
)
# `git push origin +feat:feat` — force expressed in the refspec, no flag at all.
_FORCE_REFSPEC = re.compile(r"(?:^|\s)\+\S+")
# `--hard` is `git reset`'s ONLY `--h*` option, so the floor is 1 and
# `git reset --h` is an ordinary hard reset. It went unmatched — the loosest
# abbreviation in the file, on the rule the module docstring names first.
_HARD_FLAG = re.compile(r"(?:^|\s)--" + _abbrev("hard", 1) + _END)
# The three ways a push skips the `pre-push` guard: git's own `--no-verify`
# (abbreviable down to `--no-veri`; `--no-ver` is ambiguous with `--no-verbose`), a
# `core.hooksPath` pointed elsewhere for this one command, and one of the hook's own
# overrides typed inline: `ALLOW_PUSH_TO_MAIN=1` (a push to the default branch) or
# `ALLOW_TAG_REWRITE=1` (deleting or moving a remote tag).
_NO_VERIFY = re.compile(r"(?:^|\s)--" + _abbrev("no-verify", 7) + _END)
# Read on the RAW command, not the quote-stripped one: `-c "core.hooksPath=/x"`,
# `GIT_CONFIG_KEY_0=core.hooksPath`, `GIT_CONFIG_PARAMETERS="'core.hooksPath=/x'"`
# and a `git config core.hooksPath /x && git push` all point the hooks elsewhere,
# and quoting is what hides them from the stripped text. Prose naming the setting
# beside a push asks too, which fails in the safe direction.
_HOOKS_PATH = re.compile(r"(?i)\bcore\.hookspath\b")
# On the stripped text, where a quoted `"1"` reads `"#"`; the value may be followed
# by any separator (`export ALLOW_PUSH_TO_MAIN=1;git push`). PowerShell sets one as
# `$env:ALLOW_PUSH_TO_MAIN=1` or `$env:ALLOW_TAG_REWRITE = '1'`, with spaces allowed
# around the `=` and the name in any case, as PowerShell reads it.
_ALLOW_PUSH_TO_MAIN = re.compile(
    r"(?:(?:^|[\s;&|({])ALLOW_(?:PUSH_TO_MAIN|TAG_REWRITE)="
    r"|(?i:\$env:ALLOW_(?:PUSH_TO_MAIN|TAG_REWRITE))[ \t]*=[ \t]*)"
    r"(?:1|\"#\"|'#')(?=[\s;&|)]|$)"
)
PUSH_GUARD_SKIP_REASON = (
    "a push that skips the pre-push guard (`--no-verify`, `core.hooksPath`, "
    "`ALLOW_PUSH_TO_MAIN=1` or `ALLOW_TAG_REWRITE=1`) — confirm the user asked to bypass it"
)

# `git push --mirror` makes the remote's refs match this repository's: every
# remote branch and tag this clone lacks is DELETED, the default branch included,
# and git does not hand those deletions to the `pre-push` guard, so nothing else
# stands in front of them. `--mirror` is push's only `--m*` option, so `--m`
# resolves (measured). Named miss: a remote configured to mirror
# (`git remote add --mirror=push`) mirrors on a plain `git push`, which no flag
# in the command shows.
_MIRROR_FLAG = re.compile(r"(?:^|\s)--" + _abbrev("mirror", 1) + _END)
MIRROR_REASON = (
    "a mirror push (`git push --mirror`), which can delete every remote branch and "
    "tag this clone lacks, the default branch included, and git does not check "
    "those deletions with the pre-push guard"
)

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
# directly against the `D`.
_SHORT_CLUSTER = re.compile(r"(?<!\S)-([A-Za-z]+)(?=[\s\\)`]|$)")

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
_DELETE_LONG = re.compile(r"(?:^|\s)--d(?:e(?:l(?:e(?:t(?:e)?)?)?)?)?(?:[\s\\)`]|=|$)")
_FORCE_LONG = re.compile(r"(?:^|\s)--forc(?:e)?(?:[\s\\)`]|=|$)")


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

# --- Working-tree discards ---------------------------------------------------
# `git checkout <path>`, `git restore <path>` and `git clean` throw away
# uncommitted work with no reflog entry. Unlike every rule above, these are
# CONDITIONAL: the shape alone is not enough, because the same commands are
# ordinary and frequent on a clean path, where they destroy nothing. See the
# module docstring's detection-scope bullet for the incident and for why the
# condition is what makes the rule affordable.
# Group 1 the global options (for the directory a `-C` names), 2 the tail.
_CHECKOUT = GitInvocation(r"checkout\b" + _TAIL, capture_opts=True)
_SWITCH = GitInvocation(r"switch\b" + _TAIL, capture_opts=True)
_RESTORE = GitInvocation(r"restore\b" + _TAIL, capture_opts=True)
_CLEAN = GitInvocation(r"clean\b" + _TAIL, capture_opts=True)

# A FORCED checkout or switch needs no path operand to destroy the tree, and
# this is where the first cut of this rule was wrong. `git checkout -f`
# overwrites every modified tracked file; `git checkout -f <branch>` and
# `git switch -f <branch>` do the same and then move HEAD. Both were silent:
# the bare form yields no operands so nothing was probed, and the branch form
# yields the branch name, which matches no path and reports no work.
#
# The exclusion that let this through was stated as "git already refuses a
# checkout that would clobber uncommitted changes" — true of a BARE checkout
# and false of a forced one, since `-f` exists precisely to override that
# refusal. Exactly the relation `--force` has to `git branch -d` above, missed
# one command over. When force is present the operands are irrelevant and the
# probe asks about the whole tree.
#
# `git switch` is matched only in this forced form. Bare `git switch <branch>`
# refuses on conflict the same way bare `checkout` does, and `git switch` takes
# no pathspec at all — `restore` is its path-facing counterpart and is matched
# separately.
# git accepts any UNAMBIGUOUS long-option abbreviation, and each command's
# abbreviation floor differs because it depends on that command's own option
# set. `_FORCE_LONG`/`_DELETE_LONG` above already carry this reasoning for
# `git branch`; not carrying it across to the new commands left
# `git checkout --f`, `git switch --di other` and `git clean --f` silent while
# each really discarded the tree.
#
# The floors, each read off the command's own `--` options:
#   checkout — `--force` is its only `--f*`, so `--f` resolves.
#   clean    — likewise `--f`.
#   switch   — `--force` and `--force-create` share every prefix of `--force`,
#              so git REFUSES `--f`/`--fo`/`--forc` as ambiguous (verified) and
#              only the full `--force` is spellable. `--discard-changes` shares
#              `--d` with `--detach`, so `--di` is its shortest resolving form.
_FORCE_DISCARD = re.compile(
    r"(?:^|\s)(?:"
    + "--" + _abbrev("force", 1) + _END
    + r"|--" + _abbrev("discard-changes", 2) + _END
    + r"|-[A-Za-z]*f[A-Za-z]*(?:[\s\\)`]|$)"
    + r")"
)

# `git restore --staged <path>` rewrites the INDEX from HEAD and never touches
# the working tree, so it destroys nothing a probe of the working tree can see
# — it is the canonical "unstage this" command, and prompting on it would be
# the routine prompt this whole rule is shaped to avoid. `--staged --worktree`
# together DO touch the tree, so only the staged-without-worktree form is
# skipped. `-S`/`-W` are the short spellings, bundleable as `-SW`.
#
# Both take abbreviations, and the WORKTREE one is the dangerous half to miss:
# it appears under a NOT, so failing to match it drops the invocation entirely.
# `git restore --staged --w <path>` resets index AND worktree, and was silent.
# `--worktree` is restore's only `--w*` option and `--staged` its only `--st*`
# (`--source` shares only `--s`), so those are the floors.
_RESTORE_STAGED = re.compile(
    r"(?:^|\s)(?:--" + _abbrev("staged", 2) + _END
    + r"|-[A-Za-z]*S[A-Za-z]*(?:[\s\\)`]|$))"
)
_RESTORE_WORKTREE = re.compile(
    r"(?:^|\s)(?:--" + _abbrev("worktree", 1) + _END
    + r"|-[A-Za-z]*W[A-Za-z]*(?:[\s\\)`]|$))"
)

# Options whose VALUE is the next token, so that value is not a path operand.
# Narrow on purpose — an over-included token costs almost nothing, because the
# probe reports no work for a name that is not a file. The ones listed are the
# ones whose values plausibly collide with a real filename: `git checkout -b
# feature` in a tree holding a dirty file called `feature` would otherwise
# prompt. Long forms taking `=` need no entry; the `=` keeps them one token.
_VALUE_OPTS = frozenset(
    {"-b", "-B", "-t", "--track", "--orphan", "-s", "--source", "-e", "--exclude",
     "--conflict", "--pathspec-from-file"}
)


# A redirection's operator with the blanks after it. The number belongs to it only
# as a word of its own: `f2>out` names `f2`.
# `&>` and `&>>` are operators too, and the `&` of `2>&1` belongs to its operator: the
# tail now runs past both, so each is blanked whole instead of leaving `&1` as a path.
_REDIRECTION = re.compile(r"(?:(?<!\S)\d+)?(?<!\\)(?:<<<|<<-?|<>|&>>|&>|>>|<|>)&?(?:[ \t]|\\\r?\n)*")
# To the end of the line, a `\` there or not. Only after a blank that is not
# escaped: in `my\ #1.txt`, and in a word a `\`-newline joins, `#` is text.
_COMMENT = re.compile(r"(?<=[^\\][ \t])#[^\n]*")


def _arguments(scanned_tail: str, raw_tail: str) -> tuple[str, str] | None:
    """Both texts of a discard's or clean's tail with its redirections and
    comments blanked out, their offsets unchanged, or None when the end of a
    redirection's target cannot be told, which the caller asks about.

    Neither is an argument of git's. Read as one, `git clean -fd 2>/dev/null`
    was a clean of the path `/dev/null` rather than of the whole tree. Operators
    are found on the quote-stripped text, so a quoted `"#x"` or `">"` stays. A
    target ends where `_word_end` ends the raw word, so quotes and escaped
    blanks are part of it. One holding `$(...)`, a backtick or a process
    substitution (`>(tee log)`) is the None case: the tail may be cut inside it.
    """
    pieces = [scanned_tail, raw_tail]

    def blank(spans: list[tuple[int, int]]) -> None:
        for i, text in enumerate(pieces):
            kept, at = [], 0
            for start, end in spans:
                kept += [text[at:start], " " * (end - start)]
                at = end
            pieces[i] = "".join(kept) + text[at:]

    blank([m.span() for m in _COMMENT.finditer(scanned_tail)])
    raw = pieces[1]
    # A backtick that ends the tail closes a span git itself is in.
    limit = len(raw.rstrip())
    limit -= raw[:limit].endswith("`")
    spans: list[tuple[int, int]] = []
    at = 0
    while (m := _REDIRECTION.search(pieces[0], at)) is not None:
        end = _word_end(raw, m.end(), max(limit, m.end()))
        target = raw[m.end():end]
        # No target is one cut at the `&` of `2>&1`, or prose (`<path>`).
        if "$(" in target or "`" in target or (not target and raw[m.end():m.end() + 1] in tuple("<>(")):
            return None
        while raw[end:end + 1] == ")":  # closes a subshell git is in
            end += 1
        spans.append((m.start(), end))
        at = end
    blank(spans)
    return pieces[0], pieces[1]


def _operands(scanned_tail: str, raw_tail: str) -> list[str]:
    """The path operands in a `checkout`/`restore`/`clean` tail, given as
    `_arguments` leaves it.

    Tokenised against the QUOTE-STRIPPED tail so a quoted path containing
    spaces stays one token, then re-sliced out of the RAW tail at the same
    offsets to recover the real text — the round trip `strip_quoted_spans`'
    length-preserving placeholder exists for. Splitting the raw tail directly
    would tear `"my file.txt"` into two operands, neither of which is a path.

    After a `--` separator every remaining token is a path by definition, and
    that form is preferred when present. Without one, `git checkout main` and
    `git checkout main.py` are genuinely ambiguous — git resolves it by looking,
    and so does this: both are returned as candidates, and the probe reports no
    work for a branch name, so the ambiguity costs a pathspec argument rather
    than a parser. A trailing backslash is stripped because a line continuation
    abuts the token it follows, exactly as it does for `_SHORT_CLUSTER`.
    """
    tokens = [
        (scanned_tail[m.start():m.end()].rstrip("\\"),
         raw_tail[m.start():m.end()].rstrip("\\").strip("'\"`"))
        for m in re.finditer(r"\S+", scanned_tail)
    ]
    flags = [flag for flag, _ in tokens]
    if "--" in flags:
        return [real for _, real in tokens[flags.index("--") + 1:] if real]
    return _unseparated_operands(tokens)


def _names_a_tree_ish(scanned_tail: str) -> bool:
    """True when a `checkout` tail names a source tree BEFORE its `--`.

    `git checkout HEAD -- <path>` and `git checkout main -- <path>` write the
    named tree into the INDEX as well as the working tree, so they destroy
    staged work that a bare `git checkout -- <path>` cannot touch. Only the
    explicit `--` form is detected, because it is the only unambiguous one:
    without a separator, `git checkout HEAD f.txt` and `git checkout a.txt
    b.txt` are the same shape, and guessing between them is how this file
    acquired its false positives. Named in the module docstring's known misses.
    """
    tokens = [t for t in re.findall(r"\S+", scanned_tail)]
    if "--" not in tokens:
        return False
    before = tokens[: tokens.index("--")]
    skip_next = False
    for flag in before:
        if skip_next:
            skip_next = False
            continue
        if flag.startswith("-"):
            skip_next = flag in _VALUE_OPTS
            continue
        return True
    return False


def _unseparated_operands(tokens: list[tuple[str, str]]) -> list[str]:
    """Operands from a tail with no `--` separator."""
    operands: list[str] = []
    skip_next = False
    for flag, real in tokens:
        if skip_next:
            skip_next = False
            continue
        if flag.startswith("-"):
            skip_next = flag in _VALUE_OPTS
            continue
        if real:
            operands.append(real)
    return operands


# `git clean` refuses to delete anything without a force flag, and deletes
# nothing under `-n`/`--dry-run`, so neither shape is worth a prompt. Both
# accept a bundled cluster (`-fdx`, `-nd`), which is how they are usually
# typed.
# `--f` resolves for clean: `--force` is its only `--f*` option. See
# `_FORCE_DISCARD` for why each command's floor has to be read off its own
# option set rather than assumed.
_CLEAN_FORCE = re.compile(
    r"(?:^|\s)(?:--" + _abbrev("force", 1) + _END
    + r"|-[A-Za-z]*f[A-Za-z]*(?:[\s\\)`]|$))"
)
# `--dry-run` is clean's only `--d*` option, so `git clean -f --d` really is a
# dry run and prompting on it is pure noise. `_CLEAN_FORCE` two lines up got the
# abbreviation treatment while its sibling on the same predicate did not.
_CLEAN_DRY_RUN = re.compile(
    r"(?:^|\s)(?:--" + _abbrev("dry-run", 1) + _END
    + r"|-[A-Za-z]*n[A-Za-z]*(?:[\s\\)`]|$))"
)
# `-x` also removes ignored files; `-X` removes ONLY ignored files. Neither has
# a long form. Case matters, so these are two patterns rather than one.
#
# They are load-bearing rather than a refinement: `git status --porcelain` does
# not list an ignored file without `--ignored`, so a tree whose only untracked
# content is gitignored — a `.env`, a local config, a built directory — reported
# nothing and `git clean -fdx` sailed through silently, deleting exactly the
# files nothing recovers. Under `-X` the default `??` predicate is wrong in both
# directions at once: it prompted on untracked files `-X` will not touch, and
# stayed silent on the ignored ones it will.
_CLEAN_ALSO_IGNORED = re.compile(r"(?:^|\s)-[A-Za-z]*x[A-Za-z]*(?:[\s\\)`]|$)")
_CLEAN_IGNORED_ONLY = re.compile(r"(?:^|\s)-[A-Za-z]*X[A-Za-z]*(?:[\s\\)`]|$)")


def _line_kind(line: str) -> str:
    """What a `git status --porcelain` line says is at stake.

    The XY prefix is two columns, and column Y is the WORKING TREE. Reading the
    line as merely "`??` or not" over-prompts in three ordinary shapes, each
    verified against git: `M ` is staged with the worktree already matching the
    index, so `git checkout -- <path>` is a literal no-op; ` D` is deleted in
    the worktree, which a checkout RESTORES rather than destroys; and a
    `git restore --staged` on either never reaches the tree at all (handled by
    `_RESTORE_STAGED`, above). A prompt that fires on those becomes routine,
    which is how a checkpoint stops being read — the failure this whole rule is
    shaped to avoid.
    """
    if line.startswith("??"):
        return "untracked"
    if line.startswith("!!"):
        return "ignored"
    index, worktree = line[0:1], line[1:2]
    # Unmerged. A conflicted path holds resolution work that exists in no commit
    # and no reflog. `UD` in particular has `D` in the worktree column and was
    # classified "safe", so `git checkout -f` on a tree whose only status line
    # was `UD` threw away the resolution silently. A pathed `git checkout --`
    # refuses on an unmerged path, so this over-prompts slightly there — the
    # right side to err on.
    if "U" in (index, worktree) or index + worktree in ("DD", "AA"):
        return "worktree"
    if worktree not in (" ", "D", ""):
        return "worktree"
    # Column X — staged, with the worktree already matching. A PATHED discard
    # cannot reach this (it copies the index over a file that equals it), which
    # is why the first cut called it safe outright. A FORCED checkout can: it
    # moves HEAD and resets both index and worktree, so `M ` reverts and `A `
    # DELETES a file that was never committed anywhere. Measured — `git reset
    # --hard` on the identical tree already prompts, so calling it safe made the
    # two sibling rules disagree about the same state.
    return "index" if index not in (" ", "?", "") else "safe"


# `gh pr merge` — not destructive in the reset/force-push sense, but it is
# outward-facing and effectively irreversible: it publishes to a shared branch,
# can trigger deploys, and `--delete-branch` removes the source.
#
# It is here because AUTHORIZATION is the thing that fails, and a hook cannot
# read authorization. Observed twice in one session: two PRs merged that the
# user had asked to be *built*, not shipped — once by carrying a "merge and
# clean" instruction forward from an earlier, unrelated task. Both had to be
# reverted, one after review found it broken.
#
# So the prompt is unconditional rather than clever. When the merge IS
# authorized it costs a keystroke; when it is not, it is the only thing between
# an assumption and a shared branch. Unlike a rule stated in conversation, it
# survives compaction — which is exactly when the carry-forward mistake happens.
# Tokens between `gh` and `pr merge` are skipped so global options and their
# values match (`gh --repo owner/name pr merge`) — a value can contain `/`, so
# they are matched as generic tokens rather than a `[-\w]` word class, which
# missed exactly that shape.
#
# Separators are `_SEP` — horizontal whitespace, or a backslash line
# continuation — never a bare `\s`. `\s` matches a newline, so the skip walked
# across line breaks into an unrelated command and `gh auth status` + newline +
# `echo pr merge` fired. `_PUSH`/`_RESET` already exclude `\n` for this exact
# reason (see their comment above).
#
# But excluding the newline outright was ALSO wrong, and briefly shipped that
# way: `gh \`+newline+`pr merge` is an ordinary multi-line invocation and became
# a silent bypass. A continuation is a joined line, not a new command, so it is
# a separator; a bare newline is not.
#
# `_SEP` must be used at EVERY separator position, including between `pr` and
# `merge`. A first pass applied it to the `gh`→token and token→token positions
# and left the subcommand pair as `[ \t]`, which moved the identical bypass one
# token to the right — `gh pr \`+newline+`merge` was still silent. Same bug,
# different position, caught only by a review pass that re-probed the fix.
#
# The first `pr merge` after `gh` wins, with no lookahead. An earlier `(?!pr…)` guard was there to
# stop the skip running past the first `pr`, but taking the first match does that for free and
# the guard had its own bug: it could not skip a token that merely began with
# `pr`, so `gh --repo pr-tools/x pr merge` — and, after that was narrowed,
# `gh --repo pr pr merge` — were misses. Shortest-match-first handles both.
#
# The optional extension matches `gh.exe` / `gh.cmd`, ordinary spellings on
# this repo's primary platform, which bare `\bgh\s` missed entirely.
#
# `merge(?![\w-])` rather than `merge\b`: `\b` ends at a hyphen, so
# `gh pr merge-queue status` — a real, read-only subcommand — was prompting.
#
# Known misses, stated rather than implied: a shell alias, and a case variant
# (`GH pr merge` — PowerShell resolves commands case-insensitively). A regex
# cannot resolve an alias. Named here so the gap is a known limitation rather
# than a surprise. A merge through `gh api` is `_api_merges`, below.
# `_SEP` is defined once, above, and shared with `_PUSH`/`_RESET`. The
# extension group is case-folded: it exists because Windows is the primary
# platform, and that shell resolves `gh.EXE` as readily as `gh.exe`, so a
# case-sensitive group would have been the same inconsistency one more time.
#
# The escaped dot sits OUTSIDE the case-folding group deliberately. With it
# inside, the source text would contain a letter-colon-backslash run, which the
# conformance guard's Windows-drive-path scanner flags as a hardcoded developer
# path. Same match either way; this spelling avoids the false alarm.
_GH_NAME = r"\bgh(?:\.(?i:exe|cmd|bat|com|ps1))?"


class _GhPrMerge:
    """`gh`, any tokens, `pr merge`, found in linear time.

    As one lazy regex it walked the rest of the line again from every `gh` on it:
    22 s on an 84 KB `gh api gh api ...`, past the hook's timeout, which lets the
    call through. What one `gh` cannot reach, no later `gh` on the same run of
    tokens can, so a run is read once.
    """

    _HEAD = re.compile(_GH_NAME + _SEP)
    _RUN = re.compile(r"(?:[^\s&|;]+" + _SEP + r")*")
    _VERB = re.compile(r"(?<=[ \t\n])pr" + _SEP + r"merge(?![\w-])")

    def finditer(self, text: str):
        at = end = 0
        while (head := self._HEAD.search(text, at)) is not None:
            if head.end() > end:
                end = self._RUN.match(text, head.end()).end()
            # `merge` starts no later than `end`; one more character for its lookahead.
            verb = self._VERB.search(text, head.end(), end + len("merge") + 1)
            if verb is not None:
                yield head
            at = verb.end() if verb is not None else max(end, head.end())

    def search(self, text: str):
        return next(self.finditer(text), None)


_GH_PR_MERGE = _GhPrMerge()


# A merge through `gh api`: a `PUT` to one of three routes, or a GraphQL call of
# one of three mutations. Only `gh api` itself is found on the quote-stripped
# text; its words are then read from the raw text at the same offsets, because
# the route, the method and the query are usually quoted.
# `gh` takes options before `api` too, and PowerShell continues a line with a backtick.
# The option count is capped so that a long run of `gh -a` is not read again from each `gh`.
# One flat repeat: around `_SEP`, itself a repeat, a second one took exponential time.
_API_SEP = r"(?:[ \t]|\\\r?\n|`\r?\n)+"
_GH_API = re.compile(
    r"(" + _GH_NAME + r")" + _API_SEP + r"(?:-[^\s&|;]*" + _API_SEP + r"(?:[^\s&|;-][^\s&|;]*" + _API_SEP + r")??){0,6}"
    + r"api(?![\w-])"
)
_API_BLANKS = re.compile(_API_SEP[:-1] + "*")
_TICK = re.compile(r"(?<!\\)`")
_MAY_MERGE = re.compile(r"(?i)/merge|auto_?merge|mergePullRequest|enqueuePullRequest|\$'")
# The two halves of a merge as plain text, for a call that was read only in part.
_PUT_TEXT = re.compile(r"(?i)(?:-X|--method)[ \t=]*[\"']?PUT\b")
# The number may be joined in: `("repos/o/r/pulls/" + $n + "/merge")`.
_ROUTE_TEXT = re.compile(r"(?i)\bpulls/[^;\r\n]{1,200}?/(?:merge|ccr/auto_merge)\b")
# Quoting a word reader can lose its place in: a substitution, `$'...'`, an escaped
# quote, a `${...}` that is more than a name, and PowerShell's parentheses,
# here-strings and backtick escapes. A `(` a reader stopped at is one too.
_HARD_QUOTING = re.compile(r"[(]|\$['\"]|\\['\" \t]|\$\{\w+[^\w}]|@['\"]\r?\n|`(?!\r?\n)")
_QUOTING = re.compile(r"\$(?=\")|[\\\"'`\r\n]")
_ALL_EXPANSION = re.compile(r"\$|`(?!\r?\n)")
# A PowerShell here-string. Its text ends only at the closing mark, so an apostrophe in
# it is no quote. One left open runs to the end, so that the text is read once.
_PS_HERE_STRING = re.compile(r"@(['\"])[ \t]*(?=\r?\n).*?(?:\n\1@|\Z)", re.S)
_PS_ESCAPED_QUOTE = '`"'
_PS_CONTINUATION = re.compile(r"`(?=\r?\n)")
# How a merge route ends. Whatever comes before `pulls/` (a slash, a host, a
# variable for the repository) is the same merge. A variable may also hold everything
# up to the pull request's number or the `/merge` after it.
_API_MERGE_ENDS = ("/merge", "/merge-async", "/ccr/auto_merge")
_API_ROUTE_IN_VARIABLE = re.compile(
    r"\$(?:(?:env:)?\w+|\{[^}]*\}|\([^()]*\))(?:/(?:\d+|\$\w+|\$\{[^}]*\}))?/(?:merge|merge-async|ccr/auto_merge)"
)
_API_GRAPHQL = re.compile(r"(?i)(?:.*/)?graphql/*")
_GRAPHQL_MERGE_NAME = re.compile(r"\b(?:mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest)\b")
_GRAPHQL_MERGE = re.compile(_GRAPHQL_MERGE_NAME.pattern + r"\s*\(")
# A GraphQL string or comment: text the query sends, not a mutation it calls.
# Group 1 (a block string) or 2 is set on a string that never closes. It is matched all the same, so that the
# text is read once, and kept (`_graphql_code`).
_GRAPHQL_TEXT = re.compile(
    r'"""(?:[^"\\]|\\.|"(?!""))*(?:"""|(\\?\Z))|"(?:[^"\\\n]|\\.)*(?:"|((?=\n)|\\?\Z))|#[^\n]*', re.S
)
# `gh api`'s options that take a value. The one-letter flag that takes none is `-i`.
_API_VALUE_SHORT = "XfFHqtp"
_API_VALUE_LONG = frozenset({
    "--method", "--field", "--raw-field", "--header", "--input", "--jq", "--template",
    "--preview", "--cache", "--hostname",
})
# Characters read per command, as a multiple of its length: `gh api $(gh api $(...`
# would otherwise be walked once per level. Past it the call is taken for a merge that
# no prefix authorizes. The floor is for a short script of nested calls.
_API_READ_LIMIT = 4
_API_READ_FLOOR = 500_000


def _api_call(words: list[str]) -> tuple[list[str], str | None, list[str]]:
    """`(operands, method, field values)` of one `gh api` call's unquoted words.
    The method is the last one given, as `gh` reads it, or None."""
    operands: list[str] = []
    method: str | None = None
    fields: list[str] = []
    rest_of = iter(words)
    for word in rest_of:
        option, value = "", None
        if word == "--":
            operands += rest_of
            break
        if word.startswith("--"):
            option, eq, rest = word.partition("=")
            if option not in _API_VALUE_LONG:
                continue
            value = rest if eq else None
        elif word.startswith("-") and len(word) > 1:
            at = next((k for k, ch in enumerate(word) if k and ch in _API_VALUE_SHORT), None)
            if at is None:
                continue
            option = "-" + word[at]
            value = word[at + 1:] or None
            if value is not None and value[0] == "=":
                value = value[1:]
        else:
            operands.append(word)
            continue
        if value is None:
            value = next(rest_of, "")
        if option in ("-X", "--method"):
            method = value
        elif option in ("-f", "-F", "--field", "--raw-field"):
            fields.append(value)
    return operands, method, fields


def _expands(word: str) -> bool:
    """True when the shell fills in part of `word`, so its text is not what runs."""
    return "$" in word or "`" in word


def _is_merge_route(word: str) -> bool:
    route = word.rstrip("/").lower()
    if not route.endswith(_API_MERGE_ENDS):  # `${URL##*/}` holds a `#` that cuts nothing
        route = re.split(r"[?#]", route, maxsplit=1)[0].rstrip("/")
    if not route.endswith(_API_MERGE_ENDS):
        return False
    return "/pulls/" in "/" + route or _API_ROUTE_IN_VARIABLE.fullmatch(route) is not None


def _graphql_code(text: str) -> str:
    """`text` without its GraphQL strings and comments."""
    return _GRAPHQL_TEXT.sub(lambda m: " " if m.group(1) is None and m.group(2) is None else m.group(), text)


def _is_api_merge(words: list[str]) -> bool:
    operands, method, fields = _api_call(words)
    if any(_is_merge_route(o) for o in operands):
        if method is None:
            # A word that is all expansion may hold the method (`gh api $OPTS <route>`).
            return any(_ALL_EXPANSION.match(o) and not _is_merge_route(o) for o in operands)
        return method.strip().upper() == "PUT" or _expands(method)
    if any(_API_GRAPHQL.fullmatch(o) for o in operands):
        for field in fields:
            # The text is stripped first, so no pattern here has to read past a comment:
            # one that did took exponential time on a run of `#`.
            if field.startswith("query=") and _GRAPHQL_MERGE.search(_graphql_code(field)):
                return True
    return False


def _is_half_a_merge(words: list[str], rest: str) -> bool:
    """True when a call that reads as no merge names one half of it (a merge route,
    a `PUT` with no route, `graphql` with no query) or neither, and the text up to
    the next call holds the rest. The caller asks this only of a call whose quoting
    the word readers may have lost their place in, so that what follows went unread."""
    operands, method, fields = _api_call(words)
    if any(_API_GRAPHQL.fullmatch(o) for o in operands) and not any(f.startswith("query=") for f in fields):
        return _GRAPHQL_MERGE_NAME.search(rest) is not None
    routes = [o for o in operands if "/" in o]
    # With no method either, a call to something else (`gh api user`) was read well enough.
    unread = not routes if method is not None else operands in ([], ["api"])
    route_there = any(_is_merge_route(o) for o in routes) or (unread and _ROUTE_TEXT.search(rest) is not None)
    if not route_there:
        return False
    return _PUT_TEXT.search(rest) is not None if method is None else method.strip().upper() == "PUT"


def _query_from_command(words: list[str]) -> bool:
    """True when a GraphQL call's query comes from a command substitution."""
    operands, _, fields = _api_call(words)
    return any(_API_GRAPHQL.fullmatch(o) for o in operands) and any(
        f.startswith("query=") and ("$(" in f or "`" in f) for f in fields
    )


def _api_merges(command: str, scanned: str) -> list[int]:
    """Where each `gh api` call that merges a pull request, queues it or turns on
    its auto-merge starts in `command`, whose quote-stripped twin is `scanned`. A -1
    says the command was too long to read to its end.

    Known misses, stated rather than implied: a route that is wholly a variable
    (`gh api -X PUT "$ROUTE"`) or whose last part is one, a GraphQL query from
    a file, a variable or standard input, and `gh` or `api` typed inside quotes
    (`gh "api" ...`), as for `gh pr merge`. Asking on the first two would prompt
    on ordinary API calls."""
    found: list[int] = []
    if not _MAY_MERGE.search(command) and not _MAY_MERGE.search(_QUOTING.sub("", command)):
        return found  # no route or mutation to find, however long the script of calls
    left = max(_API_READ_LIMIT * len(command), _API_READ_FLOOR)
    # The command as PowerShell reads it, at the same offsets.
    ps = _PS_HERE_STRING.sub(lambda m: "'" + "x" * (len(m.group()) - 2) + "'", command)
    ps = _PS_CONTINUATION.sub(r"\\", ps)
    # Tried beside the other, not in its place: in a single-quoted string the backtick
    # escapes nothing.
    ps_escaped = ps.replace(_PS_ESCAPED_QUOTE, "xx")

    hard_quoting = _HARD_QUOTING.search(command) is not None

    def words_of(text: str, start: int, limit: int | None, word_end) -> tuple[list[str], int]:
        nonlocal left
        words, before = [], start
        for a, b in _command_words(text, start, limit, word_end):
            # Between two words stand only blanks and redirections, whose target is no operand.
            if "<" not in text[before:a] and ">" not in text[before:a]:
                words.append(_unquote(text[a:b]))
            before = b
        left -= before - start
        return words, before

    def merges_in(words: list[str], text: str, start: int, limit: int | None) -> bool:
        nonlocal left
        if left < 0 or _is_api_merge(words):
            return True
        if not _query_from_command(words):
            return False
        # Where the `$(...)` ends and which quotes are GraphQL's is not worth telling
        # apart, so a mutation's name anywhere after such a call asks.
        end = len(text) if limit is None else limit
        left -= end - start
        return left < 0 or _GRAPHQL_MERGE_NAME.search(text, start, end) is not None

    def reads_as_merge(text: str, start: int, limit: int | None = None) -> bool:
        # Read both ways: nested and `$'...'` quotes are clear to the second alone, and
        # some of PowerShell's, which it misreads, to the first.
        words, stop = words_of(text, start, limit, _word_end)
        if merges_in(words, text, start, limit):
            return True
        if not hard_quoting:
            return False
        nested, nested_stop = words_of(text, start, limit, _nested_word_end)
        if merges_in(nested, text, start, limit):
            return True
        # Past plain quoting alone, a reader is sure of where the call ends.
        # What stopped it, past blanks, counts as read.
        stopped = _API_BLANKS.match(text, max(stop, nested_stop)).end()
        if _HARD_QUOTING.search(text, start, stopped + 1) is None:
            return False
        rest = command[start:upto]
        return _is_half_a_merge(words, rest) or _is_half_a_merge(nested, rest)

    upto = len(command)
    tick = -1  # the next backtick; searched for again only once a call has passed it
    # Each call is read from its own name, even inside another call's words: skipping
    # one there once hid a real merge behind a call in backticks.
    calls = list(_GH_API.finditer(scanned))
    for k, m in enumerate(calls):
        start = m.end(1)
        upto = calls[k + 1].start() if k + 1 < len(calls) else len(command)
        if tick < start:
            next_tick = _TICK.search(command, start)
            tick = next_tick.start() if next_tick else len(command)
        # Every reading is tried. A backtick does not say whether the call stands inside
        # a span: an earlier stray one (a comment, PowerShell's `n) shifts the pairs, and
        # trusting them once cut a real merge short.
        merges = reads_as_merge(command, start) or (
            (tick < len(command) and reads_as_merge(command, start, tick))
            or (ps != command and reads_as_merge(ps, start))
            or (ps_escaped != ps and reads_as_merge(ps_escaped, start))
        )
        if merges:
            found.append(m.start())
        if left < 0:
            found.append(-1)  # what follows is unread, so nothing vouches for it
            break
    return found


# Named so `main()` can suppress THIS reason alone under `ALLOW_PR_MERGE=1`,
# without touching the force-push, reset and branch-delete checks. The narrow
# variable exists
# because `multi-pr` and `multi-lite` merge as an ordinary loop step of a long
# unattended run — an audit of every mutating command those skills emit found
# the merge prompt was the only NEW thing standing in their way. Silencing it
# with the broad `ALLOW_DESTRUCTIVE_GIT` would have disarmed force-push,
# branch-delete and
# `reset --hard` for the same commands, which is a strictly worse trade.
# An inline `ALLOW_PR_MERGE=1` env-assignment prefix authorizes a merge only when it
# heads that merge's own simple command, where a shell actually treats it as an
# assignment for that command. What may sit between the start of the merge's
# segment and `gh`: the prefix, alone or among other `NAME=value` assignments.
_WS = r"(?:[ \t]|\\\r?\n)"  # a `\`-continued newline is still the same command
_MERGE_AUTH_HEAD = re.compile(
    r"\s*(?:[A-Za-z_]\w*=\S*" + _WS + r"+)*?ALLOW_PR_MERGE=1" + _WS + r"+(?:[A-Za-z_]\w*=\S*" + _WS + r"+)*"
)
_SEGMENT_SEPARATORS = "&|;\n({"


def _segment_start(scanned: str, end: int) -> int:
    """Index where the simple command containing position `end` begins: after the last
    separator before it, where a backslash-continued newline is not a separator."""
    for i in range(end - 1, -1, -1):
        if scanned[i] in _SEGMENT_SEPARATORS:
            continued = scanned[i] == "\n" and scanned[:i].rstrip("\r").endswith("\\")
            if not continued:
                return i + 1
    return 0


def _every_merge_is_authorized(scanned: str, command: str) -> bool:
    """True when every `gh pr merge` and every `gh api` merge in `command`, whose
    quote-stripped twin is `scanned`, is the command its own `ALLOW_PR_MERGE=1` prefix heads.

    The prefix authorizes the one simple command it is part of. Matching it anywhere let a
    later, unrelated segment authorize an earlier merge (`gh pr merge 27; ALLOW_PR_MERGE=1
    true`), and let one prefixed merge carry an unprefixed second one.
    """
    merges = [m.start() for m in _GH_PR_MERGE.finditer(scanned)] + _api_merges(command, scanned)
    if not merges:
        return False
    for at in merges:
        if at < 0:
            return False
        start = _segment_start(scanned, at)
        if not _MERGE_AUTH_HEAD.fullmatch(scanned[start:at]):
            return False
    return True

MERGE_REASON = (
    "a PR merge, which publishes to a shared branch and cannot be cleanly "
    "undone — confirm the user actually asked for this MERGE, not just for "
    "the work to be built"
)


DISCARD_REASON = (
    "a discard of uncommitted work — `git checkout <path>` and `git restore "
    "<path>` restore from the index, NOT from your last edit, so a file changed "
    "since it was last staged loses those changes with no reflog entry; the "
    "path(s) named here hold such changes right now"
)

# A forced checkout or switch names no path and is not a `<path>` form, so
# `DISCARD_REASON`'s wording — which asserts something about "the path(s) named
# here" — is false of it. That is the same defect `UNCHECKED_REASON` was split
# out to fix, left in the branch it was diagnosed from.
WHOLE_TREE_REASON = (
    "a FORCED checkout or switch (`-f` / `--discard-changes`), which overrides "
    "git's own refusal to clobber uncommitted changes — it resets the whole "
    "working tree and index, and overwrites untracked files colliding with the "
    "target branch; this tree holds work that would not survive it"
)

UNCHECKED_REASON = (
    "a command that can discard uncommitted work, whose safety check COULD NOT "
    "BE RUN — this reason means the hook was unable to look, not that it found "
    "work at stake"
)


def _unchecked(reason: str, why: str) -> str:
    """An unchecked reason, with why its check could not run when that is known."""
    return f"{reason} (why: {why})" if why else reason


CLEAN_REASON = (
    "`git clean`, which deletes untracked files outright — the path(s) named "
    "here hold untracked files right now, and nothing recovers them"
)


STASH_REASON = (
    "`git stash` while a merge, cherry-pick or revert is in progress — the "
    "stash resets the tree and drops MERGE_HEAD / CHERRY_PICK_HEAD / REVERT_HEAD, "
    "so the next commit silently loses one side of the operation (no conflict "
    "markers, tests can stay green). To look at another version of a file use "
    "`git show <ref>:<path>`, or do the experiment in a scratch worktree"
)

STASH_UNCHECKED_REASON = (
    "`git stash` whose safety check COULD NOT BE RUN — the hook could not tell "
    "whether a merge, cherry-pick or revert is in progress, and a stash during "
    "one drops MERGE_HEAD and loses a side of it"
)

# A deliberate skip, not a failure: probing every directory would break the
# `HOOK_WORST_CASE_SECONDS` it declares, so the hook asks instead. Saying "COULD NOT
# BE RUN" here reported a fault that never happened.
STASH_MULTI_DIR_REASON = (
    "`git stash` in more than one directory, which this hook did not probe "
    "(it checks one directory per command) — check each directory for a merge, "
    "cherry-pick or revert in progress, since a stash during one drops "
    "MERGE_HEAD and loses a side of it"
)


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


_WINDOWS = os.name == "nt"  # a test replaces this, not `os.name`, which pathlib reads
_DRIVE_PATH = re.compile(r"(?:/cygdrive)?/([A-Za-z])(/.*)?", re.DOTALL)


def _drive_path(base: str, path: str, file: bool = False) -> str:
    """`path`, a `-C` value or (with `file`) a file operand, as Windows spells it
    when it is a Git Bash or Cygwin drive path (`/c/x`, `/c`, `/cygdrive/c/x`);
    every other path unchanged.

    Windows only, because `/c/x` is an ordinary path elsewhere. The shell turns
    it into `C:/x` before git sees it, but this hook reads the raw text, where
    Windows takes it for a folder `c` on the current drive. Translated only when
    `path` is no directory as given (from `base`) and the translation is one, so
    a path that maps nowhere is still reported as not found. For an operand,
    anything that exists counts, a file as well as a directory.
    """
    m = _DRIVE_PATH.fullmatch(path) if _WINDOWS else None
    there = os.path.lexists if file else os.path.isdir
    if m is None or there(os.path.join(base, path)):
        return path
    native = m.group(1).upper() + ":" + (m.group(2) or "/")
    return native if there(native) else path


def _probe_paths(base: str, operands: list[str]) -> tuple[list[str], list[str]]:
    """`operands` as git is to be asked about them, and the ones to ask the user
    about instead.

    git refuses `/c/x` as outside the repository, and `_holds_work` reads one
    refused path as nothing at stake, while Git Bash hands the real command
    `C:/x`. So a drive path is translated as `_drive_path` says, and one that
    exists neither way is not probed at all but returned second: this hook
    cannot tell what it names. Every other path stays as it is.
    """
    paths: list[str] = []
    lost: list[str] = []
    for operand in operands:
        path = _drive_path(base, operand, file=True)
        if (
            _WINDOWS and path == operand and _DRIVE_PATH.fullmatch(path)
            and not os.path.lexists(os.path.join(base, path))
        ):
            lost.append(operand)
        else:
            paths.append(path)
    return paths, lost


class _Unresolved(str):
    """A `-C` target only the shell can work out, as the command spells it.
    `_Probes.git` never runs git there: it answers as for a directory that is
    not found."""


_QUOTED_SPAN = re.compile(r"""\"[^"]*\"|'[^']*'""")
_GLOB = re.compile(r"[*?\[]")
# cmd's `%NAME%`, with its `%NAME:a=b%` and `%NAME(x86)%` forms. A name that
# starts with a digit is left out: `a%20b%20c` is percent-encoded text.
_CMD_VARIABLE = re.compile(r"%[A-Za-z_][^%]*%")


def _shell_only(word: str) -> bool:
    """True when only the shell can work out the directory `word`, one raw `-C`
    value, names: it holds a `$` or a backtick, starts with `~`, holds a glob
    character outside quotes or, on Windows, a cmd `%NAME%`.

    Quotes exempt only a glob. A single-quoted `$` inside a double-quoted
    wrapper body is still expanded, and cmd expands `%NAME%` inside quotes.
    """
    return (
        "$" in word or "`" in word or word.lstrip("'\"").startswith("~")
        or _GLOB.search(_QUOTED_SPAN.sub("", word)) is not None
        or (_WINDOWS and _CMD_VARIABLE.search(word) is not None)
    )


def _invocation_dir(opts: str, scanned: str, cwd: str) -> str | None:
    """The directory one git invocation runs in, from its raw global options.

    Each `-C <dir>` moves it, relative to the one before, the way git applies
    repeated `-C`, with a Git Bash drive path read as `_drive_path` says. `None`
    when this hook cannot name the repository:
    `--git-dir`/`--work-tree` or a `GIT_DIR=`/`GIT_WORK_TREE=` anywhere in the
    command.

    `_Unresolved` when any `-C` value is one `_shell_only` names, decided on the
    text before any path is joined: `normpath` turns `$REPO/..` into the hook's
    own directory, which exists.
    """
    if re.search(r"--(?:git-dir|work-tree)\b", opts) or _names_a_git_env_repo(scanned):
        return None
    d = cwd
    moves = list(_DASH_C.finditer(opts))
    words = [c.group(1) for c in moves]
    if any(_shell_only(w) for w in words):
        return _Unresolved(" -C ".join(words))
    for w in words:
        # Not `_unquote`, which would eat the backslashes of a Windows path.
        to = _drive_path(d, _QUOTED_SPAN.sub(lambda q: q.group()[1:-1], w).strip("'\""))
        d = os.path.normpath(os.path.join(d, to))
    return d


# --- History rewrites and branch changes git does not refuse -------------------
# A rebase (or a rebasing `git pull`) of commits already on a remote-tracking
# branch, a `switch -C`/`checkout -B` over a branch whose commits are nowhere
# else, and a merging switch (`-m`, `--merge`, `--conflict`) over staged work.
# Each is CONDITIONAL, like the discards above: the same commands are routine
# when nothing is at stake, so each probes first.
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

REBASE_REASON = (
    "a rebase (`git rebase`, or `git pull` with rebase) that rewrites commits "
    "already on a remote-tracking branch — publishing the result takes a "
    "force-push, and anyone who based work on the old commits is left holding "
    "duplicates (a rebase of local-only commits does not ask)"
)
BRANCH_RESET_REASON = (
    "`git switch -C` / `git checkout -B` over an existing branch holding commits "
    "that are on no other branch, tag, remote-tracking branch or the start point — "
    "the reset orphans them, recoverable only from the reflog and only within its "
    "expiry window"
)
HISTORY_UNCHECKED_REASON = (
    "a rebase, a `git pull` or a branch change whose safety check COULD NOT BE RUN "
    "— the hook could not tell whether it rewrites commits already on a "
    "remote-tracking branch, orphans a branch's commits or puts staged changes at "
    "risk; this reason means it was unable to look, not that it found something "
    "at stake"
)
MERGE_SWITCH_REASON = (
    "a merging branch change (`-m`, `--merge` or `--conflict`) while changes are "
    "staged — git documents that staged changes may be lost this way (recent git "
    "refuses instead); commit or stash them first"
)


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


