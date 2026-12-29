"""A full gate run fails on an unexpected skip count and prints its gate line.

Each case copies the real `plugin-tests/conftest.py` into a scratch `plugin-tests/` under
`tmp_path`, beside its own pin file and a tiny suite, and runs pytest there in a subprocess, so
nothing here touches this run's own counts.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_DEV = Path(__file__).resolve().parents[2]  # <repo>/plugin-tests

_SUITE = """\
import pytest
def test_a(): pass
def test_b(): pass
@pytest.mark.skip(reason="r")
def test_c(): pass
"""

# Not a skip when xdist is missing: the pinned count must be the same with and without it.
_XDIST = ["-n", "2", "--dist", "loadfile"] if importlib.util.find_spec("xdist") else []


@pytest.fixture
def scratch(tmp_path: Path) -> Path:
    dev = tmp_path / "plugin-tests"
    (dev / "tests").mkdir(parents=True)
    shutil.copy(_DEV / "conftest.py", dev / "conftest.py")
    (dev / "pyproject.toml").write_text('[tool.pytest.ini_options]\ntestpaths = ["tests"]\n', encoding="utf-8")
    (dev / "tests" / "test_one.py").write_text(_SUITE, encoding="utf-8")
    _pin(dev, {sys.platform: 1})
    return tmp_path


def _pin(dev: Path, pins: dict) -> None:
    (dev / "expected-skips.json").write_text(json.dumps(pins), encoding="utf-8")


def _gate(root: Path, *args: str) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *(args or ("plugin-tests",))], cwd=root, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize("extra", [[], _XDIST], ids=["serial", "parallel"])
def test_a_matching_count_passes_and_prints_the_line_once(scratch: Path, extra: list[str]):
    code, out = _gate(scratch, "plugin-tests", *extra)
    assert code == 0, out
    assert out.count("gate line: ") == 1
    assert f"gate line: {sys.platform} unknown 2 passed, 0 failed, 1 skipped" in out
    assert "skip count" not in out


@pytest.mark.parametrize("extra", [[], _XDIST], ids=["serial", "parallel"])
def test_a_different_count_fails_the_run_and_says_what_to_do(scratch: Path, extra: list[str]):
    _pin(scratch / "plugin-tests", {sys.platform: 5})
    code, out = _gate(scratch, "plugin-tests", *extra)
    assert code == 1, out
    assert out.count("skip count MISMATCH") == 1
    assert "expected 5, got 1; update plugin-tests/expected-skips.json if the change is intended" in out


@pytest.mark.parametrize("args", [
    ["plugin-tests/tests/test_one.py"], ["plugin-tests", "-k", "test_a or test_b or test_c"],
    ["plugin-tests", "--deselect", "plugin-tests/tests/test_one.py::test_c"],
    ["plugin-tests", "--ignore", "plugin-tests/tests/none.py"], ["plugin-tests", "--co"],
], ids=["one-file", "k", "deselect", "ignore", "collect-only"])
def test_a_partial_run_is_left_alone(scratch: Path, args: list[str]):
    _pin(scratch / "plugin-tests", {sys.platform: 5})
    code, out = _gate(scratch, *args)
    assert code == 0, out
    assert "gate line" not in out and "skip count" not in out


def test_a_platform_with_no_pin_is_noted_and_passes(scratch: Path):
    _pin(scratch / "plugin-tests", {"another-os": 5})
    code, out = _gate(scratch)
    assert code == 0, out
    assert f"has no pin for {sys.platform}" in out and "gate line: " in out


def test_an_unreadable_pin_file_fails_the_run(scratch: Path):
    (scratch / "plugin-tests" / "expected-skips.json").write_text("{", encoding="utf-8")
    code, out = _gate(scratch)
    assert code == 1 and "skip count NOT CHECKED" in out, out


def test_an_error_in_a_fixture_counts_as_failed(scratch: Path):
    """Otherwise a red run would print a line reading `0 failed`."""
    with (scratch / "plugin-tests" / "tests" / "test_one.py").open("a", encoding="utf-8") as fh:
        fh.write("@pytest.fixture\ndef broken(): raise RuntimeError\ndef test_d(broken): pass\n")
    code, out = _gate(scratch)
    assert code == 1 and "2 passed, 1 failed, 1 skipped" in out, out


def test_a_run_stopped_early_prints_no_line(scratch: Path):
    (scratch / "plugin-tests" / "tests" / "test_a_first.py").write_text(
        "def test_x(): assert False\n", encoding="utf-8")
    code, out = _gate(scratch, "plugin-tests", "-x")
    assert code != 0 and "gate line" not in out, out


def test_the_line_names_the_commit(scratch: Path):
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(scratch), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout.strip()

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "x")
    head = git("rev-parse", "--short", "HEAD")
    # The suite's files are not committed yet: the line says the checkout is not that commit.
    assert f"gate line: {sys.platform} {head}+dirty 2 passed" in _gate(scratch)[1]
    (scratch / ".gitignore").write_text(".pytest_cache/\n__pycache__/\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "y")
    head = git("rev-parse", "--short", "HEAD")
    assert f"gate line: {sys.platform} {head} 2 passed" in _gate(scratch)[1]


def test_a_commit_made_during_the_run_marks_the_line(scratch: Path):
    """The line must not name a commit the tests did not run on."""
    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(scratch), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)

    (scratch / ".gitignore").write_text(".pytest_cache/\n__pycache__/\n", encoding="utf-8")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "x")
    # A test that commits: the stand-in for a commit or a pull made while the gate runs.
    (scratch / "plugin-tests" / "tests" / "test_zz_moves.py").write_text(
        "import subprocess\n"
        "def test_move():\n"
        "    for args in (['add', '-A'], ['-c', 'user.name=t', '-c', 'user.email=t@example.com', 'commit', '-q', '-m', 'y']):\n"
        "        subprocess.run(['git', *args], check=True)\n", encoding="utf-8")
    code, out = _gate(scratch)
    line = next(l for l in out.splitlines() if l.startswith("gate line: "))
    assert code == 0 and "+moved " in line, out


def test_the_real_pins_cover_both_platforms_a_release_needs():
    pins = json.loads((_DEV / "expected-skips.json").read_text(encoding="utf-8"))
    assert {"linux", "win32"} <= set(pins) and all(type(n) is int and n >= 0 for n in pins.values())
