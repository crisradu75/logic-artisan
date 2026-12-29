"""Tests for the two PreToolUse dispatchers: block, warn and allow cases per dispatcher, a broken or missing hook, the shared budget, and how asks and errors escalate. One of the files split from `test_dispatch.py`; helpers are in `dispatch_harness.py`."""

from __future__ import annotations
from dispatch_harness import _BASH_DISPATCH, _ExpiredDeadline, _HOOKS_DIR, _declared, _fake_runs, _git, _hooks_copy, _load_dispatcher, _loop_globals, _patch_deadline, _patch_loop, _run, _run_copy, _unsafe_delete_target  # noqa: F401
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
import pytest
from time_budget import budget


_EDIT_WRITE_DISPATCH = _HOOKS_DIR / "dispatch-edit-write-pretooluse.py"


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


def _advisory(mod) -> set[str]:
    return _declared(mod, lambda d: d.hook_class == "warn")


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
    assert time.perf_counter() - started < budget(8.0, ceiling=14.0)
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
