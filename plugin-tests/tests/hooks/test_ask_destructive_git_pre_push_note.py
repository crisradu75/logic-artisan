"""Tests for `ask-destructive-git.py`: the note a push gets in a clone with no `pre-push` hook.

The plugin's `pre-push` hook is the only thing that refuses a direct push to the default
branch or a tag rewrite, and a plugin cannot install it. A clone without one is told so
on each push, as a note to the agent and never as a prompt. Helpers are in
`ask_destructive_git_harness.py`.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ask_destructive_git_harness import hook  # noqa: F401

_PLUGIN_HOOK = Path(hook.__file__).resolve().parent / "git" / "pre-push"


def _clone(path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(path)], check=True, capture_output=True)
    return path


def _run(command: str, cwd: Path, monkeypatch, capsys) -> tuple[str, str]:
    monkeypatch.delenv("ALLOW_DESTRUCTIVE_GIT", raising=False)
    payload = {"tool_input": {"command": command}, "cwd": str(cwd)}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    captured = capsys.readouterr()
    return captured.out.strip(), captured.err


# requirement: git-guards / A push from a clone with no pre-push hook is noted
@pytest.mark.parametrize("command", ["git push", "git push origin feature/x", "git status && git push -u origin f"])
def test_a_push_from_a_clone_with_no_pre_push_hook_is_noted_without_a_prompt(
    command, tmp_path, monkeypatch, capsys
):
    out, err = _run(command, _clone(tmp_path), monkeypatch, capsys)
    assert out == "", "a note is never a prompt"
    assert hook.PRE_PUSH_MISSING_NOTE in err
    assert err.count("no `pre-push` hook git would run") == 1


# requirement: git-guards / A push from a clone with no pre-push hook is noted
def test_the_note_rides_beside_a_prompt_and_does_not_change_it(tmp_path, monkeypatch, capsys):
    out, err = _run("git push origin feature/x --force", _clone(tmp_path), monkeypatch, capsys)
    reason = json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"]
    assert "force-push" in reason and "pre-push" not in reason
    assert hook.PRE_PUSH_MISSING_NOTE in err


# requirement: git-guards / A push from a clone with no pre-push hook is noted
@pytest.mark.parametrize("content", ["plugin", "#!/bin/sh\nexit 0\n"])
def test_a_clone_with_a_pre_push_hook_gets_no_note(content, tmp_path, monkeypatch, capsys):
    """The plugin's hook, or the repo's own: either way one is there."""
    repo = _clone(tmp_path)
    text = _PLUGIN_HOOK.read_text(encoding="utf-8") if content == "plugin" else content
    (repo / ".git" / "hooks").mkdir(exist_ok=True)
    installed = repo / ".git" / "hooks" / "pre-push"
    installed.write_text(text, encoding="utf-8")
    installed.chmod(0o755)
    assert _run("git push origin feature/x", repo, monkeypatch, capsys) == ("", "")


# requirement: git-guards / A push from a clone with no pre-push hook is noted
@pytest.mark.skipif(os.name == "nt", reason="git on Windows runs a hook whatever its mode")
def test_a_hook_git_would_not_run_is_noted(tmp_path, monkeypatch, capsys):
    """Copied without `chmod +x`, or a link to nothing: git on POSIX skips both."""
    repo = _clone(tmp_path)
    installed = repo / ".git" / "hooks" / "pre-push"
    installed.parent.mkdir(exist_ok=True)
    installed.write_text(_PLUGIN_HOOK.read_text(encoding="utf-8"), encoding="utf-8")
    installed.chmod(0o644)
    assert hook.PRE_PUSH_MISSING_NOTE in _run("git push", repo, monkeypatch, capsys)[1]
    installed.unlink()
    installed.symlink_to(repo / "nowhere")
    assert hook.PRE_PUSH_MISSING_NOTE in _run("git push", repo, monkeypatch, capsys)[1]


# requirement: git-guards / A push from a clone with no pre-push hook is noted
def test_the_hook_is_found_from_a_subdirectory_and_a_linked_worktree(tmp_path, monkeypatch, capsys):
    repo = _clone(tmp_path / "main")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "init"], check=True, capture_output=True)
    subprocess.run([*git, "worktree", "add", "-q", str(tmp_path / "wt")], check=True, capture_output=True)
    (repo / "sub").mkdir()
    for where in (repo / "sub", tmp_path / "wt"):
        assert hook.PRE_PUSH_MISSING_NOTE in _run("git push", where, monkeypatch, capsys)[1], where
    installed = repo / ".git" / "hooks" / "pre-push"
    installed.parent.mkdir(exist_ok=True)
    installed.write_text("#!/bin/sh\n", encoding="utf-8")
    installed.chmod(0o755)
    for where in (repo / "sub", tmp_path / "wt"):
        assert _run("git push", where, monkeypatch, capsys) == ("", ""), where


# requirement: git-guards / A push from a clone with no pre-push hook is noted
def test_a_hooks_path_set_in_config_is_where_the_hook_is_looked_for(tmp_path, monkeypatch, capsys):
    repo = _clone(tmp_path)
    (repo / "shared-hooks").mkdir()
    subprocess.run(["git", "-C", str(repo), "config", "core.hooksPath", "shared-hooks"], check=True)
    assert hook.PRE_PUSH_MISSING_NOTE in _run("git push", repo, monkeypatch, capsys)[1]
    (repo / "shared-hooks" / "pre-push").write_text("#!/bin/sh\n", encoding="utf-8")
    (repo / "shared-hooks" / "pre-push").chmod(0o755)
    assert _run("git push", repo, monkeypatch, capsys) == ("", "")


@pytest.mark.parametrize("command", ["git status", "git fetch origin", "git commit -m push", 'echo "git push"'])
def test_a_command_that_does_not_push_gets_no_note(command, tmp_path, monkeypatch, capsys):
    """Non-vacuity partner: the note is about a push, not about the clone."""
    assert _run(command, _clone(tmp_path), monkeypatch, capsys) == ("", "")


def test_a_push_outside_any_repository_gets_no_note(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert _run("git push", tmp_path, monkeypatch, capsys) == ("", "")


def test_a_git_that_does_not_answer_gets_no_note(tmp_path, monkeypatch, capsys):
    import _destructive_git_probes as gitprobes

    monkeypatch.setattr(gitprobes, "_run_git", lambda *args, **kwargs: None)
    assert _run("git push", _clone(tmp_path), monkeypatch, capsys) == ("", "")


def test_a_note_that_cannot_be_worked_out_is_dropped(tmp_path, monkeypatch, capsys):
    def boom(*_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(hook, "_pre_push_missing", boom)
    assert _run("git push", _clone(tmp_path), monkeypatch, capsys) == ("", "")


def test_the_broad_override_silences_the_note_too(tmp_path, monkeypatch, capsys):
    repo = _clone(tmp_path)
    payload = {"tool_input": {"command": "git push origin feature/x"}, "cwd": str(repo)}
    monkeypatch.setenv("ALLOW_DESTRUCTIVE_GIT", "1")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")
