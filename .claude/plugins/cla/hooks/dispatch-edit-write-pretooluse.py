#!/usr/bin/env python3
"""PreToolUse dispatcher for the Edit|Write matcher.

Runs the guards in `_HOOK_FILES`, in that order, in ONE Python process through
`_dispatch_lib.run_dispatch`, the loop it shares with the Bash dispatcher
(dispatch-bash-pretooluse.py): how a block, an ask, a warning, a failed guard and
a spent budget are handled is written there, and what each guard is (its class
and its cost) is declared in the guard's own file.

Here the blocking guard, `block-worktree-path-escape.py`, runs LAST, so list
order gives it none of the protection the Bash dispatcher's order gives its
enforcing guards: only its declared class keeps it from being skipped.
"""

from __future__ import annotations

import json
import sys

# Guarded, because every guard this dispatcher runs goes through the library: an
# import failure left uncaught exits 1, which Claude Code treats as a non-blocking
# error, so every block and ask would silently become an allow. `_fail_closed`
# below turns that, and a crash in `main()`, into an `ask` instead.
try:
    from _dispatch_lib import run_dispatch
except Exception as _exc:  # noqa: BLE001 -- any load failure must fail closed
    _LIB_ERROR: Exception | None = _exc
else:
    _LIB_ERROR = None

# True after `main()` or `_fail_closed` asked because a guard could NOT check
# all of this call (an enforcing hook that failed to load or crashed, or the
# library itself), as opposed to a guard that ran and asked. A hook that declares
# itself wrongly raises it only on a command with wrapped parts, which an
# Edit/Write call never has. Claude Code reads only the
# JSON, where both are the same `ask`; the Copilot adapter loads this module,
# calls `main()` and reads this flag to turn an unchecked call into a deny,
# instead of matching words in the reason. Not in the JSON, because Claude Code
# validates that object and a key it does not know is a risk to the ask itself.
GUARD_NOT_RUN = False

# Run order.
_HOOK_FILES = [
    "warn-comment-dates.py",
    "ask-plugin-cache-edit.py",
    "ask-secret-in-checkpoint.py",
    "block-worktree-path-escape.py",
]


def main() -> int:
    global GUARD_NOT_RUN
    code, GUARD_NOT_RUN = run_dispatch(__file__, _HOOK_FILES, sys.stdin.read())
    return code


def _fail_closed(why: str, exc: BaseException) -> int:
    """Ask, at exit 0, when the dispatcher itself cannot run its guards.

    Stdlib only, since it runs when `_dispatch_lib` may be what failed, and kept
    the same code in both dispatchers (`test_hooks_wiring_config.py` checks). An `ask`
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
