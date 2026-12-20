#!/usr/bin/env python3
"""The shared PreToolUse dispatch loop and its helpers: the in-process hook
runner, the guard declarations, the handler budget, and the output caps.

`run_dispatch()` is the one loop both dispatchers run. It loads each sibling
guard's script as a standalone module (one Python interpreter instead of one per
guard), reads what the guard declares about itself (`read_declaration`), and
calls its `main()` with stdin/stdout/stderr redirected. The guard files are never
modified by this module; it only orchestrates them. It also holds the budget the
dispatchers spend (`HANDLER_TIMEOUT_SECONDS`, `Deadline`) and the bounded
`run_git` the hooks with git calls share, since a git timeout is a budget figure.

The shell-text helpers every git-matching guard imports (`strip_quoted_spans`,
`GitInvocation`, `GIT_CMD`, `GIT_SEP`) live in `_shell_text.py`, which imports
nothing from here. Some hooks still import from this module (`run_git`,
`clone_paths`, `Deadline`), so it loads them and they import from it: keep it
import-cheap and side-effect-free, because a failure here takes out the runner
and those hooks at once.

A hook that crashes (fails to load, or raises out of `main()`) is still
treated as fail-open — a guard must never wedge the workflow — but the
dispatcher must not go silent about it and must not let one broken sibling
take out the ones after it in the list. `load_declared_hook()` isolates a load
failure to just that one hook, and `run_dispatch()` tracks `HookResult.errored`
across a run and surfaces it.

What it does with a failed guard: exit 0, report an errored ADVISORY guard as
`additionalContext`, and escalate an errored ENFORCING guard to
`permissionDecision: "ask"`. Never a non-zero exit, because Claude Code then
discards stdout, which turns a pending `ask` into an allow, and shows only the
first line of stderr. The enforcing/advisory split is the
load-bearing part: an enforcing guard that failed to load did not run its check,
and from the outside that is indistinguishable from one that ran and allowed.
stderr alone cannot carry it, because stderr from an exit-0 hook reaches the
debug log only, where Claude never sees it.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType
from typing import NamedTuple

_HOOKS_DIR = Path(__file__).resolve().parent


# --- Handler budget ---------------------------------------------------------
# Claude Code kills a hook handler at the `timeout` declared for it in
# hooks.json, and a killed handler is enforcement that did not run — the worst
# possible outcome, because from the outside it is indistinguishable from a
# guard that ran and allowed the call.
#
# Two things keep the dispatchers inside that ceiling:
#   1. The `HOOK_WORST_CASE_SECONDS` each guard declares (see "Guard
#      declarations" below), what it can spend in subprocesses, asserted in
#      aggregate by the wiring test.
#   2. `Deadline` below, which `run_dispatch()` consults before starting each
#      SKIPPABLE guard (a warning, or a best-effort ask). When too little budget
#      is left for THAT guard's worst case, it is skipped and SAID SO rather
#      than being silently lost to a kill mid-run.
#
# Only skippable guards are ever skipped. An enforcing hook always runs, even
# past the budget — a late block still blocks, whereas a dropped block is a
# silent failure. Losing a warning is the acceptable half of that trade.
#
# HANDLER_TIMEOUT_SECONDS mirrors the `timeout` in hooks.json; the wiring test
# asserts the two agree, so raising one without the other fails the suite.
#
# 15s, not 10s. The ceiling has to be derived from what the guards actually need,
# not picked first and the guards starved to fit it. Squeezing the rev-parse calls to
# 2s did make the sum fit 10s — and made a BLOCKING guard fail open under load,
# because a `rev-parse` on a busy Windows machine can genuinely exceed 2s once
# process-spawn cost is counted. A guard that silently allows the thing it exists
# to block is far worse than a rare slow handler: the ceiling only costs anything
# in the pathological case (a wedged git), and 15s buys correctness there that
# 10s did not.
HANDLER_TIMEOUT_SECONDS = 15.0

# Left for the dispatcher's own compose/print work after the last hook returns,
# plus interpreter startup before the first one begins. Both fall outside the
# window `Deadline` can observe -- `Deadline` is constructed inside `main()`, so
# its clock starts after the shell wrapper has already run.
#
# Raised from 1.5 after measuring, because the run-each-candidate interpreter
# probe in `hooks.json` moved a full Python startup INTO that unobservable
# window and the reserve was never resized with it.
#
# MEASURED, and the spread is the point (Windows, Git Bash, `bash -c "<probe>
# true"` minus `bash -c true`):
#
#     quiet machine     net median 0.66-0.89s
#     loaded machine    net 5.5-7.1s, single samples to 10.8s
#
# So the honest position is that NO fixed constant covers this: the probe's cost
# swings ~70x with machine load, and 3.0 is a better guess than 1.5 rather than
# a proven ceiling. It comfortably covers the quiet case, which 1.5 did not.
#
# A threshold TEST on this number was written and then removed: it measured
# 4.01s under full-suite load while passing standalone, so it failed on exactly
# the machines that are busy. In a repo whose only gate is the local run, a
# flaky assertion is worse than none — it trains people to ignore the suite.
#
# THE MEASURED PATH, which replaces the guess where the shell allows it:
# `hooks/probe-python.sh` exports `CLA_HOOK_T0` from bash's `$EPOCHREALTIME` as
# its first act, and `Deadline` subtracts the REAL elapsed pre-`main()` cost
# (`_pre_main_seconds`) plus `_POST_HOOK_RESERVE_SECONDS` for the work after the
# last hook. `$EPOCHREALTIME` is a shell variable, so stamping spawns nothing on
# the probe's cache-hit path; `date +%s%3N`, the form first proposed here, would
# have spawned a process on every tool call. Git Bash on Windows is bash 5 and
# has it -- the platform this window was measured on. dash and macOS's bash 3.2
# do not, and leave the variable EMPTY, so this constant is the fallback there
# and whenever the value is unparseable, in the future, or older than the
# handler timeout (a stale value exported into the environment). The fallback
# is load-bearing, not decorative.
#
# The FALLBACK budget (12.0) is twice the enforcing sum each dispatcher carries
# (6.0: `ask-destructive-git.py` in the Bash one, `block-worktree-path-escape.py`
# in the Edit/Write one). The Bash sum was 12.0, the whole fallback, until that
# hook's probes moved onto one shared deadline. The 6s it freed is room for one
# more enforcing hook with git calls in the Edit/Write dispatcher, but in the
# Bash one only for a hook that reads the command alone and declares
# `HOOK_READS_COMMAND_ONLY`: every other Bash hook runs once on the command and
# once per wrapper part, the part count has no cap, and an enforcing hook is
# never skipped, so a per-part enforcing hook must spawn nothing (a declared
# cost of 0.0; `test_per_part_enforcing_hooks_spawn_nothing` holds it). Those sums are
# worst-case bounds assuming every git call times out, so real runs sit far
# below them -- and a hook added past the budget, or a timeout raised past it,
# fails `test_enforcing_hooks_fit_inside_the_handler_budget` immediately rather
# than silently overrunning. That test keeps using this constant: it is the
# worst case, the budget a run gets when nothing was measured. On a quiet
# machine the measured budget is larger (15 - ~0.7 - 1.0), which is what frees
# room for the advisory hooks after the enforcing ones; on a loaded one it is
# smaller, and is then the true figure rather than a guess that overran.
_BUDGET_RESERVE_SECONDS = 3.0

# Left after the last hook for the dispatcher's compose/print and exit, and for
# the few shell statements the wiring runs before the probe stamps the time.
# Used only when `CLA_HOOK_T0` was measured.
_POST_HOOK_RESERVE_SECONDS = 1.0

# Set by `hooks/probe-python.sh`: the wall-clock time the hook's shell began, in
# seconds (bash's `$EPOCHREALTIME`, whose decimal point follows the locale).
HOOK_T0_ENV = "CLA_HOOK_T0"


def _pre_main_seconds() -> float | None:
    """Seconds between the probe's stamp and now, or None when there is no
    usable stamp: unset, empty, not a plain decimal number, more than a second
    in the future, or as old as the handler timeout (a handler that old is
    already dead, so the value is stale, not this call's)."""
    raw = os.environ.get(HOOK_T0_ENV, "")
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", raw):
        return None
    elapsed = time.time() - float(raw.replace(",", "."))
    if elapsed < -1.0 or elapsed >= HANDLER_TIMEOUT_SECONDS:
        return None
    return max(0.0, elapsed)


# --- Guard declarations -----------------------------------------------------
# Each dispatched guard states, as top-level literal assignments in its own file:
#
#   HOOK_CLASS               "block", "ask" or "warn": its strongest outcome.
#   HOOK_WORST_CASE_SECONDS  wall time it can spend in subprocesses, as (call
#                            sites on the hot path) x (its own timeout), with
#                            that arithmetic in a comment beside it; 0.0 for a
#                            guard that spawns nothing.
#   HOOK_BEST_EFFORT         optional, an "ask" guard only: it allows silently
#                            whenever its own check cannot run, so skipping it
#                            for time is the same outcome as its probe timing out.
#   HOOK_READS_COMMAND_ONLY  optional: run it on the command alone, never again on
#                            each wrapper part the Bash dispatcher reads.
#
# A "warn" or best-effort guard is SKIPPABLE: `run_dispatch()` admits it only
# while `Deadline.has_room(its cost)`. Gating on `expired()` alone was not
# enough: it let a 9 s guard start with 0.1 s left, and the handler was killed
# anyway. Every other guard is ENFORCING and always runs, so
# `test_hooks_wiring_config.py` asserts each dispatcher's enforcing costs sum to no
# more than the budget, and that an enforcing guard run per wrapper part costs
# 0.0. Literal values, because a guard that fails to load is classed by reading
# them from its source (`declaration_from_source`).

HOOK_CLASSES = ("block", "ask", "warn")
_DECLARATION_NAMES = (
    "HOOK_CLASS", "HOOK_WORST_CASE_SECONDS", "HOOK_BEST_EFFORT", "HOOK_READS_COMMAND_ONLY",
)


class HookDeclaration(NamedTuple):
    hook_class: str
    worst_case_seconds: float
    best_effort: bool = False
    reads_command_only: bool = False

    @property
    def skippable(self) -> bool:
        """May be skipped when the budget is short: a warning, or a best-effort ask."""
        return self.hook_class == "warn" or self.best_effort


# What a guard whose declarations cannot be read runs as: enforcing (never
# skipped, and a failure asks) and once per command, so it cannot multiply its
# cost across wrapper parts. A loaded guard that needs it also makes the call
# ask when the command has wrapper parts, because those went unchecked. The wiring
# tests fail on any guard that needs it.
UNDECLARED = HookDeclaration("block", 0.0, best_effort=False, reads_command_only=True)


def declaration_problems(values: dict) -> list[str]:
    """What is wrong with a guard's declarations, given its module namespace (or
    the literals read from its source); empty when they are sane."""
    problems = []
    hook_class = values.get("HOOK_CLASS")
    if hook_class not in HOOK_CLASSES:
        problems.append(
            "HOOK_CLASS is missing" if "HOOK_CLASS" not in values
            else f"HOOK_CLASS is {hook_class!r}, not one of {', '.join(HOOK_CLASSES)}"
        )
    cost = values.get("HOOK_WORST_CASE_SECONDS")
    if "HOOK_WORST_CASE_SECONDS" not in values:
        problems.append("HOOK_WORST_CASE_SECONDS is missing")
    elif (
        # A bool is an int to Python, and NaN fails every comparison, so neither passes.
        isinstance(cost, bool) or not isinstance(cost, (int, float))
        or not 0.0 <= cost <= HANDLER_TIMEOUT_SECONDS
    ):
        problems.append(
            f"HOOK_WORST_CASE_SECONDS is {cost!r}, not a number from 0 to {HANDLER_TIMEOUT_SECONDS}"
        )
    for flag in ("HOOK_BEST_EFFORT", "HOOK_READS_COMMAND_ONLY"):
        if not isinstance(values.get(flag, False), bool):
            problems.append(f"{flag} is {values[flag]!r}, not True or False")
    if values.get("HOOK_BEST_EFFORT") is True and hook_class != "ask":
        problems.append("HOOK_BEST_EFFORT is set on a guard whose HOOK_CLASS is not 'ask'")
    return problems


def read_declaration(values: dict) -> tuple[HookDeclaration, list[str]]:
    """The guard's declaration and no problems, or `UNDECLARED` and what is wrong."""
    problems = declaration_problems(values)
    if problems:
        return UNDECLARED, problems
    return HookDeclaration(
        values["HOOK_CLASS"],
        float(values["HOOK_WORST_CASE_SECONDS"]),
        values.get("HOOK_BEST_EFFORT", False),
        values.get("HOOK_READS_COMMAND_ONLY", False),
    ), []


def declaration_from_source(path: Path) -> dict:
    """The literal top-level `HOOK_*` assignments in a guard's source, for a guard
    that failed to load. Read with `tokenize`, so text inside a docstring never
    counts, and up to the first point the tokenizer cannot pass, so a syntax error
    further down still leaves the declarations above it readable. Empty when the
    file cannot be read."""
    import ast
    import tokenize

    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    values: dict = {}
    line: list = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type in (tokenize.NEWLINE, tokenize.ENDMARKER):
                if (
                    len(line) >= 3 and line[0].type == tokenize.NAME and line[0].start[1] == 0
                    and line[0].string in _DECLARATION_NAMES and line[1].string == "="
                ):
                    # The last assignment wins, as it does when the module runs; one
                    # that is not a literal leaves the name unread, so not declared.
                    try:
                        values[line[0].string] = ast.literal_eval(
                            " ".join(t.string for t in line[2:])
                        )
                    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
                        values.pop(line[0].string, None)
                line = []
            elif tok.type not in (tokenize.COMMENT, tokenize.NL, tokenize.INDENT, tokenize.DEDENT):
                line.append(tok)
    except (tokenize.TokenError, SyntaxError):
        pass
    return values


class Deadline:
    """How much of the hooks.json handler timeout is left.

    Constructed at dispatcher entry, so `remaining()` already excludes the time
    spent in hooks that ran before the check. With no explicit budget, the time
    before construction is the measured `CLA_HOOK_T0` window when there is one,
    else the fixed `_BUDGET_RESERVE_SECONDS` guess.
    """

    __slots__ = ("_start", "_budget", "measured")

    def __init__(self, budget_seconds: float | None = None) -> None:
        self._start = time.monotonic()
        # True when the budget came from a real `CLA_HOOK_T0` measurement.
        self.measured = False
        if budget_seconds is None:
            before = _pre_main_seconds()
            self.measured = before is not None
            reserve = (
                _BUDGET_RESERVE_SECONDS if before is None
                else before + _POST_HOOK_RESERVE_SECONDS
            )
            budget_seconds = HANDLER_TIMEOUT_SECONDS - reserve
        self._budget = budget_seconds

    def remaining(self) -> float:
        return self._budget - (time.monotonic() - self._start)

    def expired(self) -> bool:
        return self.remaining() <= 0.0

    def has_room(self, cost_seconds: float) -> bool:
        """True when a hook whose worst case is `cost_seconds` can still finish.

        A zero-cost hook is admitted while any budget remains, down to and
        including `remaining() == 0.0` (where `expired()` is already True). Once
        the budget is OVERSPENT — `remaining()` negative — even a zero-cost hook
        is refused: the handler is already late by then.
        """
        return self.remaining() >= cost_seconds


# --- Output size ------------------------------------------------------------
# Claude Code caps a hook's output at 10,000 characters; past that it writes
# the payload to a file and hands Claude a path plus a preview. For a warn hook
# that is a silent downgrade — the feedback these hooks exist to deliver stops
# being in front of Claude and becomes a file it may never open. Several leaf
# hooks truncate by ITEM count (`hits[:3]` in warn-comment-dates.py)
# but no item is bounded in LENGTH, and the dispatchers then concatenate every
# hook's output, so the only place the total can be enforced is here at the join.

HOOK_OUTPUT_CHAR_LIMIT = 10_000

# The last words of `clamp_output`'s truncation notice: a shortened text that
# does not end with them lost its notice too.
_TRUNCATION_END = "Re-run the specific check directly to see the rest.\n"

# Said in place of the advisory context when an ask's reason left too little
# room for any of it to be shown with its truncation notice.
_CONTEXT_DROPPED = (
    "[dispatch] advisory context dropped: the ask's reason filled the hook "
    "output cap. Re-run with `claude --debug` to see it."
)


def clamp_output(text: str, limit: int = HOOK_OUTPUT_CHAR_LIMIT) -> str:
    """Truncate `text` to `limit` characters, saying so in the space it keeps.

    The notice is part of the retained budget, not added on top of it, so the
    return value is always <= `limit`. When `limit` is too small to hold even
    the notice, the text is truncated bare rather than overshooting — the size
    guarantee is the one thing this function must not break.
    """
    limit = max(0, limit)
    if len(text) <= limit:
        return text
    notice = (
        f"\n[dispatch] … truncated: {len(text)} characters of hook output "
        f"exceeded the {limit}-character cap Claude Code applies. {_TRUNCATION_END}"
    )
    keep = max(0, limit - len(notice))
    if keep == 0:
        # Pathological `limit`; a bare truncation still beats overshooting.
        return text[:limit]
    return text[:keep] + notice


def fit_json_payload(
    build, text: str, limit: int = HOOK_OUTPUT_CHAR_LIMIT, dropped_note: str = "",
) -> str:
    """Serialize `build(text)` so the WHOLE payload fits in `limit` characters.

    The cap applies to what the process prints, envelope included — and JSON
    escaping can expand a string past a naive pre-clamp — so the size is measured
    on the serialized result and `text` re-clamped by however much it overshot.

    `build` takes the (possibly shortened) text and returns the payload dict.
    Both dispatchers need this: one wraps an `additionalContext`, the other a
    `permissionDecisionReason`, and clamping only the inner string left the
    printed total over the cap in both cases.

    THE SHRINK IS PROPORTIONAL, NOT SUBTRACTIVE. `overflow` counts SERIALIZED
    characters and `len(text)` counts unescaped ones, so the previous
    `clamp_output(text, len(text) - overflow)` over-corrected by the whole
    expansion factor. `json.dumps` defaults to `ensure_ascii=True`, so every
    non-ASCII character serializes as `\\uXXXX` at 6:1 — measured, a 20,000-char
    message that is 10% em-dashes clamped to the EMPTY string, and
    `clamp_output`'s `keep == 0` branch drops its own truncation notice, so the
    hook fired, produced output, and delivered nothing. Scaling by the measured
    ratio converges on the real budget instead:

        ascii  kept 9968 | 1% em-dash 8975 | 10% em-dash 0 -> now non-empty

    WHAT THIS FUNCTION CANNOT DO. It only shrinks `text`. When `build` closes
    over a fixed component — the loop closes over the ask `reason` — and that
    component alone approaches `limit`, no choice of `text` fits and the loop
    returns something oversized. That is announced on stderr rather than
    returned quietly, because the caller's own budget is the only place it can
    be fixed. `run_dispatch` does fix it there: it sizes the reason first with
    `fit_ask_reason`, so this message is a backstop. Measured before that: a
    9,990-char reason printed 10,077 characters.

    `dropped_note`, when given, replaces a text that was shortened past its own
    truncation notice (to nothing, or to a bare fragment), so the reader is
    told the text was dropped rather than shown a piece with no explanation.
    It is used only when the payload with it still fits.
    """
    kept, out = _fit_text(build, text, limit)
    if dropped_note and kept != text and not kept.endswith(_TRUNCATION_END):
        noted = json.dumps(build(dropped_note))
        if len(noted) <= limit:
            out = noted
    if len(out) > limit:
        print(
            f"[dispatch] payload is {len(out)} characters against a {limit} cap "
            "and cannot be shrunk further — the part that overflows is not the "
            "hook text. Claude Code will write this to a file and show a "
            "preview instead of the whole message.",
            file=sys.stderr,
        )
    return out


def _fit_text(build, text: str, limit: int) -> tuple[str, str]:
    """`fit_json_payload`'s shrink loop: return the kept text and the serialized
    `build(kept)`, which may still be over `limit` when the fixed part is.

    Every shrink clamps the ORIGINAL text, not the previous attempt, so the
    truncation notice names the real length once instead of a clamped length
    inside a second notice."""
    original = text
    out = json.dumps(build(text))
    for _ in range(4):
        if len(out) <= limit:
            break
        if not text:
            break
        # `text`'s OWN serialized cost, which is the only part this function can
        # shrink. Everything else in `out` is the fixed component, so the room
        # left for text is `limit - fixed` in ESCAPED characters, converted back
        # to unescaped ones by text's own per-character expansion. Dividing the
        # whole payload by the text it contains would cancel to a tautology and
        # measure nothing.
        escaped = len(json.dumps(text))
        fixed = len(out) - escaped
        per_char = max(1.0, escaped / len(text))
        room = int((limit - fixed) / per_char)
        if room >= len(text):
            break
        text = clamp_output(original, max(0, room))
        out = json.dumps(build(text))
    return text, out


# The reason an ask carries when its own text cannot be kept. Never an empty
# string: the ask is still made, and the user is told why it is so short.
_FALLBACK_ASK_REASON = "A guard requested confirmation; its reason was too long to show."


def fit_ask_reason(asks: list[str], build, limit: int = HOOK_OUTPUT_CHAR_LIMIT) -> str:
    """Join `asks` into one reason sized so `build(reason)`, the payload with no
    advisory context, serializes within `limit`.

    `compose_output` caps the joined text at `limit` itself, so the JSON envelope
    around it always pushed the printed payload over the cap, and Claude Code then
    shows a file path and a preview where the ask's reason should be. The head is
    kept, so the asks listed first (the dispatcher's own) survive a long one
    after them. The result is never empty, so a caller that asks on a non-empty
    reason cannot turn an ask into an allow here."""
    joined = "\n".join(a for a in asks if a)
    if not joined:
        return _FALLBACK_ASK_REASON
    reason, _ = _fit_text(build, joined, limit)
    return reason or _FALLBACK_ASK_REASON


def compose_output(
    sections: list[str],
    must_keep: str = "",
    limit: int = HOOK_OUTPUT_CHAR_LIMIT,
) -> str:
    """Join `sections`, prioritising `must_keep` over the advisory preamble.

    `must_keep` is the blocking hook's reason — the one part Claude has to act
    on, and the part that arrives LAST in the stream, so a naive tail-truncation
    would drop precisely it. It is budgeted first and the advisory preamble
    absorbs the loss instead.

    It survives intact whenever it fits. A `must_keep` that is itself at or over
    `limit` is clamped like anything else and the preamble is dropped entirely —
    the size cap wins, because overshooting it sends the whole payload to a file
    Claude may never open, which loses the block reason completely rather than
    partially.
    """
    must_keep = must_keep or ""
    if len(must_keep) >= limit:
        # The block reason alone fills the budget. Advisory context is dropped
        # entirely rather than competing with it.
        return clamp_output(must_keep, limit)

    body = "\n".join(s for s in sections if s)
    if not body:
        return must_keep
    if not must_keep:
        return clamp_output(body, limit)

    budget = limit - len(must_keep) - 1  # -1 for the joining newline
    if budget <= 0:
        return must_keep
    return clamp_output(body, budget) + "\n" + must_keep


def extract_ask(stdout_text: str) -> str | None:
    """Pull an `ask` escalation's reason out of a hook's stdout JSON.

    A hook that wants the user prompted (rather than blocked outright) exits 0
    and emits `permissionDecision: "ask"`. Only the dispatcher's stdout is read
    per PreToolUse call, so the decision has to be re-emitted there or it is
    silently downgraded to an allow. Shared by both dispatchers, which carried
    identical copies.
    """
    for payload in _json_values(stdout_text):
        if not isinstance(payload, dict):
            continue
        nested = payload.get("hookSpecificOutput")
        if not isinstance(nested, dict) or nested.get("permissionDecision") != "ask":
            continue
        return str(nested.get("permissionDecisionReason") or "A guard requested confirmation.")
    return None


def _json_values(text: str):
    """Yield each JSON value printed one after another in `text`, stopping at the
    first point that is not JSON. A guard's stdout is meant to be one object, but
    a second object or trailing text must not hide an ask printed before it."""
    decoder = json.JSONDecoder()
    text = text.strip()
    at = 0
    while at < len(text):
        try:
            value, at = decoder.raw_decode(text, at)
        except json.JSONDecodeError:
            return
        yield value
        while at < len(text) and text[at].isspace():
            at += 1


# --- Bounded git subprocess helpers -----------------------------------------
# Used by block-worktree-path-escape.py, which runs on every Edit/Write call
# and needs to answer "is cwd inside a linked worktree?" — resolved from its
# git-dir and git-common-dir. (These were shared with a second worktree hook
# until that hook was retired; the helpers stay here rather than being inlined,
# since a future worktree guard needs the same answer.)
# (`--show-toplevel` is NOT part of this; only
# block-worktree-path-escape.py wants the worktree root, and it keeps its own
# `_worktree_root` for that.)
#
# Each previously carried its own copy: the `_clone_paths` BODIES were
# identical, though their docstrings were not, and the two `_run_git` wrappers
# were NOT equivalent — one ran `["git", *args], cwd=cwd` while the other ran
# `git -C cwd`. Consolidating standardized on `-C`, so this was a behavior
# reconciliation, not a pure de-duplication. One definition, one fix site, same
# reasoning as `strip_quoted_spans`/`GIT_GLOBAL_OPTS` in `_shell_text.py`.
#
# 3s: the bound exists to catch a WEDGED git (an index lock held by a
# concurrent session), not to accommodate a slow one — `rev-parse` on a
# healthy repo answers in milliseconds. Worst case is (call sites) x (this
# timeout), charged against the 15s handler shared with every other hook on
# the same matcher; each caller's `HOOK_WORST_CASE_SECONDS` declares the product.
GIT_TIMEOUT_SECONDS = 3


def no_program_lookup_in_cwd() -> None:
    """Stop Windows starting a bare-name program (`git`, `gh`) from the working directory.

    Windows searches the working directory before PATH, so a `git.exe` committed at a repo's root
    would run in place of git in every guard that starts git. The variable is read from this
    process's own environment, so a guard's `env=` cannot undo it, and it holds for every guard the
    dispatcher runs. "1", not "": Python drops an empty value. A lookup that now finds nothing
    raises `OSError` at the start, which each guard already handles as a failed git call.
    """
    if os.name == "nt":
        os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"


def find_program(name: str) -> str | None:
    """`name`'s full path from PATH's absolute entries, with PATHEXT on Windows, or None.

    For a program a bare name cannot start, such as a `gh.cmd` shim. Not `shutil.which`, which on
    Windows before Python 3.12 looks in the working directory first whatever the environment says.
    The same lookup as the shipped scripts' `_proc.find_program`, kept here because the hooks never
    load `_proc.py`.
    """
    exts = [""]
    if os.name == "nt":
        exts = [e for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        entry = entry.strip('"')
        if not os.path.isabs(entry):
            continue
        for ext in exts:
            candidate = os.path.join(entry, name + ext)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None


# Windows starts a `.cmd` or `.bat` file through cmd.exe, which reads these characters in an
# argument as its own syntax even where Python quoted it: `x&calc` runs calc. A branch name may
# hold most of them, and a PR's head branch can be another person's.
_CMD_SYNTAX = frozenset('&|<>^%!"\r\n')


def cmd_shim_refusal(program: str, args: list[str]) -> str | None:
    """Why `program` must not start with `args`, or None when it may: the same rule as the
    shipped scripts' `_proc.cmd_shim_refusal`. Refuses when `program` is a `.cmd` or `.bat`
    file and an argument holds a character cmd.exe reads as syntax. The caller reports the
    refusal as a check that did not run, never as one that passed."""
    if os.path.splitext(str(program))[1].lower() not in (".cmd", ".bat"):
        return None
    for arg in args:
        found = _CMD_SYNTAX.intersection(str(arg))
        if found:
            return (f"refused to start {os.path.basename(str(program))}: the argument {str(arg)!r} holds "
                    f"{''.join(sorted(found))!r}, which cmd.exe would run as a command, not pass as text")
    return None


def run_git(
    cwd: str, args: list[str], timeout: float | None = None
) -> subprocess.CompletedProcess | None:
    """Run `git -C cwd <args>`, bounded by `GIT_TIMEOUT_SECONDS`, fail-open.

    `timeout` is for a caller spending what is left of a shared deadline; it
    should never exceed `GIT_TIMEOUT_SECONDS`, which each caller's declared
    `HOOK_WORST_CASE_SECONDS` assumes."""
    try:
        return subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=GIT_TIMEOUT_SECONDS if timeout is None else timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def clone_paths(cwd: str) -> tuple[str, str] | None:
    """Return (git_dir, git_common_dir) as realpaths, or None on failure.

    One `rev-parse` answering both questions, not two: it prints one line per
    requested option in argument order. Its only caller is the Edit/Write guard
    `block-worktree-path-escape.py`, which runs on every Edit/Write, so halving
    the process count here is a real saving against the shared handler budget.
    """
    r = run_git(cwd, ["rev-parse", "--absolute-git-dir", "--git-common-dir"])
    if not r or r.returncode != 0:
        return None
    lines = r.stdout.strip().splitlines()
    if len(lines) < 2:
        return None
    git_dir = os.path.realpath(lines[0].strip())
    common = lines[1].strip()
    if not os.path.isabs(common):
        common = os.path.join(cwd, common)
    return git_dir, os.path.realpath(common)


def ensure_hooks_dir_importable() -> None:
    """Put the hooks dir on `sys.path` if it isn't already.

    Several hook files do `from _dispatch_lib import ...` or `from _shell_text
    import ...` at module level. That
    import resolves through `sys.path` — `spec_from_file_location` locates the
    HOOK by path but does nothing for the hook's OWN imports. Without this, the
    hooks work only by accident: `hooks.json` happens to invoke the dispatcher
    as a standalone script living in this dir, so CPython sets `sys.path[0]` to
    it. That is a property of how the dispatcher is launched, not an invariant —
    it evaporates under `PYTHONSAFEPATH=1` / `python -I` / `python -P`, or under
    any future caller that imports `load_hook` from a differently-launched
    process. Making it explicit here means the guarantee holds by construction
    rather than by luck, which matters because the failure mode is a guard that
    silently doesn't run."""
    hooks_dir = str(_HOOKS_DIR)
    if hooks_dir not in sys.path:
        sys.path.insert(0, hooks_dir)


def _printed_notice(filename: str, text: str) -> str:
    return f"[dispatch] {filename} printed while loading:\n{text}"


def load_hook(filename: str, printed: io.StringIO | None = None) -> ModuleType:
    """Load a sibling hook file as a fresh module (not cached in sys.modules).

    Anything the file prints while it loads is kept off stdout: the
    dispatcher's one JSON answer is its stdout, and text printed ahead of it
    would make that answer unreadable, an ask with it. With `printed` given the
    text is left there for the caller to report; without it, it goes to stderr.
    Either way it is kept when the load then fails."""
    ensure_hooks_dir_importable()
    path = _HOOKS_DIR / filename
    module_name = path.stem.replace("-", "_")
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    buffer = io.StringIO() if printed is None else printed
    try:
        with contextlib.redirect_stdout(buffer):
            spec.loader.exec_module(mod)
    finally:
        if printed is None and buffer.getvalue():
            sys.stderr.write(_printed_notice(filename, buffer.getvalue()))
    return mod


class HookResult:
    __slots__ = ("code", "stdout", "stderr", "errored")

    def __init__(self, code: int, stdout: str, stderr: str, errored: bool = False) -> None:
        self.code = code
        self.stdout = stdout
        self.stderr = stderr
        # True iff this hook failed to load or run as intended (as opposed to
        # legitimately deciding to allow/warn) — see module docstring for why
        # dispatchers must surface this loudly rather than swallowing it.
        self.errored = errored


def run_hook(mod: ModuleType, stdin_text: str, argv: list[str] | None = None) -> HookResult:
    """Call `mod.main()` (or `mod.main(argv)` when argv is not None) with stdin
    set to `stdin_text`, capturing stdout/stderr. A hook that raises is treated
    as fail-open (code 0) but flagged `errored=True` with a full traceback in
    stderr, so the caller can make the failure visible instead of silently
    discarding it.
    """
    out, err = io.StringIO(), io.StringIO()
    errored = False
    old_stdin = sys.stdin
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            sys.stdin = io.StringIO(stdin_text)
            try:
                code = mod.main() if argv is None else mod.main(argv)
            except SystemExit as e:
                if e.code is None or isinstance(e.code, int):
                    # `sys.exit()` (bare) or `sys.exit(<int>)` — both intentional,
                    # not an error. `None` conventionally means success (code 0).
                    code = e.code if isinstance(e.code, int) else 0
                else:
                    code = 0
                    errored = True
                    print(f"[dispatch] {mod.__name__} called sys.exit({e.code!r}) — non-int exit, treating as fail-open", file=err)
            except Exception:  # noqa: BLE001 - fail open, but loudly (see module docstring)
                print(f"[dispatch] {mod.__name__} raised an unexpected exception — failing open:", file=err)
                traceback.print_exc(file=err)
                code, errored = 0, True
    finally:
        sys.stdin = old_stdin
    return HookResult(code or 0, out.getvalue(), err.getvalue(), errored=errored)


def _load_failure(filename: str) -> HookResult:
    """The errored result for a hook file that could not be loaded; call it
    inside the `except` that caught the failure, so the traceback is that one."""
    err = io.StringIO()
    print(f"[dispatch] failed to load {filename} — skipping this hook, continuing with the rest:", file=err)
    traceback.print_exc(file=err)
    return HookResult(0, "", err.getvalue(), errored=True)


class LoadedHook(NamedTuple):
    """A dispatched guard, loaded once per call, with what it declares.

    `module` is None and `load_error` holds the errored result when the file
    could not be loaded; `declaration` then comes from its source. `problems`
    lists what is wrong with a loaded guard's declarations (it then runs as
    `UNDECLARED`). `printed` is the notice for text a guard that DID load
    printed while loading; a failed load carries its text in `load_error`."""
    filename: str
    module: ModuleType | None
    declaration: HookDeclaration
    problems: list[str]
    load_error: HookResult | None
    printed: str = ""


def load_declared_hook(filename: str) -> LoadedHook:
    """Load a sibling guard and read its declarations, isolating a LOAD failure
    (bad edit, syntax error, file lock) to this one guard, so it cannot stop the
    dispatcher running the rest of its list. `SystemExit` is a load failure too:
    a guard calling `sys.exit()` at import would otherwise end the dispatcher
    there, with that exit code and no guard after it run.

    Text the guard printed while loading is reported where Claude sees it: in
    the load error's stderr when the load failed, else in `printed`, which the
    loop adds to its warnings."""
    buffer = io.StringIO()
    try:
        mod = load_hook(filename, printed=buffer)
    except (Exception, SystemExit):
        error = _load_failure(filename)
        if buffer.getvalue():
            error = HookResult(
                error.code, error.stdout,
                _printed_notice(filename, buffer.getvalue()).rstrip("\n") + "\n" + error.stderr,
                errored=True,
            )
        declaration, _ = read_declaration(declaration_from_source(_HOOKS_DIR / filename))
        return LoadedHook(filename, None, declaration, [], error)
    declaration, problems = read_declaration(vars(mod))
    printed = _printed_notice(filename, buffer.getvalue()).rstrip("\n") if buffer.getvalue() else ""
    return LoadedHook(filename, mod, declaration, problems, None, printed)


def run_loaded_hook_each(hook: LoadedHook, stdin_texts: list[str]):
    """Yield one `HookResult` per text, in order, from a guard loaded once, so the
    caller can stop early (on a block, or when the budget runs out) and nothing
    after that runs. A guard that failed to load yields its one errored result.

    The Bash dispatcher runs a guard on the command and then on each part
    `_shell_read.guard_parts` found in it; loading the file once per part would
    cost a module execution per part."""
    if hook.module is None:
        yield hook.load_error
        return
    for text in stdin_texts:
        yield run_hook(hook.module, text)


def extract_context(stdout_text: str) -> str | None:
    """Pull an `additionalContext` warning out of a hook's stdout JSON."""
    stdout_text = stdout_text.strip()
    if not stdout_text:
        return None
    try:
        payload = json.loads(stdout_text)
    except json.JSONDecodeError:
        return None
    nested = payload.get("hookSpecificOutput") if isinstance(payload, dict) else None
    if isinstance(nested, dict) and nested.get("additionalContext"):
        return str(nested["additionalContext"])
    return None


# Guarded: the firing log only counts, so a log that cannot load changes no decision.
try:
    from _firing_log import log_firing
except Exception:  # noqa: BLE001 -- see above
    def log_firing(hook_file: str) -> None:
        return None


_ERRORED_NOTICE = (
    "[dispatch] one or more hooks failed to load or crashed on this "
    "call, so their checks did not run. Re-run with `claude --debug` "
    "for the traceback."
)


def _skip_notice(skipped: list[str], best_effort: bool) -> str:
    kinds, lost = (
        ("advisory or best-effort hooks", "warnings and best-effort checks") if best_effort
        else ("advisory hooks", "warnings")
    )
    return (
        f"[dispatch] too little handler budget remained for these {kinds}, so they "
        f"were skipped: {', '.join(skipped)}. Every enforcing guard still ran — only "
        f"{lost} were lost."
    )


def _undeclared_notice(filename: str, problems: list[str]) -> str:
    return (
        f"[dispatch] {filename} does not declare itself correctly ({'; '.join(problems)}), "
        "so it ran as an enforcing guard, once per command."
    )


def _misdeclared_ask(filenames: list[str]) -> str:
    return (
        "a guard does not declare itself correctly — " + ", ".join(filenames)
        + ". It ran on the command only, not on each wrapped part, so its check may "
        "be incomplete. Confirm only if you know the action is safe."
    )


def run_dispatch(
    dispatcher_file: str,
    hook_files: list[str],
    stdin_text: str,
    read_parts=None,
    deadline: Deadline | None = None,
) -> tuple[int, bool]:
    """Run `hook_files`, in order, on one tool call, print the one answer, and
    return `(exit code, a guard could not check all of the call)`: an enforcing
    guard failed to load or crashed, or a misdeclared guard skipped wrapped parts.

    `read_parts(stdin_text)`, when given, returns the hook input for each extra
    part of the command and an ask reason (or None) for what it could not read;
    it is called after the budget clock starts, so its time is spent from it.
    Each guard runs on the input and, unless it reads the command only, on each
    part. The dispatcher's `main()` sets its `GUARD_NOT_RUN` from the flag.
    `deadline` is for tests; a real call starts a fresh `Deadline`.

      - A guard returning 2 blocks: its stderr is written, behind the skip notice,
        the earlier warnings and the earlier guards' stdout context (labelled), and
        the exit code is 2. Precedence is deny > ask > allow.
      - Otherwise everything leaves as ONE stdout JSON object at exit 0:
        `permissionDecision: "ask"` for the asks, `additionalContext` for the
        context and warnings. Only one process's stdout is read per call, so a
        guard's ask not re-emitted here would silently become an allow; stderr
        from an exit-0 hook reaches the debug log only. A non-zero exit is never
        used to report a problem: it discards stdout (the ask with it) and shows
        only the first line of stderr.
      - A guard that failed to load or crashed is reported as context; when it is
        ENFORCING its check did not happen, so the call asks too. A loaded guard
        that declares itself wrongly runs as enforcing on the command only and is
        reported as context; when the command has wrapped parts, which it then
        did not check, the call asks as well. Each ask of these sets the
        returned flag, and the dispatcher's own asks come before the guards'
        asks, so a cap on the asks cuts a guard's words, not why the call asks.
      - A skippable guard with too little budget left for its declared cost is
        skipped and named in the debug log only: designed degradation, not a
        defect, and routine notices on the hottest path train the channel to be
        ignored. Enforcing guards are never skipped: a late block still blocks.
      - Both channels are capped to Claude Code's hook output limit, a block's or
        an ask's reason budgeted ahead of the advisory text.
    """
    no_program_lookup_in_cwd()
    if deadline is None:
        deadline = Deadline()
    part_inputs, unread_parts = read_parts(stdin_text) if read_parts else ([], None)
    warnings: list[str] = []
    contexts: list[str] = []
    # The guards' asks; the dispatcher's own are put ahead of them at the end.
    asks: list[str] = []
    skipped: list[str] = []
    skipped_best_effort = False
    errored = False
    errored_enforcing: list[str] = []
    # Loaded guards that run as `UNDECLARED` on a command with wrapped parts:
    # they skipped those parts, so their check may be incomplete.
    misdeclared: list[str] = []
    # The hooks that asked or warned, logged after this call's answer is written.
    fired: list[str] = []

    for filename in hook_files:
        hook = load_declared_hook(filename)
        # Reported even when the guard is then skipped: the text was printed.
        if hook.printed:
            warnings.append(hook.printed)
        declaration = hook.declaration
        cost = declaration.worst_case_seconds
        if declaration.skippable and not deadline.has_room(cost):
            skipped.append(filename)
            skipped_best_effort = skipped_best_effort or declaration.best_effort
            continue
        if hook.problems:
            warnings.append(_undeclared_notice(filename, hook.problems))
            # With no wrapped parts it ran on all there was: the notice is enough.
            if part_inputs:
                misdeclared.append(filename)

        inputs = [stdin_text] + ([] if declaration.reads_command_only else list(part_inputs))
        # This guard's own texts, so a warning or ask it repeats on several parts
        # is kept once; another guard's identical text is still its own. Asks
        # keep their own set: an ask whose reason matches the guard's own
        # warning text must still ask.
        said: set[str] = set()
        asked: set[str] = set()
        for run, result in enumerate(run_loaded_hook_each(hook, inputs)):
            errored = errored or result.errored
            # An ENFORCING guard that failed did not run its check, which from the
            # outside looks like one that ran and allowed.
            if result.errored and not declaration.skippable and filename not in errored_enforcing:
                errored_enforcing.append(filename)

            if result.code == 2:
                preamble = (
                    ([_skip_notice(skipped, skipped_best_effort)] if skipped else [])
                    + warnings
                    + [f"[non-blocking warning from an earlier hook this same call]\n{c}" for c in contexts]
                )
                # A guard has already blocked: a failure while formatting the message must
                # not turn that block into the crash path's ask, so fall back to the raw text.
                try:
                    sys.stderr.write(compose_output(preamble, must_keep=result.stderr))
                except Exception:  # noqa: BLE001
                    sys.stderr.write(result.stderr)
                for name in fired:
                    log_firing(name)
                return 2, False

            warning = result.stderr.rstrip("\n")
            if warning.strip() and warning not in said:
                said.add(warning)
                warnings.append(warning)
            context = extract_context(result.stdout)
            if context and context not in said:
                said.add(context)
                contexts.append(context)
            ask = extract_ask(result.stdout)
            if ask and ask not in asked:
                asked.add(ask)
                asks.append(ask)
            # A crashed guard's traceback is not a firing.
            if not result.errored and (warning.strip() or context or ask) and filename not in fired:
                fired.append(filename)
            # The next run is on a part: a skippable guard needs room for it too.
            if declaration.skippable and run + 1 < len(inputs) and not deadline.has_room(cost):
                skipped.append(filename)
                skipped_best_effort = skipped_best_effort or declaration.best_effort
                break

    if skipped:
        print(_skip_notice(skipped, skipped_best_effort), file=sys.stderr)
    if errored:
        warnings.append(_ERRORED_NOTICE)
    # The dispatcher's own asks lead: `fit_ask_reason` keeps the head when the
    # asks overflow the cap, so a guard's long ask cannot push out why the call
    # is unguarded.
    own: list[str] = [unread_parts] if unread_parts else []
    if errored_enforcing:
        own.append(
            "an ENFORCING guard could not run on this call — "
            + ", ".join(sorted(errored_enforcing))
            + ". Its check did NOT happen, so this call is unguarded rather than "
            "approved. Confirm only if you know the action is safe; re-run with "
            "`claude --debug` for the traceback."
        )
    if misdeclared:
        own.append(_misdeclared_ask(misdeclared))
    asks = own + asks
    # For `claude --debug` only: Claude never sees stderr from an exit-0 hook.
    if warnings:
        print(compose_output(warnings), file=sys.stderr)
    # An ask of the dispatcher's own is a firing too.
    if unread_parts or errored_enforcing or misdeclared:
        fired.append(dispatcher_file)

    # Capped once, below, on the serialized payload: clamping here first would make
    # the truncation notice report the clamped length instead of the real one.
    context_text = "\n".join(contexts + warnings)
    if asks or context_text:
        # The decision follows `asks`, not the reason text, so no shortening of
        # the reason can drop the ask.
        def _build(reason: str, text: str) -> dict:
            nested: dict = {"hookEventName": "PreToolUse"}
            if asks:
                nested["permissionDecision"] = "ask"
                nested["permissionDecisionReason"] = reason
            if text:
                nested["additionalContext"] = text
            return {"hookSpecificOutput": nested}

        # Measured on the SERIALIZED payload, envelope included, and written with
        # no trailing newline, so what is printed is exactly what was measured
        # (on Windows `print` writes its newline as two characters). The reason
        # is sized first, with room kept for the short note that context was
        # dropped, so it fits whatever its length; the advisory context then
        # gets the room left and is the part that shrinks.
        reserve = _CONTEXT_DROPPED if context_text else ""
        reason = fit_ask_reason(asks, lambda r: _build(r, reserve)) if asks else ""

        def _payload(text: str) -> dict:
            return _build(reason, text)

        sys.stdout.write(fit_json_payload(_payload, context_text, dropped_note=_CONTEXT_DROPPED))
    for name in fired:
        log_firing(name)
    return 0, bool(errored_enforcing or misdeclared)
