"""The guard firing log: what it records, what it leaves out, and that it changes no decision."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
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
