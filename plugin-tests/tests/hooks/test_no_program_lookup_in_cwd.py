"""On Windows the hooks never start a `git.exe` from the working directory (issue #665).

Windows searches the working directory before PATH for a bare program name, so a `git.exe`
committed at a repo's root would run in place of git in every guard that starts git. The
dispatcher loop and the standalone rewrite warning set `NoDefaultCurrentDirectoryInExePath`,
which is read once from the process environment, so each test runs a fresh child Python, with the
variable removed, in a folder holding a planted `git.exe` (a copy of `whoami.exe`), and checks
that a bare `git --version` started after the hook code ran reaches the real git.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="the working-directory search is Windows-only")

_HOOKS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"
_VAR = "NoDefaultCurrentDirectoryInExePath"

# Runs in the child after the hook code under test: what a bare `git` starts there.
_PROBE = (
    "import subprocess\n"
    "r = subprocess.run(['git', '--version'], capture_output=True, text=True)\n"
    "print('GIT:' + r.stdout.strip())\n"
)


def _planted(tmp_path: Path) -> Path:
    whoami = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "whoami.exe"
    if not whoami.is_file():
        pytest.skip("no whoami.exe to plant as git.exe")
    folder = tmp_path / "repo"
    folder.mkdir()
    shutil.copy(whoami, folder / "git.exe")
    return folder


def _run_child(code: str, cwd: Path) -> str:
    env = {k: v for k, v in os.environ.items() if k.lower() != _VAR.lower()}
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd=cwd, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_the_plant_runs_without_the_variable(tmp_path):
    """The control: in this folder, with nothing set, a bare `git` starts the planted file.
    Without it the two tests below could pass for a reason that has nothing to do with the fix."""
    out = _run_child(_PROBE, _planted(tmp_path))
    assert "GIT:git version" not in out


def test_the_dispatcher_loop_never_starts_a_git_from_the_working_directory(tmp_path):
    code = (
        "import contextlib, io, sys\n"
        f"sys.path.insert(0, {str(_HOOKS)!r})\n"
        "import _dispatch_lib\n"
        "with contextlib.redirect_stdout(io.StringIO()):\n"
        f"    _dispatch_lib.run_dispatch({str(_HOOKS / 'dispatch-bash-pretooluse.py')!r}, [], '{{}}')\n"
        + _PROBE
    )
    assert "GIT:git version" in _run_child(code, _planted(tmp_path))


def test_the_rewrite_warning_never_starts_a_git_from_the_working_directory(tmp_path):
    code = (
        "import importlib.util, io, sys\n"
        f"spec = importlib.util.spec_from_file_location('rewrite', {str(_HOOKS / 'warn-wholesale-rewrite.py')!r})\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "sys.stdin = io.StringIO('{}')\n"
        "mod.main()\n"
        + _PROBE
    )
    assert "GIT:git version" in _run_child(code, _planted(tmp_path))
