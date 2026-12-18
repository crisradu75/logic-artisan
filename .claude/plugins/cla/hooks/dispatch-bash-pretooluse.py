#!/usr/bin/env python3
"""PreToolUse dispatcher for the Bash and PowerShell matchers.

Both shells are wired to this one dispatcher because every hook below reads
`tool_input.command` and matches on the COMMAND SHAPE, not on shell syntax —
`git push --force origin x` is the same text either way. PowerShell is this
harness's primary shell on Windows, and it previously ran exactly one of these
hooks, so a force-push, a push straight to main, or a wrong-identity commit
issued through it bypassed every git guard in the tree.

Runs the guards in `_HOOK_FILES`, in that order, in ONE Python process through
`_dispatch_lib.run_dispatch`, the loop it shares with the Edit/Write dispatcher:
how a block, an ask, a warning, a failed guard and a spent budget are handled is
written there, and what each guard is (its class, its cost, whether it is
best-effort or reads the command only) is declared in the guard's own file.

Pushes to main/master are NOT guarded here. That check moved to `git/pre-push`,
which git hands the resolved refspec — no command string to parse, so none of
the `git.exe` / `-C` / quoting spellings that defeated the old hook can reach
it differently. See that file's header.

Each sibling hook file is untouched and still independently runnable/importable
exactly as before. Two things are this dispatcher's own:
  - A command longer than `MAX_SCANNED_COMMAND_CHARS` runs NO guard: the dispatcher
    answers with one `ask` naming its size and the cap, before the first hook.
  - WRAPPED FORMS. `_shell_read.guard_parts` reads the command once: each shell
    wrapper's body (`bash -c "..."`, `sh -c`, `eval "..."`, `pwsh -Command`,
    `Invoke-Expression`, `cmd /c`, nested up to three deep) becomes an extra
    PART: the command the wrapper's shell runs, its own option words dropped
    (`bash -c 'cp a ../b'` is `cp a ../b`). Heredoc text is data but for an
    unquoted body's `$(...)` and backticks, and a wrapper behind a remote runner
    (`docker exec`, `ssh <host>`, ...) is not read, since its body does not run
    here; `_shell_read.py` names the rules. Every guard except one that declares
    `HOOK_READS_COMMAND_ONLY` then runs on the command and again on each part, as
    if the part had been typed bare, so `bash -c "echo hi > ../x"` asks and
    `eval 'git commit -m "Measured-by: none"'` blocks like their bare forms. The
    parts are handed on whole, one run each, not joined: a quote left open in one
    part cannot pair with one in the next. When the reading raises, stops at a
    cap, or the command plus its parts would pass `MAX_SCANNED_COMMAND_CHARS`, the
    call asks (`_unread_parts_ask`) on top of what the guards decide, and sets
    `GUARD_NOT_RUN`, since part of what the wrapper runs went unchecked. `ask-destructive-git.py` reads its
    own cached expansion and keeps its own asks for what it could not read.
"""

from __future__ import annotations

import json
import sys

# Guarded, because every guard this dispatcher runs goes through the library: an
# import failure left uncaught exits 1, which Claude Code treats as a non-blocking
# error, so every block and ask would silently become an allow. `_fail_closed`
# below turns that, and a crash in `main()`, into an `ask` instead.
try:
    from _dispatch_lib import log_firing, run_dispatch
except Exception as _exc:  # noqa: BLE001 -- any load failure must fail closed
    _LIB_ERROR: Exception | None = _exc
else:
    _LIB_ERROR = None

# Guarded on its own: when the shell reading cannot load, the guards still run
# on the command alone, and `ask-destructive-git.py`, which imports the same
# module, fails to load and asks as an enforcing hook that could not run.
try:
    from _shell_read import guard_parts as _guard_parts
except Exception:  # noqa: BLE001 -- see above
    _guard_parts = None

# True after `main()` or `_fail_closed` asked because part of this call went
# unchecked (an enforcing hook that failed to load or crashed, the library
# itself, a guard that declares itself wrongly, or wrapper bodies `_part_inputs`
# could not read), as opposed to a guard that ran and asked. Claude Code reads only the
# JSON, where both are the same `ask`; the Copilot adapter loads this module,
# calls `main()` and reads this flag to turn an unchecked call into a deny,
# instead of matching words in the reason. Not in the JSON, because Claude Code
# validates that object and a key it does not know is a risk to the ask itself.
GUARD_NOT_RUN = False

# Longest command, counted in the characters Python decodes from stdin (what the
# guards' regexes scan, so the cost driver), that the guards scan. On Windows piped
# stdin can decode as cp1252 (hooks.json passes no `-X utf8`), so raw UTF-8 non-ASCII
# text can count as more than its own character count; that errs toward asking.
# Claude Code kills a hook at the 15 s `timeout` in hooks.json and a killed
# hook lets the command through. Guard cost grows linearly with size: the slowest
# hostile shape measured (a `;` chain) took 3.85 s at 500,000 characters and about
# 7.5 s at 1,000,000 on Windows/Git Bash, so 500,000 keeps a 3x slower or loaded
# machine under 15 s. The longest real command in 67,231 local transcripts was
# 25,270 characters, 20x below the cap. Over it, the dispatcher asks, unscanned.
MAX_SCANNED_COMMAND_CHARS = 500_000

# Run order. Every guard that can change the outcome comes before every skippable
# one, so budget pressure costs warnings before it can cost enforcement
# (`test_skippable_hooks_run_after_every_enforcing_hook_in_the_bash_dispatcher`).
_HOOK_FILES = [
    "block-cd-in-bash.py",
    "ask-destructive-git.py",
    "block-unsafe-recursive-delete.py",
    "block-dishonest-commit.py",
    "guard-bash-text.py",
    "ask-broad-git-add.py",
    "ask-staged-debug-tag.py",
    "warn-stacked-pr-merge.py",
    "warn-stray-scratch-artifact.py",
    "warn-heredoc-escape-mangling.py",
    "warn-lossy-merge-resolution.py",
]


def _oversize_ask(stdin_text: str) -> str | None:
    """The ask reason when the command is longer than `MAX_SCANNED_COMMAND_CHARS`, else None.

    Reads only `tool_input.command`, the same field every guard reads. Unparseable
    input or a missing command returns None: the guards already handle those.
    """
    try:
        payload = json.loads(stdin_text)
    except (ValueError, RecursionError):  # deeply nested input: leave it to the guards
        return None
    tool_input = payload.get("tool_input") if isinstance(payload, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or len(command) <= MAX_SCANNED_COMMAND_CHARS:
        return None
    return (
        f"this command is {len(command):,} characters, over the {MAX_SCANNED_COMMAND_CHARS:,}-character "
        "limit the cla guards scan, so NO guard checked it (a larger scan could outlast the hook "
        "timeout, and a timed-out hook lets the call through). Confirm only if you know it is "
        "safe, or split it into smaller commands. (hook: dispatch-bash-pretooluse.py)"
    )


def _unread_parts_ask(why: str) -> str:
    """The ask reason when the guards could not read every wrapper body."""
    return (
        "this command hands text to a shell wrapper (`bash -c`, `eval`, `pwsh -Command`, "
        f"...) and {why}, so the cla guards checked the command itself but not all of what "
        "the wrapper runs. Confirm only if you know it is safe, or split it into smaller "
        "commands. (hook: dispatch-bash-pretooluse.py)"
    )


def _part_inputs(stdin_text: str) -> tuple[list[str], str | None]:
    """The hook input for each extra part of the command, in order (the same
    payload with `tool_input.command` replaced by the part), and the reason to
    ask when the guards cannot read all of them, else None.

    No parts and no reason when there is no command or nothing to add. A reason
    when the reading stopped at a cap (the parts it found are still read), when
    the command and its parts together are longer than
    `MAX_SCANNED_COMMAND_CHARS`, the length the guards are timed for (none is
    read), or when the reading raised (none is read). Each of those asks rather
    than allowing what no guard checked."""
    if _guard_parts is None:
        return [], None  # `ask-destructive-git.py` fails to load on the same import and asks
    try:
        payload = json.loads(stdin_text)
        tool_input = payload["tool_input"]
        command = tool_input["command"]
    except (ValueError, RecursionError, TypeError, KeyError):
        return [], None  # no command to read: the guards handle the input as it is
    if not isinstance(command, str) or not command:
        return [], None
    try:
        extra, complete = _guard_parts(command)
    except Exception as exc:  # noqa: BLE001 -- see the docstring
        return [], _unread_parts_ask(f"reading those bodies failed ({type(exc).__name__}: {exc})")
    if len(command) + sum(len(p) for p in extra) > MAX_SCANNED_COMMAND_CHARS:
        return [], _unread_parts_ask(
            f"the command and those bodies together are over the {MAX_SCANNED_COMMAND_CHARS:,}-character "
            "limit the guards scan"
        )
    inputs = [
        json.dumps({**payload, "tool_input": {**tool_input, "command": part}})
        for part in extra
    ]
    return inputs, None if complete else _unread_parts_ask(
        "its bodies are longer than the guards read within their time"
    )


def main() -> int:
    global GUARD_NOT_RUN
    GUARD_NOT_RUN = False
    stdin_text = sys.stdin.read()
    # Before any guard runs, so no guard can be the slow one. An `ask`, never an
    # allow: an unscanned command must reach the user. Same JSON shape as `_fail_closed`.
    oversize = _oversize_ask(stdin_text)
    if oversize:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": oversize,
        }}))
        log_firing(__file__)
        return 0
    code, GUARD_NOT_RUN = run_dispatch(__file__, _HOOK_FILES, stdin_text, read_parts=_part_inputs)
    return code


def _fail_closed(why: str, exc: BaseException) -> int:
    """Ask, at exit 0, when the dispatcher itself cannot run its guards.

    Stdlib only, since it runs when `_dispatch_lib` may be what failed, and kept
    the same code in both dispatchers (`test_hooks_wiring.py` checks). An `ask`
    is the rule a crashed enforcing hook already follows: it reaches the user, and
    a non-zero exit would discard it and let the call through unguarded.
    """
    global GUARD_NOT_RUN
    import traceback

    GUARD_NOT_RUN = True
    trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    print(f"[dispatch] {why}\n{trace}", file=sys.stderr)
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": (
            f"the cla guard dispatcher could not run ({why}), so NO guard checked this "
            "call. Confirm only if you know it is safe; re-run with `claude --debug` "
            "for the traceback. (hook: " + __file__.replace("\\", "/").rsplit("/", 1)[-1] + ")"
        ),
    }}))
    return 0


if __name__ == "__main__":
    if _LIB_ERROR is not None:
        sys.exit(_fail_closed(f"_dispatch_lib failed to load: {type(_LIB_ERROR).__name__}: {_LIB_ERROR}", _LIB_ERROR))
    try:
        _code = main()
    except Exception as _crash:  # noqa: BLE001 -- a crash must fail closed, not exit 1
        _code = _fail_closed(f"the dispatcher crashed: {type(_crash).__name__}: {_crash}", _crash)
    sys.exit(_code)
