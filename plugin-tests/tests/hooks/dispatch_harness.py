"""Shared helpers for the two PreToolUse dispatcher tests, which were one file (`test_dispatch.py`) until it was split by rule family. Each `test_dispatch_*.py` beside this module imports what it uses from here.

The original module docstring follows.

Tests for the two PreToolUse dispatcher scripts (dispatch-bash-pretooluse.py,
dispatch-edit-write-pretooluse.py), which each replace 5 separate hook-process
spawns with 1 in-process run via `_dispatch_lib`. These exercise a representative
block / warn / allow case per dispatcher, end-to-end via subprocess, to confirm
the consolidation preserves each sibling hook's original semantics.
"""

from __future__ import annotations
import contextlib
import functools
import importlib.util
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


_HOOKS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"


_BASH_DISPATCH = _HOOKS_DIR / "dispatch-bash-pretooluse.py"


def _run(
    script: Path,
    payload: dict,
    cwd: Path | None = None,
    extra_env: dict | None = None,
    timeout: float | None = None,
) -> subprocess.CompletedProcess:
    # The subprocess inherits this shell's environment, so a developer with
    # CLA_EXPECTED_GIT_EMAIL or either ALLOW_* override set would flip these
    # tests' results. Neutralise every switch the dispatched hooks read, and let
    # a test opt one back in explicitly.
    env = {
        **os.environ,
        "ALLOW_SHARED_CLONE_MUTATION": "",
        "ALLOW_WORKTREE_PATH_ESCAPE": "",
        "ALLOW_DESTRUCTIVE_GIT": "",
        "ALLOW_GIT_IDENTITY_MISMATCH": "",
        "CLA_EXPECTED_GIT_EMAIL": "",
    }
    env.update(extra_env or {})
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(cwd) if cwd else None,
        env=env,
        timeout=timeout,
    )


def _git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _unsafe_delete_target(tmp_path: Path, make_dir_alias) -> Path:
    """A path whose `rm -rf` `block-unsafe-recursive-delete` refuses.

    That is a LINK to a directory. These dispatcher tests used a path under
    `.claude/worktrees/` while the hook carried a worktree-path trigger; that
    trigger was removed, and the tests went red because they assert on the
    dispatcher's routing, not on which shape the leaf hook happens to block.

    The alias comes from the shared `make_dir_alias` fixture in
    `tests/conftest.py`: a real symlink where permitted, an NTFS junction
    otherwise.
    """
    real = tmp_path / "far-side"
    real.mkdir()
    (real / "canary.txt").write_text("x", encoding="utf-8")
    link = tmp_path / "the-link"
    make_dir_alias(link, real)
    return link


def _hooks_copy(tmp_path: Path) -> Path:
    """Copy every hook script (dispatchers + _dispatch_lib + siblings) into a
    scratch directory so a test can corrupt one file's copy without touching
    the real hooks this whole test suite depends on."""
    dest = tmp_path / "hooks"
    dest.mkdir()
    for f in _HOOKS_DIR.glob("*.py"):
        shutil.copy(f, dest / f.name)
    return dest


def _run_copy(hooks_dir: Path, name: str, payload: dict, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(hooks_dir / name)], input=json.dumps(payload),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(cwd),
    )


# --------------------------------------------------------------------------- #
# Handler budget -- what a spent budget is allowed to drop, and what it is not
#
# Claude Code kills a handler at the hooks.json `timeout`, and a killed handler
# is enforcement that did not run. The dispatchers pre-empt that by skipping
# ADVISORY hooks once the budget is gone. These tests pin both halves: the
# warnings do get dropped (loudly), and the blocking guards never do.
# --------------------------------------------------------------------------- #


class _ExpiredDeadline:
    """Stands in for a budget already spent by earlier hooks in the same run."""

    def remaining(self) -> float:
        return -1.0

    def expired(self) -> bool:
        return True

    def has_room(self, cost_seconds: float) -> bool:
        # Nothing fits in a spent budget, which is what the real Deadline also
        # answers here: `remaining() >= cost_seconds` is False for every cost
        # once `remaining()` is negative, zero-cost included. An earlier version
        # of this comment claimed the real Deadline would ADMIT a zero-cost hook
        # — the misreading that `_dispatch_lib.Deadline.has_room`'s docstring
        # and `test_dispatch_lib.test_deadline_has_room_refuses_even_a_zero_cost_hook_once_overspent`
        # both exist to settle. The stub is a faithful stand-in, not an
        # exaggerated one.
        return False


def _load_dispatcher(filename: str):
    """Import a dispatcher in-process so its `Deadline` can be monkeypatched.

    The subprocess helper used elsewhere in this file runs a fresh interpreter,
    which gives a test no way to reach that symbol.
    """
    if str(_HOOKS_DIR) not in sys.path:
        sys.path.insert(0, str(_HOOKS_DIR))
    spec = importlib.util.spec_from_file_location(
        filename.replace("-", "_")[: -len(".py")], _HOOKS_DIR / filename
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _patch_loop(monkeypatch, mod, name: str, value) -> None:
    """Patch a name the shared loop (`_dispatch_lib.run_dispatch`) looks up, in
    the module object that dispatcher actually runs it from."""
    monkeypatch.setitem(_loop_globals(mod), name, value)


def _patch_deadline(monkeypatch, mod, make) -> None:
    """Start the dispatcher's loop on `make()` instead of a fresh `Deadline`.
    Passed in rather than patched into the library, because a guard (the
    destructive-git probes) imports `Deadline` from it for its own budget."""
    real = mod.run_dispatch

    @functools.wraps(real)
    def run_dispatch(*args, **kwargs):
        return real(*args, deadline=make(), **kwargs)

    monkeypatch.setattr(mod, "run_dispatch", run_dispatch)


def _loop_globals(mod) -> dict:
    """The library namespace the dispatcher's loop runs in."""
    return inspect.unwrap(mod.run_dispatch).__globals__


def _fake_runs(fake):
    """A stand-in for `run_loaded_hook_each` from a `fake(filename, stdin_text)`."""
    return lambda hook, texts: (fake(hook.filename, text) for text in texts)


def _declared(mod, test) -> set[str]:
    """The guards of a dispatcher whose own declaration passes `test`."""
    load = _loop_globals(mod)["load_declared_hook"]
    return {name for name in mod._HOOK_FILES if test(load(name).declaration)}


def _skippable(mod) -> set[str]:
    return _declared(mod, lambda d: d.skippable)


def _dispatch_inprocess(mod, monkeypatch, command: str) -> tuple[int, dict]:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": command}})))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        rc = mod.main()
    out = buf.getvalue().strip()
    return rc, (json.loads(out)["hookSpecificOutput"] if out else {})
