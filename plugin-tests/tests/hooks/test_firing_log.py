"""The guard firing log: what it records, what it leaves out, and that it changes no decision."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

_HOOKS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"
_LINE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ [a-z][a-z-]*")
_SECRET = "firing-log-canary-text"


def _bash(command: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}}


# name -> (script, payload, rules that must be logged)
_CASES = {
    "a bash ask": ("dispatch-bash-pretooluse.py", _bash(f"git push --force origin {_SECRET}"),
                   ["ask-destructive-git"]),
    "a bash warning": ("dispatch-bash-pretooluse.py", _bash(f'git commit -m "{_SECRET}\nsecond line"'),
                       ["guard-bash-text"]),
    "a write warning": ("dispatch-edit-write-pretooluse.py",
                        {"tool_name": "Write", "tool_input": {
                            "file_path": f"{_SECRET}.py", "content": f"# 2026-01-02 {_SECRET}\n"}},
                        ["warn-comment-dates"]),
    "an agent warning": ("warn-agent-dispatch.py",
                         {"tool_name": "Agent", "tool_input": {"prompt": _SECRET}},
                         ["warn-agent-dispatch"]),
    "a reply warning": ("warn-agent-reply-format.py",
                        {"tool_name": "Agent",
                         "tool_input": {"subagent_type": "doc-sweeper", "prompt": _SECRET},
                         "tool_response": {"status": "completed", "content": _SECRET}},
                        ["warn-agent-reply-format"]),
}


def _run(script: str, payload: dict, project: Path | None, hooks: Path = _HOOKS):
    env = {**os.environ}
    env.pop("CLAUDE_PROJECT_DIR", None)
    if project is not None:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    done = subprocess.run(
        [sys.executable, str(hooks / script)],
        input=json.dumps({**payload, "cwd": str(project or hooks)}),
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
        cwd=str(project) if project else None,
    )
    return done.returncode, done.stdout


def _project(root: Path) -> Path:
    (root / "cla.io").mkdir(parents=True)
    return root


def _logged(project: Path) -> list[str]:
    log = project / "cla.io" / "guard-log" / "firings.log"
    return log.read_text(encoding="utf-8").splitlines() if log.is_file() else []


# requirement: guard-warnings / An ask or a warning is counted locally
@pytest.mark.parametrize("case", sorted(_CASES))
def test_a_firing_is_logged_as_time_and_rule_only(case: str, tmp_path: Path) -> None:
    script, payload, rules = _CASES[case]
    project = _project(tmp_path)
    code, out = _run(script, payload, project)
    assert code == 0 and out.strip(), "the case no longer fires, so it tests nothing"
    lines = _logged(project)
    assert all(_LINE.fullmatch(line) for line in lines), lines
    assert [line.split()[1] for line in lines] == rules
    assert _SECRET not in "\n".join(lines)


# requirement: guard-warnings / An ask or a warning is counted locally
def test_a_second_firing_is_appended(tmp_path: Path) -> None:
    script, payload, rules = _CASES["a bash ask"]
    project = _project(tmp_path)
    _run(script, payload, project)
    _run(script, payload, project)
    assert [line.split()[1] for line in _logged(project)] == rules * 2


# requirement: guard-warnings / An ask or a warning is counted locally
def test_a_call_no_guard_comments_on_writes_nothing(tmp_path: Path) -> None:
    project = _project(tmp_path)
    assert _run("dispatch-bash-pretooluse.py", _bash("echo hi"), project) == (0, "")
    assert not (project / "cla.io" / "guard-log").exists()


# requirement: guard-warnings / The firing log stays out of git
def test_git_does_not_see_the_log(tmp_path: Path) -> None:
    project = _project(tmp_path)
    subprocess.run(["git", "init", "-q", str(project)], check=True, capture_output=True)
    _run(*_CASES["an agent warning"][:2], project)
    assert _logged(project)
    status = subprocess.run(
        ["git", "-C", str(project), "status", "--porcelain", "--untracked-files=all"],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout
    assert status == ""


# requirement: guard-warnings / The firing log stays out of git
def test_a_repo_without_cla_io_gets_no_folder(tmp_path: Path) -> None:
    _run(*_CASES["an agent warning"][:2], tmp_path)
    assert not (tmp_path / "cla.io").exists()


def _folder_is_a_file(project: Path) -> None:
    (project / "cla.io" / "guard-log").write_text("in the way", encoding="utf-8")


def _ignore_is_a_folder(project: Path) -> None:
    (project / "cla.io" / "guard-log" / ".gitignore").mkdir(parents=True)


def _log_is_a_folder(project: Path) -> None:
    (project / "cla.io" / "guard-log" / "firings.log").mkdir(parents=True)


# requirement: guard-warnings / A logging failure changes no decision
@pytest.mark.parametrize("sabotage", [_folder_is_a_file, _ignore_is_a_folder, _log_is_a_folder])
@pytest.mark.parametrize("case", sorted(_CASES))
def test_a_log_that_cannot_be_written_leaves_the_answer_as_it_was(case, sabotage, tmp_path: Path) -> None:
    script, payload, _ = _CASES[case]
    healthy = _run(script, payload, _project(tmp_path / "p"))
    shutil.rmtree(tmp_path / "p")
    broken = _project(tmp_path / "p")
    sabotage(broken)
    assert _run(script, payload, broken) == healthy
    assert healthy[1].strip()


# requirement: guard-warnings / A logging failure changes no decision
@pytest.mark.parametrize("damage", ["missing", "unloadable"])
@pytest.mark.parametrize("case", sorted(_CASES))
def test_a_logger_that_cannot_load_leaves_the_answer_as_it_was(case, damage, tmp_path: Path) -> None:
    script, payload, _ = _CASES[case]
    project = _project(tmp_path / "p")
    healthy = _run(script, payload, project)
    hooks = tmp_path / "hooks"
    shutil.copytree(_HOOKS, hooks, ignore=shutil.ignore_patterns("__pycache__"))
    if damage == "missing":
        (hooks / "_firing_log.py").unlink()
    else:
        (hooks / "_firing_log.py").write_text("def (:\n", encoding="utf-8")
    assert _run(script, payload, project, hooks=hooks) == healthy


# requirement: guard-warnings / A logging failure changes no decision
def test_a_block_stays_a_block_when_the_log_cannot_be_written(tmp_path: Path) -> None:
    project = _project(tmp_path)
    _folder_is_a_file(project)
    code, _ = _run("dispatch-bash-pretooluse.py",
                   _bash('git commit -m "x\n\nMeasured-by: none"'), project)
    assert code == 2


# Makes the log's `makedirs` hang, as a stalled network drive would.
_STALL = """\
import os, time
_real = os.makedirs
def _slow(path, *args, **kwargs):
    if str(path).endswith("guard-log"):
        time.sleep(60)
    return _real(path, *args, **kwargs)
os.makedirs = _slow
"""


# requirement: guard-warnings / A logging failure changes no decision
@pytest.mark.parametrize("case", sorted(_CASES))
def test_a_write_that_stalls_is_given_up_on(case, tmp_path: Path, monkeypatch) -> None:
    script, payload, _ = _CASES[case]
    project = _project(tmp_path / "p")
    healthy = _run(script, payload, project)
    shutil.rmtree(project / "cla.io" / "guard-log")
    (tmp_path / "stall").mkdir()
    (tmp_path / "stall" / "sitecustomize.py").write_text(_STALL, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "stall"))
    started = time.monotonic()
    assert _run(script, payload, project) == healthy
    assert time.monotonic() - started < 30, "the hook waited for the stalled write"
    assert not _logged(project), "the write did not stall, so this tests nothing"


def _logger():
    spec = importlib.util.spec_from_file_location("_firing_log_under_test", _HOOKS / "_firing_log.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# requirement: guard-warnings / A logging failure changes no decision
def test_the_answer_is_flushed_before_the_write_starts(monkeypatch) -> None:
    logger = _logger()
    order: list[str] = []

    class Stream:
        def flush(self) -> None:
            order.append("flush")

    monkeypatch.setattr(sys, "stdout", Stream())
    monkeypatch.setattr(sys, "stderr", Stream())
    monkeypatch.setattr(logger, "_append", lambda hook_file: order.append("write"))
    logger.log_firing("some-hook.py")
    assert order == ["flush", "flush", "write"]


# requirement: guard-warnings / A logging failure changes no decision
@pytest.mark.parametrize("name", [".gitignore", "firings.log"])
def test_a_link_at_either_file_is_not_written_through(name, tmp_path: Path, monkeypatch) -> None:
    """`islink` is faked so this runs where creating a real link needs privileges."""
    logger = _logger()
    folder = _project(tmp_path) / "cla.io" / "guard-log"
    folder.mkdir()
    (folder / name).write_bytes(b"")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(logger.os.path, "islink", lambda path: os.path.basename(path) == name)
    logger.log_firing("some-hook.py")
    assert [(p.name, p.read_bytes()) for p in folder.iterdir()] == [(name, b"")]


# requirement: guard-warnings / A logging failure changes no decision
@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes on this platform")
@pytest.mark.parametrize("name", [".gitignore", "firings.log"])
def test_a_pipe_at_either_file_does_not_hold_the_hook(name, tmp_path: Path) -> None:
    script, payload, _ = _CASES["a bash ask"]
    project = _project(tmp_path / "p")
    healthy = _run(script, payload, project)
    shutil.rmtree(project / "cla.io" / "guard-log")
    (project / "cla.io" / "guard-log").mkdir()
    os.mkfifo(project / "cla.io" / "guard-log" / name)
    assert _run(script, payload, project) == healthy


# requirement: guard-warnings / A logging failure changes no decision
@pytest.mark.parametrize("linked", ["cla.io", "guard-log"])
def test_a_linked_folder_is_not_written_through(linked, tmp_path: Path, monkeypatch, make_dir_alias) -> None:
    """A link at `cla.io` or `guard-log` would send the log wherever it points."""
    logger = _logger()
    elsewhere = tmp_path / "elsewhere"
    project = tmp_path / "p"
    project.mkdir()
    if linked == "cla.io":
        (elsewhere / "guard-log").mkdir(parents=True)
        make_dir_alias(project / "cla.io", elsewhere)
    else:
        elsewhere.mkdir()
        (project / "cla.io").mkdir()
        make_dir_alias(project / "cla.io" / "guard-log", elsewhere)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    logger._append("some-hook.py")
    assert [p.name for p in elsewhere.rglob("*") if p.is_file()] == []


# requirement: guard-warnings / A logging failure changes no decision
def test_a_log_past_its_cap_is_set_aside_and_a_new_one_started(tmp_path: Path, monkeypatch) -> None:
    logger = _logger()
    folder = _project(tmp_path) / "cla.io" / "guard-log"
    folder.mkdir()
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(logger, "_MAX_LOG_BYTES", 60)
    for _ in range(4):  # 31 bytes a line: the third write finds the log past the cap
        logger._append("some-hook.py")
    older = (folder / "firings.log.1").read_text(encoding="utf-8").splitlines()
    newer = (folder / "firings.log").read_text(encoding="utf-8").splitlines()
    assert (len(older), len(newer)) == (2, 2)
    assert all(_LINE.fullmatch(line) for line in older + newer)
    for _ in range(4):  # a second rollover replaces the first: never more than two files
        logger._append("some-hook.py")
    assert sorted(p.name for p in folder.iterdir()) == [".gitignore", "firings.log", "firings.log.1"]
