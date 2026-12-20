"""probe_state._run resolves the executable with `_proc.find_program` (issue #407, #665).

Monkeypatched, so it passes on every platform: the Windows bug is that a bare
`openspec` cannot launch an npm `.cmd` shim, and `find_program` is what applies PATHEXT
without searching the working directory.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

import probe_state

SHIM = r"C:\Users\someone\AppData\Roaming\npm\openspec.CMD"


@pytest.fixture(autouse=True)
def _clean_state() -> None:
    probe_state._missing_tools.clear()
    probe_state._environment_errors.clear()
    yield
    probe_state._missing_tools.clear()
    probe_state._environment_errors.clear()


def test_run_passes_which_result_as_argv0(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def fake_run(argv, **kwargs):
        seen.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, "{}", "")

    monkeypatch.setattr(probe_state._proc, "find_program", lambda name: SHIM if name == "openspec" else None)
    monkeypatch.setattr(probe_state.subprocess, "run", fake_run)

    res = probe_state._run(["openspec", "status", "--json"], cwd=tmp_path)

    assert res.returncode == 0
    assert seen == [[SHIM, "status", "--json"]]
    assert probe_state._missing_tools == []


@pytest.mark.skipif(os.name != "nt", reason="cmd.exe runs a .cmd file on Windows only")
def test_an_openspec_cmd_shim_never_runs_a_change_name_as_a_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """openspec is usually an npm `.cmd` shim, and the change name is an argument. One holding `&`
    would run as a command (here the payload only writes a marker); it is refused and reported as a
    call that could not run, never as a result."""
    stub = tmp_path / "openspec.cmd"
    stub.write_text("@echo off\r\necho {}\r\n", encoding="ascii")
    monkeypatch.setattr(probe_state._proc, "find_program", lambda name: str(stub) if name == "openspec" else None)

    res = probe_state._run(["openspec", "status", "--change", "x&echo.>marker.txt", "--json"], cwd=tmp_path)

    assert not (tmp_path / "marker.txt").exists(), "the change name ran as a command"
    assert res.returncode == probe_state._ENVIRONMENT_RC
    assert any("cmd.exe" in e for e in probe_state._environment_errors)
    assert probe_state._run(["openspec", "status", "--json"], cwd=tmp_path).stdout.strip() == "{}"


def test_genuinely_missing_tool_is_still_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(argv, **kwargs):
        raise FileNotFoundError(2, "not found", argv[0])

    monkeypatch.setattr(probe_state._proc, "find_program", lambda name: None)
    monkeypatch.setattr(probe_state.subprocess, "run", fake_run)

    res = probe_state._run(["no-such-tool-xyz", "x"], cwd=tmp_path)

    assert res.returncode == probe_state._TOOL_MISSING_RC
    assert probe_state._missing_tools == ["no-such-tool-xyz"]
