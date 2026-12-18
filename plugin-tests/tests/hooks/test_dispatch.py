"""Tests for the two PreToolUse dispatcher scripts (dispatch-bash-pretooluse.py,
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
import shlex
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_HOOKS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"
_BASH_DISPATCH = _HOOKS_DIR / "dispatch-bash-pretooluse.py"
_EDIT_WRITE_DISPATCH = _HOOKS_DIR / "dispatch-edit-write-pretooluse.py"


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


# --------------------------------------------------------------------------- #
# Bash dispatcher
# --------------------------------------------------------------------------- #

def test_bash_dispatch_blocks_cd(tmp_path):
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": "cd /tmp && ls"}, "cwd": str(tmp_path)})
    assert r.returncode == 2
    assert "block-cd-in-bash.py" in r.stderr


def test_bash_dispatch_blocks_an_unsafe_recursive_delete(tmp_path, make_dir_alias):
    target = _unsafe_delete_target(tmp_path, make_dir_alias)
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": f"rm -rf {target}"}, "cwd": str(tmp_path)})
    assert r.returncode == 2
    assert "block-unsafe-recursive-delete.py" in r.stderr


def test_bash_dispatch_allows_clean_command(tmp_path):
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": "git status"}, "cwd": str(tmp_path)}, cwd=tmp_path)
    assert r.returncode == 0
    assert r.stderr.strip() == ""


def test_bash_dispatch_isolates_a_broken_sibling_hook(tmp_path, make_dir_alias):
    # A hook that fails to LOAD (position 1) must not prevent a LATER hook
    # (position 2) from still evaluating and blocking — the whole point of
    # `load_declared_hook`'s load-failure isolation.
    hooks_dir = _hooks_copy(tmp_path)
    (hooks_dir / "block-cd-in-bash.py").write_text("this is ) not ( valid python !!!", encoding="utf-8")

    target = _unsafe_delete_target(tmp_path, make_dir_alias)
    r = subprocess.run(
        [sys.executable, str(hooks_dir / "dispatch-bash-pretooluse.py")],
        input=json.dumps({"tool_input": {"command": f"rm -rf {target}"}, "cwd": str(tmp_path)}),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(tmp_path),
    )
    assert r.returncode == 2
    assert "block-unsafe-recursive-delete.py" in r.stderr  # the later hook still fired and blocked
    assert "block-cd-in-bash.py" in r.stderr               # the load failure is surfaced, not silent
    assert "failed to load" in r.stderr


# requirement: guard-hooks / A warning guard that could not run is reported
def test_bash_dispatch_reports_a_crashed_hook_as_context(tmp_path):
    """A crashed hook must reach Claude — and exit 1 is the wrong way to do it.

    A non-zero exit discards stdout entirely and surfaces only the FIRST LINE of
    stderr, so it reports strictly less than additionalContext does. The failure
    therefore travels as context at exit 0, whole.
    """
    hooks_dir = _hooks_copy(tmp_path)
    (hooks_dir / "warn-stacked-pr-merge.py").write_text(
        _WARN_DECLARATION + "def main():\n    raise RuntimeError('boom')\n", encoding="utf-8"
    )

    r = subprocess.run(
        [sys.executable, str(hooks_dir / "dispatch-bash-pretooluse.py")],
        input=json.dumps({"tool_input": {"command": "ls -la"}, "cwd": str(tmp_path)}),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(tmp_path),
    )
    assert r.returncode == 0
    context = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "warn-stacked-pr-merge" in context
    assert "boom" in context
    # Still written to stderr as well, for `claude --debug`.
    assert "boom" in r.stderr


def _run_copy(hooks_dir: Path, name: str, payload: dict, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(hooks_dir / name)], input=json.dumps(payload),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(cwd),
    )


# requirement: guard-hooks / A guard that could not run asks first
@pytest.mark.parametrize("name", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_dispatcher_whose_library_fails_to_load_asks_instead_of_allowing(tmp_path, name):
    """Every guard runs through `_dispatch_lib`. Left uncaught, its import failure exits 1, a
    non-blocking error, so every block and ask would silently become an allow."""
    hooks_dir = _hooks_copy(tmp_path)
    (hooks_dir / "_dispatch_lib.py").write_text("raise ImportError('planted')\n", encoding="utf-8")
    payload = {"tool_input": {"command": "ls", "file_path": str(tmp_path / "x.py"), "content": "x"},
               "cwd": str(tmp_path)}
    r = _run_copy(hooks_dir, name, payload, tmp_path)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "ask"
    assert "_dispatch_lib failed to load" in out["permissionDecisionReason"]
    assert "Traceback (most recent call last)" in r.stderr and "planted" in r.stderr


def test_a_block_survives_a_failure_to_format_its_message(tmp_path):
    """A guard that already blocked stays a block: the crash path's ask must not replace it."""
    hooks_dir = _hooks_copy(tmp_path)
    with (hooks_dir / "_dispatch_lib.py").open("a", encoding="utf-8") as lib:
        lib.write("\n\ndef compose_output(*args, **kwargs):  # planted\n    raise RuntimeError('planted')\n")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "cd /tmp && ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 2, (r.stdout, r.stderr)
    assert "block-cd-in-bash" in r.stderr


def test_a_dispatcher_that_crashes_in_main_asks_instead_of_allowing(tmp_path):
    hooks_dir = _hooks_copy(tmp_path)
    with (hooks_dir / "_dispatch_lib.py").open("a", encoding="utf-8") as lib:
        lib.write("\n\nclass Deadline:  # planted: main() crashes on its first use\n"
                  "    def __init__(self):\n        raise RuntimeError('planted crash')\n")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "ask"
    assert "the dispatcher crashed: RuntimeError: planted crash" in out["permissionDecisionReason"]


# --------------------------------------------------------------------------- #
# Edit|Write dispatcher
# --------------------------------------------------------------------------- #

def test_edit_write_dispatch_blocks_path_escape(tmp_path):
    primary = tmp_path / "primary"
    primary.mkdir()
    _git(primary, "init", "-b", "master")
    _git(primary, "config", "user.email", "t@t.t")
    _git(primary, "config", "user.name", "t")
    (primary / "f.txt").write_text("x", encoding="utf-8")
    _git(primary, "add", "-A")
    _git(primary, "commit", "-m", "init")
    wt = tmp_path / "wt"
    _git(primary, "worktree", "add", str(wt), "-b", "feature/x")

    escape_target = primary / "escaped.txt"
    r = subprocess.run(
        [sys.executable, str(_EDIT_WRITE_DISPATCH)],
        input=json.dumps({"tool_input": {"file_path": str(escape_target), "content": "x"}}),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(wt),
        env={**os.environ, "ALLOW_WORKTREE_PATH_ESCAPE": ""},
    )
    assert r.returncode == 2
    assert "block-worktree-path-escape.py" in r.stderr


# requirement: guard-hooks / Every guard warning reaches the agent
def test_edit_write_dispatch_warns_comment_date(tmp_path):
    target = tmp_path / "script.py"
    target.write_text("x = 1\n", encoding="utf-8")
    r = _run(
        _EDIT_WRITE_DISPATCH,
        {
            "tool_input": {
                "file_path": str(target),
                "old_string": "x = 1",
                "new_string": "x = 1  # confirmed 2026-07-12",
            },
            "cwd": str(tmp_path),
        },
        cwd=tmp_path,
    )
    assert r.returncode == 0
    out = json.loads(r.stdout)
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "YYYY-MM-DD" in ctx


def test_edit_write_dispatch_allows_clean_edit(tmp_path):
    target = tmp_path / "notes.ts"
    r = _run(
        _EDIT_WRITE_DISPATCH,
        {"tool_input": {"file_path": str(target), "content": "export const x = 1;\n"}, "cwd": str(tmp_path)},
        cwd=tmp_path,
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""
    assert r.stderr.strip() == ""


def _primary_and_worktree(tmp_path):
    """A committed primary clone plus a linked worktree, for the escape guard."""
    primary = tmp_path / "primary"
    primary.mkdir()
    _git(primary, "init", "-b", "master")
    _git(primary, "config", "user.email", "t@t.t")
    _git(primary, "config", "user.name", "t")
    (primary / "f.txt").write_text("x", encoding="utf-8")
    _git(primary, "add", "-A")
    _git(primary, "commit", "-m", "init")
    wt = tmp_path / "wt"
    _git(primary, "worktree", "add", str(wt), "-b", "feature/x")
    return primary, wt


def test_edit_write_dispatch_does_not_drop_earlier_warning_when_later_hook_blocks(tmp_path):
    # Regression: warn-comment-dates.py (position 1) fires a non-blocking
    # stdout-JSON warning, then block-worktree-path-escape.py (position 2)
    # blocks on the same edit. The earlier warning must still reach the user
    # via stderr (the only channel fed back on a block) instead of vanishing.
    primary, wt = _primary_and_worktree(tmp_path)

    # Escapes the worktree (blocks) AND adds a dated code comment (would
    # otherwise only warn), so both hooks have something to say on one call.
    # `.py` with a `#` comment: warn-comment-dates is deliberately scoped to
    # .py/.sh so Markdown headings never trigger it.
    payload = {
        "tool_input": {
            "file_path": (primary / "src" / "thing.py").as_posix(),
            "old_string": "x = 1",
            "new_string": "# fixed on 2026-01-01\nx = 2",
        },
    }
    r = subprocess.run(
        [sys.executable, str(_EDIT_WRITE_DISPATCH)],
        input=json.dumps(payload),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(wt),
        env={**os.environ, "ALLOW_WORKTREE_PATH_ESCAPE": "", "CLAUDE_PROJECT_DIR": str(primary)},
    )
    assert r.returncode == 2
    assert "block-worktree-path-escape.py" in r.stderr
    assert "2026-01-01" in r.stderr  # the earlier warning survived


def test_override_notice_reaches_claude_through_the_edit_write_dispatcher(tmp_path):
    primary, wt = _primary_and_worktree(tmp_path)
    payload = {"tool_input": {"file_path": (primary / "src" / "thing.py").as_posix(),
                              "content": "x = 1\n"}}
    r = subprocess.run(
        [sys.executable, str(_EDIT_WRITE_DISPATCH)],
        input=json.dumps(payload),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(wt),
        env={**os.environ, "ALLOW_WORKTREE_PATH_ESCAPE": "1", "CLAUDE_PROJECT_DIR": str(primary)},
    )
    assert r.returncode == 0
    context = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "DISABLED by ALLOW_WORKTREE_PATH_ESCAPE=1" in context


def test_edit_write_dispatch_isolates_a_broken_sibling_hook(tmp_path):
    hooks_dir = _hooks_copy(tmp_path)
    (hooks_dir / "warn-comment-dates.py").write_text(
        _WARN_DECLARATION + "this is ) not ( valid python !!!", encoding="utf-8"
    )

    target = tmp_path / "script.py"
    r = subprocess.run(
        [sys.executable, str(hooks_dir / "dispatch-edit-write-pretooluse.py")],
        input=json.dumps({"tool_input": {"file_path": str(target), "content": "x = 1\n"}}),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(tmp_path),
    )
    # Nothing else blocks this edit, but the load failure must still be visible —
    # as additionalContext, the only non-blocking channel Claude reads.
    assert r.returncode == 0
    context = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "warn-comment-dates.py" in context
    assert "failed to load" in context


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


def _advisory(mod) -> set[str]:
    return _declared(mod, lambda d: d.hook_class == "warn")


def _skippable(mod) -> set[str]:
    return _declared(mod, lambda d: d.skippable)


# What a broken advisory guard still declares, so a test of a crashed WARNING
# guard is not turned into one of a guard with no declaration (which is enforcing).
_WARN_DECLARATION = 'HOOK_CLASS = "warn"\nHOOK_WORST_CASE_SECONDS = 0.0\n'


def _run_in_process(mod, payload: dict, monkeypatch) -> int:
    _patch_deadline(monkeypatch, mod, _ExpiredDeadline)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    return mod.main()


# requirement: guard-hooks / A shortage of hook time drops only warnings
def test_bash_dispatch_skips_advisory_hooks_when_the_budget_is_spent(monkeypatch, capsys, tmp_path):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc = _run_in_process(mod, {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, monkeypatch)
    captured = capsys.readouterr()

    assert rc == 0
    # Reported to the DEBUG LOG, naming every hook dropped — but deliberately
    # not to Claude's context. An advisory hook stepping aside under load is
    # this mechanism working, not a defect, and putting it in context on every
    # busy call is noise on the hottest path in the session.
    assert "skipped" in captured.err
    for advisory in _advisory(mod):
        assert advisory in captured.err, f"{advisory} was skipped without being named"
    assert captured.out.strip() == "", (
        "a routine advisory skip must not inject context into an ordinary call"
    )


# requirement: guard-hooks / A shortage of hook time drops only warnings
def test_bash_dispatch_still_blocks_after_the_budget_is_spent(monkeypatch, capsys, tmp_path):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc = _run_in_process(
        mod, {"tool_input": {"command": "cd /tmp && ls"}, "cwd": str(tmp_path)}, monkeypatch
    )
    assert rc == 2, "an expired budget must never downgrade a block to an allow"
    assert "block-cd-in-bash.py" in capsys.readouterr().err


# requirement: guard-hooks / A shortage of hook time drops only warnings
def test_edit_write_dispatch_still_blocks_after_the_budget_is_spent(monkeypatch, capsys, tmp_path):
    # Worth its own case: in this dispatcher the BLOCKING hook sits last in
    # _HOOK_FILES, so list order gives it none of the protection the Bash
    # dispatcher happens to get. Only its declared class saves it.
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    primary, wt = _primary_and_worktree(tmp_path)
    monkeypatch.chdir(wt)
    monkeypatch.setenv("ALLOW_WORKTREE_PATH_ESCAPE", "")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(primary))
    rc = _run_in_process(
        mod,
        {"tool_input": {"file_path": (primary / "src" / "thing.ts").as_posix(),
                        "content": "export const x = 1;\n"}},
        monkeypatch,
    )
    assert rc == 2
    assert "block-worktree-path-escape.py" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# `ask` escalation -- the middle tier between allow and block
#
# Only one process's stdout is read per PreToolUse call, so a child hook's
# permissionDecision has to be re-emitted by the dispatcher or it is silently
# downgraded to an allow. These pin that it survives, and that a real block
# still outranks it.
# --------------------------------------------------------------------------- #


def test_bash_dispatch_reemits_an_ask_escalation(tmp_path):
    r = _run(
        _BASH_DISPATCH,
        {"tool_input": {"command": "git push --force origin feature/x"}, "cwd": str(tmp_path)},
    )
    assert r.returncode == 0, "an ask must not block the call"
    payload = json.loads(r.stdout)
    nested = payload["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "force-push" in nested["permissionDecisionReason"]


def test_bash_dispatch_lets_a_block_outrank_an_ask(tmp_path, make_dir_alias):
    # A force-push (ask, position 2) chained with an unsafe recursive delete
    # (block, position 3): the ask is raised FIRST and must still lose. Deny >
    # ask, so the call is refused outright and no permission prompt is offered
    # as an alternative. Ordering matters here — a block that merely
    # short-circuits before the ask would pass this vacuously.
    target = _unsafe_delete_target(tmp_path, make_dir_alias)
    r = _run(
        _BASH_DISPATCH,
        {"tool_input": {"command": f"git push --force origin main && rm -rf {target}"},
         "cwd": str(tmp_path)},
    )
    assert r.returncode == 2
    assert "block-unsafe-recursive-delete.py" in r.stderr
    assert r.stdout.strip() == "", "a blocked call must not also emit an ask"


def test_bash_dispatch_stays_silent_on_a_guarded_force_push(tmp_path):
    # --force-with-lease is deliberately not escalated; see the hook's docstring.
    r = _run(
        _BASH_DISPATCH,
        {"tool_input": {"command": "git push --force-with-lease origin feature/x"},
         "cwd": str(tmp_path)},
    )
    assert r.returncode == 0
    assert r.stdout.strip() == ""


def test_an_ask_survives_an_unrelated_hook_crashing(tmp_path):
    """A permission decision is only honoured on exit 0.

    Reporting an unrelated hook's failure through the exit code discarded the
    escalation entirely: one sibling with a typo, and every force-push in the
    session ran unprompted. The failure notice rides in the prompt text instead.
    """
    hooks = _hooks_copy(tmp_path)
    (hooks / "warn-stacked-pr-merge.py").write_text(
        _WARN_DECLARATION + "this is not valid python(\n", encoding="utf-8"
    )
    r = _run(
        hooks / "dispatch-bash-pretooluse.py",
        {"tool_input": {"command": "git push --force origin feature/x"},
         "cwd": str(tmp_path)},
    )
    assert r.returncode == 0, "a crashed sibling must not discard the ask"
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "force-push" in nested["permissionDecisionReason"]
    # The failure travels alongside it as context, not in place of it: an ask
    # and advisory text coexist in one hookSpecificOutput object.
    assert "crashed" in nested["additionalContext"]


# requirement: guard-hooks / A shortage of hook time drops only warnings
def test_an_ask_survives_a_spent_budget(monkeypatch, capsys, tmp_path):
    # The block case is covered above; an ask leaves no trace in the exit code,
    # so losing it to budget pressure would be invisible.
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    monkeypatch.setenv("ALLOW_DESTRUCTIVE_GIT", "")
    rc = _run_in_process(
        mod,
        {"tool_input": {"command": "git push --force origin feature/x"},
         "cwd": str(tmp_path)},
        monkeypatch,
    )
    out = capsys.readouterr().out
    assert rc == 0
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"


# requirement: git-guards / A broad git add that would stage untracked files asks first
def test_bash_dispatch_reemits_the_broad_git_add_ask(tmp_path):
    """End to end: the leaf hook's ask leaves the real dispatcher process."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "stray.txt").write_text("x", encoding="utf-8")
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": "git add -A"}, "cwd": str(repo)}, cwd=repo)
    assert r.returncode == 0, "an ask must not block the call"
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "`stray.txt`" in nested["permissionDecisionReason"]
    assert "ask-broad-git-add.py" in nested["permissionDecisionReason"]


def test_bash_dispatch_stays_silent_on_a_named_git_add(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "stray.txt").write_text("x", encoding="utf-8")
    (repo / "wanted.txt").write_text("x", encoding="utf-8")
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": "git add wanted.txt"}, "cwd": str(repo)}, cwd=repo)
    assert r.returncode == 0
    assert "permissionDecision" not in r.stdout


# requirement: git-guards / A commit message carrying Measured-by none is refused
def test_bash_dispatch_blocks_a_measured_by_none_commit(tmp_path):
    r = _run(_BASH_DISPATCH, {
        "tool_input": {"command": 'git commit -m "fix: x" -m "Measured-by: none"'}, "cwd": str(tmp_path),
    })
    assert r.returncode == 2
    assert "block-dishonest-commit.py" in r.stderr


# requirement: git-guards / An empty review-round commit is refused
def test_bash_dispatch_blocks_an_empty_round_commit_and_forwards_the_empty_commit_warning(tmp_path):
    r = _run(_BASH_DISPATCH, {
        "tool_input": {"command": 'git commit --allow-empty -m "fix: review round 1"'}, "cwd": str(tmp_path),
    })
    assert r.returncode == 2
    assert "review-round subject" in r.stderr
    r = _run(_BASH_DISPATCH, {
        "tool_input": {"command": 'git commit --allow-empty -m "init"'}, "cwd": str(tmp_path),
    })
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert "permissionDecision" not in nested
    assert "[block-dishonest-commit] `git commit --allow-empty`" in nested["additionalContext"]


# requirement: git-guards / A commit that would add a debug tag asks first
def test_bash_dispatch_reemits_the_staged_debug_tag_ask(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "probe.py").write_text("print('[" + "DEBUG-a3f1] x')\n", encoding="utf-8")
    _git(repo, "add", "probe.py")
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": "git commit -m x"}, "cwd": str(repo)}, cwd=repo)
    assert r.returncode == 0, "an ask must not block the call"
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "`probe.py:1`" in nested["permissionDecisionReason"]
    assert "ask-staged-debug-tag.py" in nested["permissionDecisionReason"]


def test_an_errored_commit_message_hook_escalates_as_enforcing(monkeypatch):
    """`block-dishonest-commit.py` is enforcing: if it cannot load, its check did
    not run, and the dispatcher asks rather than allowing silently."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "block-dishonest-commit.py",
        {"tool_name": "Bash", "tool_input": {"command": "echo hi"}},
    )
    assert rc == 0
    assert nested["permissionDecision"] == "ask"
    assert "block-dishonest-commit.py" in nested["permissionDecisionReason"]


def test_a_spent_budget_skips_the_best_effort_hook_and_says_so(monkeypatch, capsys, tmp_path):
    """The trade `HOOK_BEST_EFFORT` makes, pinned: under a spent budget the
    broad-add and staged-debug-tag checks are skipped (as their own git
    timeouts would), named in the debug log, and no context is injected into
    the call."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    assert _declared(mod, lambda d: d.best_effort) == {"ask-broad-git-add.py", "ask-staged-debug-tag.py"}
    rc = _run_in_process(mod, {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, monkeypatch)
    captured = capsys.readouterr()
    assert rc == 0
    assert "ask-broad-git-add.py" in captured.err
    assert "ask-staged-debug-tag.py" in captured.err
    assert captured.out.strip() == ""


# requirement: guard-hooks / A guard that could not run asks first
def test_an_errored_best_effort_hook_stays_a_warning(monkeypatch):
    """A best-effort hook that failed to load is reported like an advisory one:
    as context, not as the ENFORCING-guard ask, which would fire on every call."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "ask-broad-git-add.py",
        {"tool_name": "Bash", "tool_input": {"command": "echo hi"}},
    )
    assert rc == 0
    assert "permissionDecision" not in nested
    assert "additionalContext" in nested


# requirement: guard-hooks / Every guard warning reaches the agent
def test_advisory_warnings_travel_on_the_channel_claude_actually_reads(tmp_path):
    """The defect this closes: the whole Bash warn tier reached nobody.

    Per the hook contract, stderr from a hook exiting 0 goes to the debug log
    and Claude never sees it. Every warn-* hook on this matcher wrote there and
    exited 0, so they spawned subprocesses on every call and delivered nothing.
    Asserted end-to-end rather than in-process, because the bug was entirely
    about which stream the real process writes to.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    # An untracked, separator-free, scratch-named file at the repo root is what
    # warn-stray-scratch-artifact fires on before a `git commit`.
    (repo / "scratchpad-dump.txt").write_text("x", encoding="utf-8")
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": "git commit -m x"}, "cwd": str(repo)}, cwd=repo)

    assert r.returncode == 0
    assert r.stdout.strip(), (
        "a warning that exists only on stderr at exit 0 is delivered to nobody"
    )
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["additionalContext"].strip()


def test_edit_write_dispatch_also_keeps_skips_out_of_context(monkeypatch, capsys, tmp_path):
    """The twin of the Bash case, which had no coverage.

    This is the hotter of the two dispatchers, and reverting its
    `print(notice, file=sys.stderr)` back to `warnings.append(notice)` left the
    entire suite green — so the policy was pinned on one dispatcher only.
    """
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    target = tmp_path / "notes.md"
    rc = _run_in_process(
        mod,
        {"tool_input": {"file_path": str(target), "content": "hello\n"},
         "cwd": str(tmp_path)},
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert "skipped" in captured.err, "the skip must still be diagnosable"
    for advisory in _advisory(mod):
        assert advisory in captured.err
    if captured.out.strip():
        assert "skipped" not in json.loads(captured.out)["hookSpecificOutput"].get(
            "additionalContext", ""
        ), "a routine advisory skip must not inject context on every Edit"


# --------------------------------------------------------------------------- #
# MD-10 — an errored ENFORCING hook read as `allow`
#
# `_dispatch_lib`'s docstring told callers to exit non-zero-non-2 when any hook
# errored. Neither dispatcher did, and neither should: a non-zero exit makes
# Claude Code discard stdout, DOWNGRADING a pending `ask` to an allow and
# surfacing only the first line of merged stderr. The contract was stated one
# way and implemented another, and the implementation was right.
#
# But the consequence it warned about was real. An enforcing guard that failed
# to load did not run its check, and from the outside that is indistinguishable
# from one that ran and allowed -- reported only through stderr, which for an
# exit-0 hook reaches the debug log alone.
# --------------------------------------------------------------------------- #


def _dispatch_with_errored(monkeypatch, dispatcher, target, payload):
    """Run `dispatcher.main()` with exactly one hook reporting errored=True."""
    import _dispatch_lib as lib

    def one(filename, stdin_text, argv=None):
        return lib.HookResult(0, "", "", filename == target)

    _patch_loop(monkeypatch, dispatcher, "run_loaded_hook_each", _fake_runs(one))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = dispatcher.main()
    out = buf.getvalue().strip()
    return rc, (json.loads(out)["hookSpecificOutput"] if out else {})


# requirement: guard-hooks / A guard that could not run asks first
def test_an_errored_enforcing_hook_escalates_to_ask(monkeypatch):
    """`ask` is the one channel that reaches the user and cannot be ignored,
    and it costs nothing when the call was legitimate."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "block-unsafe-recursive-delete.py",
        {"tool_name": "Bash", "tool_input": {"command": "echo hi"}},
    )
    assert rc == 0, "must stay fail-open — a non-zero exit discards this payload"
    assert nested.get("permissionDecision") == "ask"
    assert "ENFORCING" in nested.get("permissionDecisionReason", "")
    assert "block-unsafe-recursive-delete.py" in nested.get("permissionDecisionReason", "")


# requirement: guard-hooks / A warning guard that could not run is reported
def test_an_errored_advisory_hook_stays_a_warning(monkeypatch):
    """Losing a warning is the acceptable half of the trade this dispatcher
    already makes for budget. Escalating those too would train the user to
    dismiss the prompt, which costs the enforcing case its only channel."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "warn-stacked-pr-merge.py",
        {"tool_name": "Bash", "tool_input": {"command": "echo hi"}},
    )
    assert rc == 0
    assert "permissionDecision" not in nested
    assert "additionalContext" in nested


def test_no_errored_hook_produces_no_prompt(monkeypatch):
    """Non-vacuity partner: the escalation must not fire on a healthy run."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, None,
        {"tool_name": "Bash", "tool_input": {"command": "echo hi"}},
    )
    assert rc == 0
    assert nested.get("permissionDecision") is None


# requirement: guard-hooks / A guard that could not run asks first
def test_the_edit_write_dispatcher_also_escalates_without_crashing(monkeypatch):
    """CRITICAL regression. The escalation was applied to BOTH dispatchers, but
    the edit/write one has no `asks` variable — it died with
    `NameError: name 'asks' is not defined` on EVERY Edit/Write whenever an
    enforcing hook errored, discarding every other hook's output on that call.
    Strictly worse than the silent-allow it replaced.

    It also had no ask CHANNEL at all (`_context_json` emits only
    `additionalContext`), so even a defined variable would have been dropped.
    Both new escalation tests loaded only the Bash dispatcher, so nothing saw it."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "block-worktree-path-escape.py",
        {"tool_name": "Write", "tool_input": {"file_path": "x.md", "content": "y"}},
    )
    assert rc == 0
    assert nested.get("permissionDecision") == "ask"
    assert "ENFORCING" in nested.get("permissionDecisionReason", "")


def test_bash_dispatch_stays_well_inside_the_hook_timeout_on_a_hostile_command(tmp_path):
    """Per-operator work once made 199 message heredocs plus 36000 plain lines take
    23 s against a 15 s hook timeout, and a killed hook lets the command through."""
    import time

    message = "git commit -m \"$(cat <<'EOF'\nfix: x\nEOF\n)\"\n"
    command = message * 199 + "git status\n" * 36000 + "git reset --hard HEAD~1"
    started = time.perf_counter()
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})
    assert time.perf_counter() - started < 8.0
    assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"


def _fake_plugins_home(tmp_path, monkeypatch) -> Path:
    """A fake HOME with one cached plugin version, and no plugin variables set."""
    home = tmp_path / "home"
    (home / ".claude" / "plugins" / "cache" / "m" / "p" / "1").mkdir(parents=True)
    for name in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_PLUGIN_CACHE_DIR", "CLAUDE_PLUGIN_ROOT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return home / ".claude" / "plugins" / "cache" / "m" / "p" / "1"


# requirement: guard-hooks / A write into an installed plugin copy asks first
def test_edit_write_dispatch_still_asks_about_a_plugin_copy_after_the_budget_is_spent(
    monkeypatch, capsys, tmp_path
):
    """The cache guard is enforcing, not best-effort: a spent budget skips only
    the date warning, and the ask still leaves the dispatcher."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    assert "ask-plugin-cache-edit.py" not in _advisory(mod)
    version = _fake_plugins_home(tmp_path, monkeypatch)
    rc = _run_in_process(
        mod,
        {"tool_input": {"file_path": str(version / "README.md"), "content": "x\n"},
         "cwd": str(tmp_path)},
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0
    nested = json.loads(captured.out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "ask-plugin-cache-edit.py" in nested["permissionDecisionReason"]
    assert "warn-comment-dates.py" in captured.err  # the advisory hook was the one skipped


def test_edit_write_dispatch_block_outranks_the_plugin_copy_ask(monkeypatch, capsys):
    """deny > ask: a later block wins over an earlier hook's ask."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    ask = json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": "planted ask"}})

    def fake(filename, stdin_text, argv=None):
        if filename == "ask-plugin-cache-edit.py":
            return lib.HookResult(0, ask, "")
        if filename == "block-worktree-path-escape.py":
            return lib.HookResult(2, "", "planted block")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert mod.main() == 2
    captured = capsys.readouterr()
    assert "planted block" in captured.err
    assert captured.out == ""


def test_edit_write_dispatch_joins_a_hook_ask_with_the_enforcing_escalation(monkeypatch):
    """Both asks reach the user in one prompt: neither replaces the other."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    ask = json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": "planted ask"}})

    def fake(filename, stdin_text, argv=None):
        if filename == "ask-plugin-cache-edit.py":
            return lib.HookResult(0, ask, "")
        return lib.HookResult(0, "", "", filename == "block-worktree-path-escape.py")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert mod.main() == 0
    reason = json.loads(buf.getvalue())["hookSpecificOutput"]["permissionDecisionReason"]
    assert "planted ask" in reason
    assert "ENFORCING" in reason


def test_an_errored_plugin_cache_hook_escalates_as_enforcing(monkeypatch):
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "ask-plugin-cache-edit.py",
        {"tool_name": "Edit", "tool_input": {"file_path": "x.md", "new_string": "y"}},
    )
    assert rc == 0
    assert nested.get("permissionDecision") == "ask"
    assert "ask-plugin-cache-edit.py" in nested.get("permissionDecisionReason", "")


def _secret_url() -> str:
    """A connection string with a real-looking password, joined at runtime so no
    secret-shaped literal sits in this file."""
    return "".join(("postgres://app:", "s3cr3t", "Passw0rd", "@db.internal/app"))


# requirement: guard-hooks / A secret written into a committed briefing asks first
def test_edit_write_dispatch_still_asks_about_a_checkpoint_secret_after_the_budget_is_spent(
    monkeypatch, capsys, tmp_path
):
    """The secret guard is enforcing, not best-effort: a spent budget skips only
    the date warning, and the ask still leaves the dispatcher."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    assert "ask-secret-in-checkpoint.py" not in _advisory(mod)
    target = tmp_path / "cla.io" / "checkpoints" / "x.md"
    rc = _run_in_process(
        mod,
        {"tool_input": {"file_path": str(target), "content": _secret_url()}, "cwd": str(tmp_path)},
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0
    nested = json.loads(captured.out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "ask-secret-in-checkpoint.py" in nested["permissionDecisionReason"]
    assert _secret_url() not in captured.out
    assert "warn-comment-dates.py" in captured.err  # the advisory hook was the one skipped


def test_an_errored_checkpoint_secret_hook_escalates_as_enforcing(monkeypatch):
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "ask-secret-in-checkpoint.py",
        {"tool_name": "Write", "tool_input": {"file_path": "cla.io/checkpoints/x.md", "content": "y"}},
    )
    assert rc == 0
    assert nested.get("permissionDecision") == "ask"
    assert "ask-secret-in-checkpoint.py" in nested.get("permissionDecisionReason", "")


def test_the_edit_write_dispatcher_ignores_a_non_ask_decision(monkeypatch):
    """Only `ask` is re-emitted; an `allow` or a malformed payload from a hook is not a prompt."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    assert _loop_globals(mod)["extract_ask"]("") is None
    assert _loop_globals(mod)["extract_ask"]("not json") is None
    assert _loop_globals(mod)["extract_ask"]("[]") is None
    assert _loop_globals(mod)["extract_ask"]('{"hookSpecificOutput": []}') is None
    assert _loop_globals(mod)["extract_ask"](json.dumps({"hookSpecificOutput": {"permissionDecision": "allow"}})) is None
    assert _loop_globals(mod)["extract_ask"](json.dumps({"hookSpecificOutput": {"permissionDecision": "ask"}})) == (
        "A guard requested confirmation."
    )


def test_the_edit_write_dispatcher_leaves_advisory_errors_as_context(monkeypatch):
    """Non-vacuity partner for the dispatcher that had no coverage at all."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    rc, nested = _dispatch_with_errored(
        monkeypatch, mod, "warn-comment-dates.py",
        {"tool_name": "Write", "tool_input": {"file_path": "x.md", "content": "y"}},
    )
    assert rc == 0
    assert "permissionDecision" not in nested


# --------------------------------------------------------------------------- #
# Command substitution inside double quotes / backticks EXECUTES, so the guards
# must see its body; single-quoted text and plain prose must stay hidden.
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "command, reason_word",
    [
        ('echo "$(git reset --hard HEAD~1)"', "reset --hard"),
        ("echo `git push --force origin feat`", "force-push"),
        ('echo "`git push --force origin feat`"', "force-push"),
        ('echo "x $(echo y; git push --force origin feat) z"', "force-push"),
        ('git commit -m "$(git reset --hard HEAD~1)"', "reset --hard"),
        # the flag is the LAST thing before the substitution closes
        ('echo "$(git reset --hard)"', "reset --hard"),
        ('echo "$(git push -f)"', "force-push"),
        ('echo "$(git push --force)"', "force-push"),
        ("x=`git reset --hard`", "reset --hard"),
        # an UNQUOTED heredoc is expanded, so its substitutions run
        ("cat <<EOF\nnow $(git reset --hard HEAD)\nEOF", "reset --hard"),
        # a heredoc fed to a shell executes its body, however the shell is spelled
        ("bash <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("/bin/bash <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("bash.exe <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("cat <<'EOF' | bash\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("cat <<'EOF' | sh -s\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("cat <<EOF | bash\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("tee x.sh <<'EOF' | bash\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("ssh host <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        # the interpreter is the only thing on an otherwise data-looking line
        ("/bin/bash -c \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        ("bash.exe -c \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        ("C:\\\\Git\\\\bin\\\\bash.exe -c \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        ("source /dev/stdin <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        (". /dev/stdin <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("fish <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("pwsh -Command - <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("source <(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)", "reset --hard"),
        ("eval \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        # a script written and then run, or written to a name that may be run
        ("cat > x.sh <<'EOF'\ngit reset --hard HEAD\nEOF\nbash x.sh", "reset --hard"),
        ("cat > x.sh <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("cat > runme <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        # only a plain quoted word is a delimiter we trust
        ("cat <<-'EOF' > n.md\n\tgit reset --hard HEAD\n\tEOF", "reset --hard"),
        ("cat > n.md <<EOF\nplain git reset --hard prose\nEOF", "reset --hard"),
        ('cat <<E"O"F\nhello\nEOF\ngit reset --hard\nE', "reset --hard"),
        ("cat <<'END-OF-FILE'\nx\nEND-OF-FILE\ngit reset --hard HEAD\nEND", "reset --hard"),
        # an operator that is not a real heredoc must not hide the lines after it
        ('echo "<<EOF"\ngit reset --hard HEAD\nEOF', "reset --hard"),
        ("# cat <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        # a heredoc body written inside another heredoc body is data; what follows is not
        ("cat <<'A'\ncat <<'B'\nA\ngit reset --hard\nB", "reset --hard"),
        # an unquoted body is expanded, so quotes and case do not hide the command
        ('cat <<EOF\n$(echo ")"; git reset --hard)\nEOF', "reset --hard"),
        ("cat <<EOF\n$(case x in x) git reset --hard;; esac)\nEOF", "reset --hard"),
        # CRLF line endings: the body is data but what follows is not
        ("cat <<'EOF'\r\nx\r\nEOF\r\ngit reset --hard HEAD\r\n", "reset --hard"),
        # the "operator" is not one the shell sees: comment, single quotes, another body
        ("git commit -m x # \"x \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git status; # \"x \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m 'a \"$(cat <<'EOF'\n'; git reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -F - <<X\ngit commit -m \"$(cat <<'EOF'\nX\n: \\\"\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -F - <<<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\nmsg\nEOF\n)\" ; git reset --hard HEAD~1", "reset --hard"),
        # inside $( ), bash also ends a heredoc at a line that only STARTS with the word
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOF)\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOF )\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOF\t)\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOFx)\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        # a backtick inside a quote must not pair across real commands
        ("cat > x.sh <<'EOF'\n echo ' ` '; git reset --hard HEAD~1; echo ' ` '\nEOF\nchmod +x x.sh && ./x.sh", "reset --hard"),
        ("cat > Makefile <<'EOF'\nall:\n\t@echo ' ` '; git reset --hard HEAD~1; echo ' ` '\nEOF\nmake", "reset --hard"),
        # backtick spans are not blanked when the heredoc is not plainly data
        ("# `cat <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("bash <<'EOF' # `\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("sh <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("$SHELL <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("$0 <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("/bin/bash <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("bash.exe <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("ls # cat <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        # an earlier unquoted heredoc may make the quoted "operator" a body line
        ("cat <<X\ncat > f <<'EOF'\nX\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        # `.` runs a script: an alias or a sourced stdin reads the message back
        ("git commit --allow-empty -m \"$(cat <<'EOF'\n: \\\"\ngit reset --hard HEAD~1\nEOF\n)\" && git -c alias.r='!. /dev/stdin <<< \"$(git log -1 --format=%B)\"' r", "reset --hard"),
        # a `<<<` here-string is never a heredoc operator
        ("bash <<<'EOF'\n`git reset --hard HEAD`\nEOF", "reset --hard"),
        # the substitution's OUTPUT is run: the command that runs it may sit elsewhere
        ("$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("x=$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\n$x", "reset --hard"),
        ("x=$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\nbash -c \"$x\"", "reset --hard"),
        ("eval \\\n$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("eval $(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("bash <(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("source <(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("$SHELL <<< $(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("$0 <<< $(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("{\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n} | bash", "reset --hard"),
        ("(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n) | bash", "reset --hard"),
        ("f() {\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n}\nf | bash", "reset --hard"),
        ("for i in 1; do\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\ndone | sh", "reset --hard"),
        ("if true; then\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\nfi | bash", "reset --hard"),
        ("while true; do\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\ndone | bash", "reset --hard"),
        ("cat <<'EOF' > out.md\ngit reset --hard HEAD~1\nEOF\nbash out.md", "reset --hard"),
        ("cat > out.txt <<'EOF'\ngit reset --hard HEAD~1\nEOF\nsource out.txt", "reset --hard"),
        # a consumer on a LATER line (or after `;`/`&&`) keeps even a message body visible
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\" && bash x.sh", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"; eval \"$x\"", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"\nbash x.sh", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\" | bash", "reset --hard"),
        ("echo \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m $(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("git commit \\\n-m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\" && ./run.sh", "reset --hard"),
        # the message text itself is not blanked unless it is a plain quoted delimiter
        ("git commit -m \"$(cat <<EOF\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m \"$(cat <<'END-X'\ngit reset --hard HEAD~1\nEND-X\n)\"", "reset --hard"),
    ],
)
def test_bash_dispatch_asks_on_a_destructive_command_inside_a_substitution(
    tmp_path, command, reason_word
):
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert reason_word in nested["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "reset --hard docs"',
        "echo 'literal $(git reset --hard HEAD~1) text'",
        "echo '`git push --force origin feat`'",
        'echo "escaped \\$(git reset --hard HEAD~1) text"',
        'echo "git push --force origin feat"',
        # text AFTER a closed substitution is still prose
        'echo "$(date) then git reset --hard HEAD~1"',
        'echo "`date` then git push --force origin feat"',
        # heredoc bodies with a QUOTED delimiter are data, in every wrapper
        'git commit -m "$(cat <<\'EOF\'\nfix: now asks on git reset --hard in a substitution\nEOF\n)"',
        'git commit -m "$(cat <<\'EOF\'\nfix: do not git push -f; it\'s a git branch -D thing\nEOF\n)"',
        'gh pr create --title t --body "$(cat <<\'EOF\'\nuse `gh pr merge 12` or Bash(gh pr merge:*)\nEOF\n)"',
        'git commit -m "$(cat <<"EOF"\nreset --hard (see git reset --hard HEAD)\nEOF\n)"',
        "cat > notes.md <<'EOF'\nRun `git push --force origin x` to fix.\nEOF",
        "cat > notes.md <<'EOF'\n```bash\ngit reset --hard HEAD\n```\nEOF",
        "gh pr comment 5 --body-file - <<'EOF'\nuse `git branch -D old` after\nEOF",
        'git tag -a v1 -m "$(cat <<\'EOF\'\nrelease: git reset --hard docs\nEOF\n)"',
        'git add . && git commit -m "$(cat <<\'EOF\'\nfix: git reset --hard docs\nEOF\n)" && git status',
        'gh issue comment 5 --body "$(cat <<\'EOF\'\nwe run gh pr merge 12 next\nEOF\n)"',
        # any other body keeps main's behaviour for Markdown code spans: blanked
        'cat > "$body" <<\'EOF\'\nuse `git reset --hard` to undo\n```\ngit push -f\n```\nEOF',
    ],
)
def test_bash_dispatch_stays_silent_when_the_shell_would_not_run_the_text(tmp_path, command):
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})
    assert r.returncode == 0
    assert "permissionDecision" not in r.stdout


# --------------------------------------------------------------------------- #
# Oversize command: asked about, never scanned, never allowed
#
# Guard cost grows linearly with the command, and a hook killed at the 15 s
# timeout lets the call through. The dispatcher caps what it scans.
# --------------------------------------------------------------------------- #

_CAP = _load_dispatcher("dispatch-bash-pretooluse.py").MAX_SCANNED_COMMAND_CHARS


def _padded(prefix: str, length: int) -> str:
    return prefix + "a" * (length - len(prefix))


def _bash(tmp_path, command: str):
    return _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})


def test_the_scan_cap_sits_between_real_commands_and_the_timeout():
    # Longest real command measured: 25,270 characters. Worst hostile shape: ~7.5 us per
    # character through the dispatcher: ~5 s at 650,000 characters, and 15 s (the timeout) near
    # 2,000,000. The cap keeps a 3x slower machine under the timeout.
    assert 100_000 <= _CAP <= 600_000


# requirement: guard-hooks / A command too large to scan asks first
@pytest.mark.parametrize("length", [_CAP + 1, _CAP * 6])
def test_an_oversize_command_gets_one_ask_naming_its_size_and_the_cap(tmp_path, length):
    r = _bash(tmp_path, _padded("echo ", length))
    assert r.returncode == 0
    assert r.stderr.strip() == ""
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    reason = nested["permissionDecisionReason"]
    assert nested == {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason,
    }
    assert f"{length:,} characters" in reason
    assert f"{_CAP:,}-character" in reason
    assert "NO guard checked" in reason


# requirement: guard-hooks / A command too large to scan asks first
def test_an_oversize_command_runs_no_guard_not_even_the_first(tmp_path):
    # `cd` is blocked (exit 2) and a force-push asked about by their own hooks;
    # past the cap neither runs, and the one ask is the size ask.
    for prefix in ("cd /tmp && ", "git push --force origin x; "):
        r = _bash(tmp_path, _padded(prefix, _CAP + 1))
        assert r.returncode == 0, prefix
        reason = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        assert "NO guard checked" in reason and "force-push" not in reason, prefix


# requirement: guard-hooks / A command too large to scan asks first
def test_a_command_at_or_below_the_cap_is_still_scanned(tmp_path):
    for length in (_CAP - 1, _CAP):
        clean = _bash(tmp_path, _padded("echo ", length))
        assert (clean.returncode, clean.stdout.strip()) == (0, ""), length
        cd = _bash(tmp_path, _padded("cd /tmp && ", length))
        assert cd.returncode == 2 and "block-cd-in-bash.py" in cd.stderr, length
        push = _bash(tmp_path, _padded("git push --force origin x; ", length))
        assert "force-push" in json.loads(push.stdout)["hookSpecificOutput"]["permissionDecisionReason"], length


@pytest.mark.parametrize(
    "stdin_text",
    ["not json {", "[]", '{"tool_input": null}', '{"tool_input": []}', '{"tool_input": {}}',
     '{"tool_input": {"command": 5}}'],
)
def test_input_without_a_command_string_goes_to_the_guards_unchanged(tmp_path, stdin_text):
    # The size check reads only `tool_input.command`; anything else is not its business.
    r = subprocess.run([sys.executable, str(_BASH_DISPATCH)], input=stdin_text, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=str(tmp_path))
    assert (r.returncode, r.stdout.strip()) == (0, "")


def test_the_cap_counts_characters_not_bytes(tmp_path):
    # Multi-byte text at the cap is still scanned: guard cost follows characters.
    command = "echo " + "é" * (_CAP - 5)
    assert len(command.encode("utf-8")) > _CAP
    r = _bash(tmp_path, command)
    assert (r.returncode, r.stdout.strip()) == (0, "")


# requirement: guard-hooks / A command too large to scan asks first
def test_a_three_megabyte_command_answers_well_inside_the_hook_timeout(tmp_path):
    import time

    started = time.perf_counter()
    r = _bash(tmp_path, ";" * 3_000_000)
    assert time.perf_counter() - started < 10.0
    assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"


# --------------------------------------------------------------------------- #
# Repeated git global options: linear time (#526)
#
# The git guards matched `git <global options> <subcommand>` with one regex,
# which walked an option run again from every `git` inside it and tried every
# with-value/bare split of `-c`, `-C` and `--git-dir`. Measured on main 660b001d
# (Linux, Python 3.13), 28 KB through this dispatcher: `-c git` 23 s, `-C git`
# 24 s, `-c a.git` 18 s, `--git-dir git` 16 s, `--git-dir=x` past 40 s, and the
# 125-byte `git -c -c ... -c x` past 40 s. A hook killed at the 15 s timeout
# lets the command through.
# --------------------------------------------------------------------------- #

_OPTION_RUNS = ["-c git ", "-C git ", "-c a.git ", "--git-dir git ", "--git-dir=x ", "-c a=b ",
                "-C dir ", "--git-dir x ", "--no-pager ", "--namespace ns "]


def _timed_bash(tmp_path, command: str) -> tuple[float, subprocess.CompletedProcess]:
    import time

    started = time.perf_counter()
    try:
        r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)}, timeout=30)
    except subprocess.TimeoutExpired:
        pytest.fail(f"the dispatcher ran past 30 s on {command[:40]!r}...")
    return time.perf_counter() - started, r


def _reason(r: subprocess.CompletedProcess) -> str | None:
    if "permissionDecision" not in r.stdout:
        return None
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


# requirement: git-guards / A force-push, hard reset or forced branch delete asks first
@pytest.mark.parametrize("unit", _OPTION_RUNS)
def test_a_long_global_option_run_is_fast_and_keeps_its_verdict(tmp_path, unit):
    run = "git " + unit * (28_000 // len(unit))
    elapsed, r = _timed_bash(tmp_path, run + "status")
    assert elapsed < 5.0, f"{elapsed:.1f}s"
    assert (r.returncode, _reason(r)) == (0, None)
    elapsed, r = _timed_bash(tmp_path, run + "reset --hard")
    assert elapsed < 5.0, f"{elapsed:.1f}s"
    assert r.returncode == 0 and "git reset --hard" in _reason(r)


@pytest.mark.parametrize(
    ("command", "asks"),
    [
        ("git " + "-c " * 40 + "x", False),
        ("git " + "-C " * 40 + "x", False),
        ("git " + "--git-dir " * 30 + "x", False),
        ("git " + "-c " * 40 + "reset --hard", True),
    ],
    ids=["c", "capital-c", "git-dir", "c-then-reset"],
)
def test_options_that_parse_two_ways_are_fast(tmp_path, command, asks):
    # `-c -c` is a `-c` taking `-c` as its value, or two bare flags. The regex
    # tried every split: 6 s for 30 of them on main, about 1.6 times longer
    # for each one more.
    elapsed, r = _timed_bash(tmp_path, command)
    assert elapsed < 5.0, f"{elapsed:.1f}s"
    assert r.returncode == 0
    assert ("git reset --hard" in (_reason(r) or "")) is asks


# --------------------------------------------------------------------------- #
# Wrapped forms: every Bash guard reads what a shell wrapper hands on
#
# A guard reads the command's text outside quotes, so `bash -c "..."` and
# `eval "..."` hid their body from every guard but `ask-destructive-git`, which
# had its own reader. That reader is now `_shell_read.py`, and the dispatcher
# runs each guard (all but `block-cd-in-bash` and `ask-destructive-git`) on each
# wrapper body as well as on the command. Measured before: every wrapped form
# below was allowed while its bare form blocked or asked.
# --------------------------------------------------------------------------- #


def _checkout(tmp_path: Path) -> Path:
    """A cwd inside a git checkout, two levels below its parent, so `../../x`
    lands outside it."""
    repo = tmp_path / "outer" / "repo"
    (repo / "sub").mkdir(parents=True)
    _git(repo, "init", "-q")
    return repo / "sub"


def _decide(command: str, cwd: Path) -> tuple[int, dict, str]:
    r = _run(_BASH_DISPATCH, {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}, cwd=cwd)
    nested = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}
    return r.returncode, nested, r.stderr


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
@pytest.mark.parametrize(
    "command",
    [
        'bash -c "echo hi > ../../outside.txt"',
        'eval "echo hi > ../../outside.txt"',
        "sh -c 'echo hi >> ../../log.txt'",
        "bash -c \"sh -c 'echo hi > ../../outside.txt'\"",
        # the wrapper's own option words are not the body's command word
        "bash -c 'cp a ../../b'",
        "sh -c 'mkdir ../../newdir'",
        "bash -c 'mv a ../../b'",
        "bash -lc 'cp \"$1\" ../../b' _ a",  # `_ a` are the inner $0 and $1
        "pwsh -NoProfile -NonInteractive -Command 'cp a ../../b'",
        "cmd /s /c 'mkdir ../../newdir'",
        "su root -c 'cp a ../../b'",
        # a substitution in an unquoted heredoc body is run
        "cat <<EOF\n$(bash -c 'echo hi > ../../outside.txt')\nEOF",
        "cat <<EOF\n`sh -c 'cp a ../../b'`\nEOF",
    ],
)
def test_a_wrapped_write_outside_the_checkout_asks(tmp_path, command):
    rc, nested, _ = _decide(command, _checkout(tmp_path))
    assert rc == 0
    assert nested.get("permissionDecision") == "ask", command
    assert "writes outside the checkout" in nested["permissionDecisionReason"]
    assert "guard-bash-text.py" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
@pytest.mark.parametrize(
    "command",
    [
        "bash -c 'git commit -m \"x\" -m \"Measured-by: none\"'",
        "eval 'git commit -m x -m \"Measured-by: none\"'",
    ],
)
def test_a_wrapped_measured_by_none_commit_is_blocked(tmp_path, command):
    rc, _, err = _decide(command, tmp_path)
    assert rc == 2, command
    assert "block-dishonest-commit.py" in err


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_multi_line_inline_body_warns(tmp_path):
    """A guard keyed on the command word (`gh pr create`) sees it once the
    wrapper's `-c` is dropped."""
    rc, nested, _ = _decide("bash -c 'gh pr create --body \"a\nb\"'", tmp_path)
    assert rc == 0
    assert "[guard-bash-text] `gh pr create --body`" in nested["additionalContext"]


def test_a_force_push_substituted_in_an_unquoted_heredoc_asks(tmp_path):
    rc, nested, _ = _decide("cat <<EOF\n$(bash -c 'git push -f origin x')\nEOF", tmp_path)
    assert rc == 0
    assert "force-push" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_unresolved_plugin_root_is_blocked(tmp_path):
    """The inner shell expands what the outer one's single quotes kept literal."""
    rc, _, err = _decide("bash -c 'python3 ${CLAUDE_PLUGIN_ROOT}/x.py'", tmp_path)
    assert rc == 2
    assert "guard-bash-text.py" in err


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_recursive_delete_through_a_link_is_blocked(tmp_path, make_dir_alias):
    link = _unsafe_delete_target(tmp_path, make_dir_alias)
    rc, _, err = _decide(f'bash -c "rm -rf {link.as_posix()}"', tmp_path)
    assert rc == 2
    assert "block-unsafe-recursive-delete.py" in err
    assert (tmp_path / "far-side" / "canary.txt").exists()


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_broad_git_add_asks(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "stray.txt").write_text("x", encoding="utf-8")
    rc, nested, _ = _decide('bash -c "git add -A"', repo)
    assert rc == 0
    assert nested.get("permissionDecision") == "ask"
    assert "ask-broad-git-add.py" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
@pytest.mark.parametrize(
    "command",
    [
        'bash -c "git status"',
        'eval "$(ssh-agent)"',
        'bash -c "echo hi > out.txt"',
        'bash -c "cd sub && ls"',  # the wrapper's own shell: the session's cwd does not move
        'bash -c "ls; cd sub"',  # the same, with the cd where a bare command would block it
        "CLAUDE_PLUGIN_ROOT=/opt/p bash -c 'python3 $CLAUDE_PLUGIN_ROOT/x.py'",
        # prose in a quoted heredoc names wrappers; it is data, not a command
        "git commit -F - <<'EOF'\nrun bash -c 'python3 ${CLAUDE_PLUGIN_ROOT}/x.py' and\neval \"echo > ../../x\"\nEOF",
        # ...and in an unquoted one, outside its substitutions (review round 1)
        "gh pr create --title t --body-file - <<EOF\nWe now read bash -c 'git commit -m \"Measured-by: none\"' as a commit.\nEOF",
        "git commit -F - <<EOF\nfeat: read eval 'echo hi > ../../x' bodies\nRef: $(git rev-parse --short HEAD)\nEOF",
        'cat > run.sh <<EOF\nsh -c "echo \\$1 > ../../out.log"\nEOF',
        # an assignment the body names is inherited by the inner shell
        "export CLAUDE_PLUGIN_ROOT=/opt/p; bash -c 'python3 ${CLAUDE_PLUGIN_ROOT}/x.py'",
        "CLAUDE_PLUGIN_ROOT=/opt/p; bash -c 'python3 $CLAUDE_PLUGIN_ROOT/x.py'",
        # a body run in a container or on another host is not the checkout's
        "docker exec web sh -c 'cd /app && echo ok > ../../log.txt'",
        "ssh build-host bash -c 'cp a ../../b'",
        "kubectl exec pod -- sh -c 'mkdir ../../x'",
        # ...also behind a prefix command and its options (review round 2)
        "sudo docker exec web sh -c 'mkdir ../../x'",
        "env FOO=1 ssh build-host bash -c 'cp a ../../b'",
        "sudo -u deploy ssh build-host bash -c 'cp a ../../b'",
        "sudo -E -u deploy docker exec web sh -c 'mkdir ../../x'",
        "env --chdir=/srv ssh build-host bash -c 'cp a ../../b'",
        "timeout 30 docker exec web sh -c 'echo ok > ../../log.txt'",
        "timeout -s KILL 5m ssh build-host bash -c 'cp a ../../b'",
        "nice -n 5 ssh build-host bash -c 'cp a ../../b'",
        "stdbuf -oL ssh build-host bash -c 'cp a ../../b'",
    ],
)
def test_a_harmless_wrapped_command_stays_silent(tmp_path, command):
    rc, nested, err = _decide(command, _checkout(tmp_path))
    assert (rc, nested.get("permissionDecision")) == (0, None), (command, err)


def test_prose_naming_a_link_delete_in_an_unquoted_heredoc_is_not_blocked(tmp_path, make_dir_alias):
    """Review round 1: the body is text, though `link` really is a link."""
    _unsafe_delete_target(tmp_path, make_dir_alias)
    rc, nested, err = _decide("cat > notes.md <<EOF\nCleanup: bash -c 'rm -rf the-link'\nEOF", tmp_path)
    assert (rc, nested.get("permissionDecision")) == (0, None), err
    rc, _, err = _decide("bash -c 'rm -rf the-link'", tmp_path)
    assert rc == 2, "non-vacuity: the wrapped delete itself is blocked"


# review round 2: a runner's name elsewhere in the command does not make it remote
@pytest.mark.parametrize(
    "command",
    [
        "GIT_SSH=/usr/bin/ssh bash -c 'cp a ../../b'",
        "sudo -u docker bash -c 'cp a ../../b'",
        "runuser -u ssh -- bash -c 'cp a ../../b'",
        "env -C oc bash -c 'cp a ../../b'",
        "docker build . && bash -c 'cp a ../../b'",
        # review round 3: a prefix option whose value is not seen is not skipped over
        "sudo --user docker bash -c 'cp a ../../b'",
        "sudo -iu docker bash -c 'cp a ../../b'",
        "sudo -Hu ssh bash -c 'cp a ../../b'",
        "env --chdir oc bash -c 'cp a ../../b'",
        # review round 4: sudo's other value-taking options
        "sudo -D docker bash -c 'cp a ../../b'",
        "sudo -h ssh bash -c 'cp a ../../b'",
        "sudo -p docker bash -c 'cp a ../../b'",
    ],
)
def test_a_runner_name_that_is_not_the_command_word_hides_nothing(tmp_path, command):
    rc, nested, err = _decide(command, _checkout(tmp_path))
    assert nested.get("permissionDecision") == "ask", (command, err)


def test_a_wrapper_past_the_depth_cap_asks_rather_than_passing(tmp_path):
    """Review round 2: four levels down is not read, so the reading is incomplete."""
    inner = "cp a ../../b"
    for _ in range(4):
        inner = "bash -c " + shlex.quote(inner)
    rc, nested, err = _decide(inner, _checkout(tmp_path))
    assert nested.get("permissionDecision") == "ask", err
    assert _shell_read().guard_parts(inner)[1] is False
    shallow = "bash -c " + shlex.quote("bash -c " + shlex.quote("echo ok"))
    assert _shell_read().guard_parts(shallow)[1] is True


def test_a_wrapped_cd_is_left_to_its_own_shell(tmp_path):
    """Non-vacuity partner of the `cd` row above: the bare form blocks."""
    rc, _, err = _decide("cd sub && ls", _checkout(tmp_path))
    assert rc == 2
    assert "block-cd-in-bash.py" in err


def test_a_guard_repeating_one_reason_on_a_part_says_it_once(tmp_path):
    """The command and its wrapper body ask for the same write; one prompt names it once."""
    rc, nested, _ = _decide(
        'echo a > ../../outside.txt && bash -c "echo a > ../../outside.txt"', _checkout(tmp_path)
    )
    assert rc == 0
    assert nested["permissionDecisionReason"].count("writes outside the checkout") == 1


def test_parts_over_the_scan_cap_ask_unread(monkeypatch, capsys):
    """The guards are timed for `MAX_SCANNED_COMMAND_CHARS` of text, so a command
    whose parts would take the total past it has them read by no guard, and
    asks rather than letting that pass."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    command = 'bash -c "echo hi > ../../outside.txt"'
    stdin = json.dumps({"tool_input": {"command": command}})
    parts, unread = mod._part_inputs(stdin)
    assert parts and unread is None, "non-vacuity: the body is a part under the real cap"
    monkeypatch.setattr(mod, "MAX_SCANNED_COMMAND_CHARS", len(command) + 5)
    parts, unread = mod._part_inputs(stdin)
    assert parts == []
    assert "over the" in unread and "dispatch-bash-pretooluse.py" in unread
    rc, nested = _dispatch_inprocess(mod, monkeypatch, command)
    assert rc == 0 and nested["permissionDecision"] == "ask"
    assert "checked the command itself but not all of what" in nested["permissionDecisionReason"]


def test_a_long_wrapped_body_past_the_scan_cap_asks(tmp_path):
    """End to end, the review's shape: a delete hidden ahead of padding."""
    rc, nested, _ = _decide("bash -c 'rm -rf link; " + "x" * 260_000 + "'", tmp_path)
    assert rc == 0
    assert "over the 500,000-character limit" in nested["permissionDecisionReason"]


def test_a_reading_stopped_at_a_cap_asks_and_still_hands_on_what_it_found(monkeypatch):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    monkeypatch.setattr(mod, "_guard_parts", lambda command: (("echo a",), False))
    parts, unread = mod._part_inputs(json.dumps({"tool_input": {"command": "bash -c 'echo a'"}}))
    assert [json.loads(p)["tool_input"]["command"] for p in parts] == ["echo a"]
    assert "longer than the guards read" in unread


@pytest.mark.parametrize(
    "stdin",
    ["{", "[]", '{"tool_input": []}', '{"tool_input": {}}', '{"tool_input": {"command": 3}}',
     '{"tool_input": {"command": ""}}', '{"tool_input": {"command": "ls"}}'],
)
def test_no_parts_for_an_input_with_no_wrapped_command(stdin):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    assert mod._part_inputs(stdin) == ([], None)


def test_each_part_is_handed_on_with_the_rest_of_the_payload():
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    stdin = json.dumps({"tool_input": {"command": "bash -c 'echo hi'", "timeout": 5}, "cwd": "/w"})
    (part,), unread = mod._part_inputs(stdin)
    assert unread is None
    assert json.loads(part) == {"tool_input": {"command": "echo hi", "timeout": 5}, "cwd": "/w"}


def test_a_reading_that_raises_asks_and_still_runs_the_guards_on_the_command(monkeypatch, capsys):
    """The parts reading failing leaves the bodies unchecked, so the call asks;
    the guards still run on the command, and a block there still wins."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def boom(command):
        raise RuntimeError("reading exploded")

    monkeypatch.setattr(mod, "_guard_parts", boom)
    parts, unread = mod._part_inputs(json.dumps({"tool_input": {"command": "bash -c 'echo hi'"}}))
    assert parts == []
    assert "reading those bodies failed (RuntimeError: reading exploded)" in unread
    rc, nested = _dispatch_inprocess(mod, monkeypatch, "bash -c 'echo hi'")
    assert rc == 0 and nested["permissionDecision"] == "ask"
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": "cd /tmp"}})))
    assert mod.main() == 2  # the command itself is still read
    assert "block-cd-in-bash.py" in capsys.readouterr().err


def test_a_destructive_git_reading_that_raises_asks_as_an_unrun_guard(monkeypatch):
    """Fail closed exactly as before the split: the expansion raising inside
    `ask-destructive-git` is an enforcing hook that could not run."""
    import _shell_read

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def boom(command):
        raise RuntimeError("expansion exploded")

    monkeypatch.setattr(_shell_read, "_expand", boom)
    _shell_read.expand.cache_clear()
    try:
        rc, nested = _dispatch_inprocess(mod, monkeypatch, "bash -c 'git push -f origin x'")
    finally:
        _shell_read.expand.cache_clear()
    assert rc == 0
    assert "ENFORCING guard could not run" in nested["permissionDecisionReason"]
    assert "ask-destructive-git.py" in nested["permissionDecisionReason"]


def _dispatch_inprocess(mod, monkeypatch, command: str) -> tuple[int, dict]:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": command}})))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        rc = mod.main()
    out = buf.getvalue().strip()
    return rc, (json.loads(out)["hookSpecificOutput"] if out else {})


def test_a_skippable_hook_stops_reading_parts_when_the_budget_runs_out(monkeypatch):
    """Each run on a part needs room in the budget, like the first: a hook that
    can spend seconds per run is not handed every part on a spent budget."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    runs: dict[str, int] = {}

    class SpentAfterOneSkippableRun:
        """Room until a skippable hook has run once, and none after."""
        def has_room(self, cost):
            return not any(runs.get(h) for h in _skippable(mod))

    def each(filename, texts):
        for _text in texts:
            runs[filename] = runs.get(filename, 0) + 1
            yield lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", lambda hook, texts: each(hook.filename, texts))
    _patch_deadline(monkeypatch, mod, SpentAfterOneSkippableRun)
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool_input": {"command": "bash -c 'echo a' && sh -c 'echo b'"}}
    )))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        assert mod.main() == 0
    # Enforcing hooks read the command and both parts whatever the budget.
    assert runs["guard-bash-text.py"] == 3
    # The first skippable hook read the command, then had no room for a part,
    # and is named among the skipped; the next one had no room at all.
    assert runs["ask-broad-git-add.py"] == 1
    assert "ask-staged-debug-tag.py" not in runs
    assert "ask-broad-git-add.py" in err.getvalue()


def test_a_guard_repeating_one_warning_on_a_part_says_it_once(tmp_path):
    rc, nested, _ = _decide(
        'git commit --allow-empty -m init && bash -c "git commit --allow-empty -m init"', tmp_path
    )
    assert rc == 0
    assert nested["additionalContext"].count("[block-dishonest-commit] `git commit --allow-empty`") == 1


def test_an_enforcing_hook_failing_on_every_part_is_named_once(monkeypatch):
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def each(filename, texts):
        for _text in texts:
            yield lib.HookResult(0, "", "", filename == "guard-bash-text.py")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", lambda hook, texts: each(hook.filename, texts))
    rc, nested = _dispatch_inprocess(mod, monkeypatch, "bash -c 'echo a' && sh -c 'echo b'")
    assert rc == 0
    assert nested["permissionDecisionReason"].count("guard-bash-text.py") == 1


def test_a_skippable_hook_that_read_every_part_is_not_named_skipped(monkeypatch):
    """The per-part room check runs only BEFORE another part, never after the last."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    runs: dict[str, int] = {}

    class SpentAfterOneSkippableRun:
        def has_room(self, cost):
            return not any(runs.get(h) for h in _skippable(mod))

    def each(filename, texts):
        for _text in texts:
            runs[filename] = runs.get(filename, 0) + 1
            yield lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", lambda hook, texts: each(hook.filename, texts))
    _patch_deadline(monkeypatch, mod, SpentAfterOneSkippableRun)
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": "ls"}})))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        assert mod.main() == 0
    assert runs["ask-broad-git-add.py"] == 1
    skipped_line = next(line for line in err.getvalue().splitlines() if "skipped" in line)
    assert "ask-staged-debug-tag.py" in skipped_line
    assert "ask-broad-git-add.py" not in skipped_line


# --- the reading itself: `_shell_read.guard_parts` ---------------------------


def _shell_read():
    if str(_HOOKS_DIR) not in sys.path:
        sys.path.insert(0, str(_HOOKS_DIR))
    import _shell_read as shell

    return shell


@pytest.mark.parametrize(
    "command,parts",
    [
        ("bash -c 'echo a'; bash -c 'echo a'", ("echo a",)),
        ("X=1 sudo bash -c 'echo a'", ("echo a",)),
        ("A=1 B=2 bash -c 'echo $B $A $C'", ("export B=2; export A=1; echo $B $A $C",)),
        ("A=1; export A=2; bash -c 'echo ${A}'", ("export A=2; echo ${A}",)),
        ("bash -c 'echo $A'; A=1", ("echo $A",)),  # assigned after: not inherited
        ("git commit -F - <<'EOF'\nsee bash -c 'x'\nEOF\nbash -c 'echo a'", ("echo a",)),
        ("git commit -F - <<\"EOF\"\nsee bash -c 'x'\nEOF", ()),
        # a quoted delimiter's body is literal, substitutions and all
        ("cat <<'EOF'\n$(bash -c 'echo a') `sh -c 'echo b'`\nEOF", ()),
        ("git commit -F - <<\\EOF\nsee bash -c 'x'\nEOF", ()),
        ("git commit -F - <<EOF\nsee bash -c 'x'\nEOF", ()),
        # an operator inside a body is text: the body still ends at its own line
        ("git commit -F - <<'EOF'\nsee <<'NEVER' here\nEOF\nbash -c 'echo a'", ("echo a",)),
        ("cat <<-'EOF'\n\tsee bash -c 'x'\n\tEOF\nbash -c 'echo a'", ("echo a",)),
        # an unquoted delimiter's body runs its substitutions, and only those
        ("cat <<EOF\nsh -c 'y' $(bash -c 'echo a') sh -c 'z'\nEOF", ("echo a",)),
        ("cat <<EOF\n`bash -c 'echo a'` and \\`sh -c 'z'\\`\nEOF", ("echo a",)),
        ("cat <<EOF\n$(bash -c 'echo a'\nEOF", ("echo a",)),
        ('bash -c "sh -c \'echo a\'"', ("sh -c 'echo a'", "echo a")),
        # option words
        ("bash --norc -x -o pipefail -c 'echo a' zero one", ("echo a",)),
        ("bash -- script.sh arg", ("script.sh arg",)),
        ("bash -- -c 'echo a'", ("-c echo a",)),  # after `--`, `-c` is the script's name
        ("bash --rcfile rc -c 'echo a'", ("echo a",)),
        ("pwsh -ExecutionPolicy Bypass -NoProfile -Command 'echo a'", ("echo a",)),
        ("powershell -c 'echo a'", ("echo a",)),
        ("pwsh -File run.ps1 x", ("run.ps1 x",)),
        ("Invoke-Expression -Command 'echo a'", ("echo a",)),
        ("iex 'echo a'", ("echo a",)),
        ("cmd /d /s /c 'echo a'", ("echo a",)),
        ("su - root -c 'echo a'", ("echo a",)),
        ("su --command='echo a'", ("echo a",)),
        ("su root", ()),
        ("eval 'echo a' 'b'", ("echo a b",)),
        # a remote runner's body is not local
        ("docker run img sh -c 'echo a'; bash -c 'echo b'", ("echo b",)),
        ("ssh host \"sh -c 'bash -c echo'\"", ()),
    ],
)
def test_the_parts_a_wrapper_hands_on(command, parts):
    assert _shell_read().guard_parts(command) == (parts, True)


def test_an_encoded_powershell_body_is_read_decoded():
    import base64

    encoded = base64.b64encode("cp a ../b".encode("utf-16-le")).decode()
    assert _shell_read().guard_parts(f"pwsh -NoProfile -EncodedCommand {encoded}") == (("cp a ../b",), True)


def test_the_parts_stop_at_the_appended_text_cap(monkeypatch):
    """A nested body that takes the appended text past the cap is not read."""
    shell = _shell_read()
    command = 'bash -c "sh -c \'echo a\'"'
    # Room for the first body (14 characters) and not the second.
    monkeypatch.setattr(shell, "_EXPAND_SLACK", 15 - len(command))
    shell.guard_parts.cache_clear()
    try:
        assert shell.guard_parts(command) == (("sh -c 'echo a'",), False)
    finally:
        shell.guard_parts.cache_clear()


def test_the_parts_stop_at_the_work_cap(monkeypatch):
    shell = _shell_read()
    monkeypatch.setattr(shell, "_WORK_FACTOR", 0)
    shell.guard_parts.cache_clear()
    try:
        assert shell.guard_parts("bash -c 'echo a'") == ((), False)
    finally:
        shell.guard_parts.cache_clear()


# --------------------------------------------------------------------------- #
# One loop for both dispatchers (`_dispatch_lib.run_dispatch`), and what each
# guard declares about itself
# --------------------------------------------------------------------------- #


def _drop_declarations(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    kept = [line for line in text.splitlines(keepends=True) if not line.startswith("HOOK_")]
    assert len(kept) < len(text.splitlines()), f"{path.name} declared nothing to drop"
    path.write_text("".join(kept), encoding="utf-8")


def test_an_undeclared_guard_runs_as_enforcing_and_says_so(tmp_path):
    """A guard with no declaration is never skipped and never multiplied across
    wrapper parts, and the agent is told which guard is undeclared."""
    hooks_dir = _hooks_copy(tmp_path)
    _drop_declarations(hooks_dir / "warn-heredoc-escape-mangling.py")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    context = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "warn-heredoc-escape-mangling.py does not declare itself correctly" in context
    assert "HOOK_CLASS is missing" in context
    reason = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    assert "warn-heredoc-escape-mangling.py" in reason and "not on each wrapped part" in reason


def test_an_undeclared_guard_that_fails_to_load_asks(tmp_path):
    """Nothing to read its class from, so it is enforcing, and its failure asks."""
    hooks_dir = _hooks_copy(tmp_path)
    (hooks_dir / "warn-heredoc-escape-mangling.py").write_text("this is ) not ( valid\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "warn-heredoc-escape-mangling.py" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A guard that could not run asks first
@pytest.mark.parametrize(
    "dispatcher, guard, payload",
    [
        ("dispatch-bash-pretooluse.py", "block-unsafe-recursive-delete.py", {"tool_input": {"command": "ls"}}),
        ("dispatch-edit-write-pretooluse.py", "block-worktree-path-escape.py",
         {"tool_input": {"file_path": "notes.md", "content": "x\n"}}),
    ],
)
def test_a_blocking_guard_that_fails_to_load_asks_naming_it(tmp_path, dispatcher, guard, payload):
    """End to end, from a real broken file: its declarations stay readable, so it
    is classed as the enforcing guard it is."""
    hooks_dir = _hooks_copy(tmp_path)
    source = (hooks_dir / guard).read_text(encoding="utf-8")
    (hooks_dir / guard).write_text(source + "\nthis is ) not ( valid python\n", encoding="utf-8")
    r = _run_copy(hooks_dir, dispatcher, {**payload, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "ENFORCING guard could not run" in nested["permissionDecisionReason"]
    assert guard in nested["permissionDecisionReason"]


# requirement: guard-hooks / A guard that could not run asks first
def test_a_best_effort_guard_that_fails_to_load_does_not_ask(tmp_path):
    hooks_dir = _hooks_copy(tmp_path)
    source = (hooks_dir / "ask-broad-git-add.py").read_text(encoding="utf-8")
    (hooks_dir / "ask-broad-git-add.py").write_text(source + "\nthis is ) not ( valid\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert "permissionDecision" not in nested
    assert "failed to load ask-broad-git-add.py" in nested["additionalContext"]


# requirement: guard-hooks / A warning guard that could not run is reported
def test_a_warning_guard_that_fails_to_load_is_reported_on_a_file_edit(tmp_path):
    hooks_dir = _hooks_copy(tmp_path)
    source = (hooks_dir / "warn-comment-dates.py").read_text(encoding="utf-8")
    (hooks_dir / "warn-comment-dates.py").write_text(source + "\nthis is ) not ( valid\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-edit-write-pretooluse.py",
                  {"tool_input": {"file_path": "notes.md", "content": "x\n"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert "permissionDecision" not in nested
    assert "failed to load warn-comment-dates.py" in nested["additionalContext"]


def _context_json(text: str) -> str:
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}})


# requirement: guard-hooks / Every guard warning reaches the agent
def test_a_bash_guards_stdout_warning_reaches_the_agent(monkeypatch):
    """The Bash dispatcher used to read only a guard's stderr and its ask; a
    warning a guard printed as `additionalContext` was dropped there."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def fake(filename, stdin_text):
        if filename == "warn-stacked-pr-merge.py":
            return lib.HookResult(0, _context_json("planted stdout warning"), "")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, nested = _dispatch_inprocess(mod, monkeypatch, "ls")
    assert rc == 0
    assert "planted stdout warning" in nested["additionalContext"]


def _edit_block_after(monkeypatch, mod, fake, deadline=None) -> tuple[int, str]:
    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    if deadline is not None:
        _patch_deadline(monkeypatch, mod, deadline)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"file_path": "x.md"}})))
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(err):
        rc = mod.main()
    assert out.getvalue() == "", "a blocked call prints no JSON"
    return rc, err.getvalue()


# requirement: guard-hooks / A block carries the earlier warnings and skips
@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_block_carries_the_earlier_warnings(monkeypatch, dispatcher):
    """An earlier guard's warning, from either channel, rides ahead of the
    block's reason; the reason itself is kept whole."""
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _context_json("planted context"), "planted warning\n")
        if filename == last:
            return lib.HookResult(2, "", "planted block\n")
        return lib.HookResult(0, "", "")

    rc, err = _edit_block_after(monkeypatch, mod, fake)
    assert rc == 2
    assert err.index("planted warning") < err.index("planted context") < err.index("planted block")
    assert "[non-blocking warning from an earlier hook this same call]\nplanted context" in err


# requirement: guard-hooks / A block carries the earlier warnings and skips
def test_a_block_names_the_guard_skipped_for_time(monkeypatch):
    """On Edit/Write the blocking guard runs last, after the date warning the
    budget may have skipped; the block's message says it was skipped."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")

    def fake(filename, stdin_text):
        if filename == "block-worktree-path-escape.py":
            return lib.HookResult(2, "", "planted block\n")
        return lib.HookResult(0, "", "")

    rc, err = _edit_block_after(monkeypatch, mod, fake, deadline=_ExpiredDeadline)
    assert rc == 2
    skip = err.index("so they were skipped: warn-comment-dates.py")
    assert skip < err.index("planted block")
    assert "advisory or best-effort" not in err, "no best-effort guard was skipped"


def test_the_skip_notice_says_best_effort_only_when_one_was_skipped(monkeypatch, capsys):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    _patch_deadline(monkeypatch, mod, _ExpiredDeadline)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": "ls"}})))
    assert mod.main() == 0
    err = capsys.readouterr().err
    assert "these advisory or best-effort hooks, so they were skipped: ask-broad-git-add.py" in err
    assert "only warnings and best-effort checks were lost" in err


def test_main_sets_guard_not_run_from_the_loop(monkeypatch):
    """The Copilot adapter reads the flag after `main()`; it follows the loop's
    second return value and is reset on the next call."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    monkeypatch.setattr(mod, "run_dispatch", lambda *a, **k: (0, True))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert mod.main() == 0 and mod.GUARD_NOT_RUN is True
    monkeypatch.setattr(mod, "run_dispatch", lambda *a, **k: (2, False))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert mod.main() == 2 and mod.GUARD_NOT_RUN is False


def _main_output(monkeypatch, mod, tool_input: dict) -> tuple[int, str, str]:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": tool_input})))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main()
    return rc, out.getvalue(), err.getvalue()


def _ask_json(reason: str) -> str:
    return json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason,
    }})


# requirement: guard-hooks / A guard that could not run asks first
def test_a_misdeclared_blocking_guard_runs_once_asks_and_raises_the_flag(monkeypatch):
    """A blocking guard that loads but declares itself wrongly runs on the
    command only, so a wrapped body goes unchecked by it: the call asks, and the
    Copilot adapter's flag goes up."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    guard = "block-unsafe-recursive-delete.py"
    real_load = lib.load_declared_hook
    runs: list[int] = []

    def load(filename):
        hook = real_load(filename)
        if filename == guard:
            return hook._replace(declaration=lib.UNDECLARED, problems=["HOOK_CLASS is missing"])
        return hook

    real_each = lib.run_loaded_hook_each

    def each(hook, texts):
        if hook.filename == guard:
            runs.append(len(texts))
        return real_each(hook, texts)

    _patch_loop(monkeypatch, mod, "load_declared_hook", load)
    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", each)
    _patch_deadline(monkeypatch, mod, _ExpiredDeadline)
    rc, out, _ = _main_output(monkeypatch, mod, {"command": "bash -c 'ls'"})
    assert rc == 0
    assert runs == [1], "never skipped for time, and run on the command only"
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert guard in nested["permissionDecisionReason"]
    assert "not on each wrapped part" in nested["permissionDecisionReason"]
    assert mod.GUARD_NOT_RUN is True


def test_an_ask_matching_the_guards_own_warning_still_asks(monkeypatch):
    """Repeats are dropped per channel: an ask whose reason is also the guard's
    stderr text is not taken for a repeat of that warning."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    first = mod._HOOK_FILES[0]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _ask_json("planted same text"), "planted same text\n")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, _ = _main_output(monkeypatch, mod, {"file_path": "x.md"})
    assert rc == 0
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "planted same text" in nested["permissionDecisionReason"]


@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_flooded_call_fits_the_cap_and_keeps_the_ask_whole(monkeypatch, dispatcher):
    """Through the shared loop: the printed answer fits Claude Code's hook output
    limit, the ask reason survives whole, and the warnings are what shrink."""
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _context_json("c" * 30_000), "w" * 30_000 + "\n")
        if filename == last:
            return lib.HookResult(0, _ask_json("planted ask reason"), "")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, _ = _main_output(monkeypatch, mod, {"command": "ls", "file_path": "x.md"})
    assert rc == 0
    assert len(out.rstrip("\n")) <= lib.HOOK_OUTPUT_CHAR_LIMIT
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "planted ask reason" in nested["permissionDecisionReason"]
    assert 0 < len(nested["additionalContext"]) < 60_000


@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_flooded_block_fits_the_cap_and_keeps_its_reason(monkeypatch, dispatcher):
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _context_json("c" * 30_000), "w" * 30_000 + "\n")
        if filename == last:
            return lib.HookResult(2, "", "planted block reason\n")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, err = _main_output(monkeypatch, mod, {"command": "ls", "file_path": "x.md"})
    assert rc == 2 and out == ""
    assert len(err) <= lib.HOOK_OUTPUT_CHAR_LIMIT
    assert "planted block reason" in err
