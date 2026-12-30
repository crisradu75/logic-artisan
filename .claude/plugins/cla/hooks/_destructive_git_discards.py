#!/usr/bin/env python3
r"""The working-tree rules of `ask-destructive-git.py`: a hard reset, a
`git checkout`/`git restore` of a path, a forced checkout or switch, and
`git clean`.

Pure text: the matchers and flag patterns, and the functions that read a tail's
path operands and a `git status --porcelain` line. Nothing here runs git; the
`git status` call that says whether work is at stake is in
`_destructive_git_probes.py`. Every matcher reads text that hook's `_scan` has
already quote-stripped, part by part.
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
from _destructive_git_common import _END  # noqa: E402
from _shell_read import _TAIL, _abbrev, _word_end  # noqa: E402

# `--hard` is `git reset`'s ONLY `--h*` option, so the floor is 1 and
# `git reset --h` is an ordinary hard reset. It went unmatched — the loosest
# abbreviation in the file, on the rule the module docstring names first.
_HARD_FLAG = re.compile(r"(?:^|\s)--" + _abbrev("hard", 1) + _END)

# --- Working-tree discards ---------------------------------------------------
# `git checkout <path>`, `git restore <path>` and `git clean` throw away
# uncommitted work with no reflog entry. Unlike a hard reset, a forced push or a
# forced branch delete, these are CONDITIONAL: the shape alone is not enough,
# because the same commands are ordinary and frequent on a clean path, where they
# destroy nothing. See the detection-scope bullet in `ask-destructive-git.py`'s
# module docstring for the incident and for why the condition is what makes the
# rule affordable.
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
# refusal. Exactly the relation `--force` has to `git branch -d`, missed
# one command over. When force is present the operands are irrelevant and the
# probe asks about the whole tree.
#
# `git switch` is matched only in this forced form. Bare `git switch <branch>`
# refuses on conflict the same way bare `checkout` does, and `git switch` takes
# no pathspec at all — `restore` is its path-facing counterpart and is matched
# separately.
# git accepts any UNAMBIGUOUS long-option abbreviation, and each command's
# abbreviation floor differs because it depends on that command's own option
# set. `_FORCE_LONG`/`_DELETE_LONG` (`_destructive_git_branch_stash.py`) already
# carry this reasoning for `git branch`; not carrying it across to the new
# commands left `git checkout --f`, `git switch --di other` and `git clean --f` silent while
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
