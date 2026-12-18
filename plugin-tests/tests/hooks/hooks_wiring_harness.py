"""Shared helpers for the hook wiring tests, which were one file (`test_hooks_wiring.py`) until it was split by rule family. Each `test_hooks_wiring_*.py` beside this module imports what it uses from here.

The original module docstring follows.

Wiring-integrity tests for the cla plugin's hook layer.

The whole point of the extract-cla-plugin move was relocating the hook scripts,
so the failure mode most worth guarding is a *dangling wire*: a `hooks.json`
command (or a dispatcher's `_HOOK_FILES` entry) that names a script which no
longer exists at that path. At runtime such a break is near-silent -- a hook that
fails to run is indistinguishable from one that ran and allowed, and a missing
script just errors into stderr -- so nothing else in the suite would catch it.
(This paragraph used to describe `PYEXE ... || exit 0` guards that "swallow a
missing interpreter". They exited 0 once; they exit 1 now, and the probe's own
comment records why that wording was itself the defect.) These
tests assert every referenced hook script resolves to a real file, and are
deliberately non-vacuous (they fail if the extraction found *no* references,
which would mean the regex/parse silently matched nothing).
"""

from __future__ import annotations
from pathlib import Path


_HOOKS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"


_PLUGIN_ROOT = _HOOKS_DIR.parent  # ${CLAUDE_PLUGIN_ROOT} == the plugin dir


# --------------------------------------------------------------------------- #
# The interpreter probe -- hooks/probe-python.sh
#
# The previous form was `command -v python3 || command -v py || command -v
# python`. On Windows `python3` commonly resolves to the Store alias stub, which
# EXISTS and is executable — so `command -v` succeeds, the fallbacks never fire,
# and every dispatched hook is invoked through an interpreter that cannot run
# it. The hook then exits non-zero with no output, which for a PreToolUse hook
# is indistinguishable from "ran and allowed": the whole guard set silently does
# nothing. Reproduced with a non-functional `python3` first on PATH.
#
# The probe was inlined into all five commands (plus a `_pyexe` reference copy)
# until it moved into its own file. These tests therefore split in two: the
# WIRINGS are checked for reaching the script, and the SCRIPT is checked for the
# properties that used to be substring-asserted five times over.
# --------------------------------------------------------------------------- #

_PROBE_SH = _HOOKS_DIR / "probe-python.sh"


def _probe_source() -> str:
    return _PROBE_SH.read_text(encoding="utf-8")
