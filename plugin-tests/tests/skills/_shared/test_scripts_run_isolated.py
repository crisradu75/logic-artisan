"""The shared scripts start under `python -I` from an installed copy, and write no bytecode there.

pytest puts `_shared/scripts` on `sys.path`, so an in-process test cannot see a script that
forgets to put its own folder there, or one that leaves bytecode writing on. This runs a copy of
the folder in a child `python -I`, which drops the script's folder from the path and ignores
PYTHONDONTWRITEBYTECODE, as a consuming repo's run does.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills" / "_shared" / "scripts"


@pytest.mark.parametrize("script", ["chain_check.py", "check_spec_proof.py", "git_state.py", "pr_checks.py", "ship_check.py"])
def test_a_script_imports_its_siblings_under_isolation_and_writes_no_bytecode(tmp_path, script):
    copy = tmp_path / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__"))
    r = subprocess.run(
        [sys.executable, "-I", str(copy / script), "--help"], cwd=tmp_path,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (copy / "__pycache__").exists(), "importing a sibling wrote bytecode into the plugin"
