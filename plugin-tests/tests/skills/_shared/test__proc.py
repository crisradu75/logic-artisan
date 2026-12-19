"""_proc.py tests: the one place the shipped scripts start git and gh."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

import _proc


def _init(path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)


@pytest.mark.parametrize("kwargs, needle", [
    ({"tool": "openspec"}, "not one of"),
    ({"cwd": None}, "no directory"),
    ({"cwd": ""}, "no directory"),
    ({"timeout": None}, "timeout"),
    ({"timeout": 0}, "timeout"),
    ({"timeout": -1}, "timeout"),
    ({"timeout": True}, "timeout"),
    ({"tool": "gh", "via_c_flag": True}, "git only"),
])
def test_misuse_is_refused_before_anything_runs(monkeypatch, tmp_path, kwargs, needle):
    """No default directory and no default timeout: a call that leaves either
    out is a programming error, refused before a child process starts."""
    started = []
    monkeypatch.setattr(_proc.subprocess, "run", lambda *a, **kw: started.append(a))
    call = {"tool": "git", "cwd": tmp_path, "timeout": 5, **kwargs}
    tool = call.pop("tool")
    with pytest.raises(ValueError, match=needle):
        _proc.run(tool, ["status"], **call)
    assert started == [], "nothing may start on a refused call"


def test_output_is_captured_and_decoded_as_utf8_with_replacement(monkeypatch, tmp_path):
    seen = {}

    def fake(argv, **kw):
        seen.update(kw)
        return subprocess.CompletedProcess(argv, 0, "ok", "")

    monkeypatch.setattr(_proc.subprocess, "run", fake)
    _proc.run("git", ["status"], cwd=tmp_path, timeout=7)
    assert seen["capture_output"] is True and seen["text"] is True
    assert seen["encoding"] == "utf-8" and seen["errors"] == "replace"
    assert seen["timeout"] == 7 and seen["cwd"] == tmp_path


def test_undecodable_output_does_not_break_the_call(tmp_path):
    """A branch name outside the ANSI code page (Cyrillic) decodes, rather than
    dying in subprocess's reader thread as a locale decode does on Windows."""
    _init(tmp_path)
    subprocess.run(["git", "checkout", "-q", "-b", "ветка"], cwd=tmp_path, check=True)
    r = _proc.run("git", ["symbolic-ref", "--short", "HEAD"], cwd=tmp_path, timeout=30)
    assert r.returncode == 0 and r.stdout.strip() == "ветка"


def test_via_c_flag_turns_a_missing_directory_into_gits_own_error(tmp_path):
    """`-C` keeps a pruned worktree path a non-zero git exit; as a working
    directory the same path would raise OSError instead."""
    missing = tmp_path / "gone"
    r = _proc.run("git", ["status"], cwd=missing, via_c_flag=True, timeout=30)
    assert r.returncode != 0 and r.stderr.strip()
    with pytest.raises(OSError):
        _proc.run("git", ["status"], cwd=missing, timeout=30)


def test_a_timeout_and_a_failed_start_reach_the_caller_unchanged(monkeypatch, tmp_path):
    """`run()` decides nothing about failures; each script maps them to its own exit."""
    def hang(argv, **kw):
        raise subprocess.TimeoutExpired(argv, kw["timeout"])

    monkeypatch.setattr(_proc.subprocess, "run", hang)
    with pytest.raises(subprocess.TimeoutExpired):
        _proc.run("git", ["fetch"], cwd=tmp_path, timeout=1)

    def missing(argv, **kw):
        raise FileNotFoundError(2, "not found", argv[0])

    monkeypatch.setattr(_proc.subprocess, "run", missing)
    with pytest.raises(FileNotFoundError):
        _proc.run("gh", ["pr", "view"], cwd=tmp_path, timeout=1)


def _plant_gh(folder: Path) -> Path:
    """An executable gh in `folder`: a `.CMD` shim on Windows, where PATHEXT must find it."""
    folder.mkdir()
    gh = folder / ("gh.CMD" if os.name == "nt" else "gh")
    gh.write_text("", encoding="utf-8")
    gh.chmod(0o755)
    return gh


def test_gh_comes_from_path_never_from_the_working_directory(monkeypatch, tmp_path):
    """A gh `.cmd` shim is found through PATHEXT, but a gh committed at a repo's root is not run:
    the working directory and relative PATH entries are skipped. git keeps its bare name."""
    repo = tmp_path / "repo"
    _plant_gh(repo)
    real = _plant_gh(tmp_path / "tools")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", os.pathsep.join([".", "", str(tmp_path / "tools")]))
    monkeypatch.setenv("PATHEXT", ".EXE;.CMD")
    seen = []
    monkeypatch.setattr(_proc.subprocess, "run",
                        lambda argv, **kw: seen.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    _proc.run("gh", ["auth", "status"], cwd=repo, timeout=5)
    _proc.run("git", ["status"], cwd=repo, timeout=5)
    assert seen == [[str(real), "auth", "status"], ["git", "status"]]


def test_gh_missing_from_path_starts_nothing(monkeypatch, tmp_path):
    _plant_gh(tmp_path / "repo")
    monkeypatch.chdir(tmp_path / "repo")
    monkeypatch.setenv("PATH", ".")
    seen = []
    monkeypatch.setattr(_proc.subprocess, "run",
                        lambda argv, **kw: seen.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    with pytest.raises(FileNotFoundError):
        _proc.run("gh", ["auth", "status"], cwd=tmp_path, timeout=5)
    assert seen == []


def test_toplevel_names_the_root_from_a_nested_folder(tmp_path):
    _init(tmp_path)
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert _proc.toplevel(nested, timeout=30).resolve() == tmp_path.resolve()


def test_toplevel_outside_a_repo_raises_with_gits_reason(tmp_path, monkeypatch):
    # GIT_CEILING_DIRECTORIES stops git walking above tmp_path into a real repo.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(_proc.RootNotFound) as caught:
        _proc.toplevel(tmp_path, timeout=30)
    message = str(caught.value)
    assert str(tmp_path) in message and "not a git repository" in message.lower()


@pytest.mark.parametrize("exc, needle", [
    (subprocess.TimeoutExpired("git", 3), "did not finish in 3s"),
    (FileNotFoundError(2, "No such file", "git"), "could not run"),
])
def test_toplevel_reports_a_hang_or_a_failed_start_as_not_found(monkeypatch, tmp_path, exc, needle):
    def fake(*_a, **_kw):
        raise exc

    monkeypatch.setattr(_proc.subprocess, "run", fake)
    with pytest.raises(_proc.RootNotFound, match=needle):
        _proc.toplevel(tmp_path, timeout=3)
