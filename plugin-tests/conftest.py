"""The gate's own checks on a full run: the pinned skip count, and a line that records the run.

No CI runs here, so a gate run proves one platform, and a folder that skips itself entirely (the
browser suite without Playwright) looks like a pass. At the end of a FULL run only, this compares
the number of skipped tests with the pin for this platform in `expected-skips.json`, and fails the
run on a mismatch. It also prints one line to paste where a run has to be recorded:

    gate line: <sys.platform> <short HEAD sha> <passed> passed, <failed> failed, <skipped> skipped

The sha carries `+dirty` when the checkout has uncommitted changes, and `+moved` when HEAD or that
state changed while the run was going, so such a line names no commit a release can accept.

A full run is one whose only path is `plugin-tests` or `plugin-tests/tests`, with no option that
drops tests, and which ran to its end. Any other run gets neither the check nor the line.
Under pytest-xdist only the controller does this, because only it holds every worker's results.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
_PIN = _HERE / "expected-skips.json"

# Each drops tests from the run, so a skip count under it says nothing.
_NARROWING_OPTIONS = (
    "keyword", "markexpr", "lf", "deselect", "collectonly", "ignore", "ignore_glob", "stepwise",
    "setuponly", "setupplan", "override_ini",
)

_LINES = pytest.StashKey[list]()
_START = pytest.StashKey[str]()


def _is_full_run(config: pytest.Config) -> bool:
    if any(getattr(config.option, name, None) for name in _NARROWING_OPTIONS):
        return False
    paths = {(Path(config.invocation_params.dir) / arg).resolve() for arg in config.args}
    return len(paths) == 1 and paths <= {_HERE, _HERE / "tests"}


def _head() -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(_HERE), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if out.returncode != 0 or not out.stdout.strip():
        return "unknown"
    return out.stdout.strip() + _dirty_mark()


def _dirty_mark() -> str:
    """`+dirty` when the checkout differs from HEAD, or when that cannot be told: the line then
    names no commit a release can accept."""
    try:
        out = subprocess.run(
            ["git", "-C", str(_HERE), "status", "--porcelain", "--untracked-files=all"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return "+dirty"
    return "+dirty" if out.returncode != 0 or out.stdout.strip() else ""


def _skip_problem(skipped: int) -> tuple[bool, str | None]:
    """(does the run fail, the line to print) for this platform's pin."""
    try:
        pins = json.loads(_PIN.read_text(encoding="utf-8"))
        expected = pins.get(sys.platform)
    except (OSError, ValueError, AttributeError) as exc:
        return True, f"skip count NOT CHECKED: cannot read plugin-tests/{_PIN.name}: {exc}"
    if expected is None:
        return False, (f"skip count not checked: plugin-tests/{_PIN.name} has no pin for "
                       f"{sys.platform} (got {skipped})")
    if skipped != expected:
        return True, (f"skip count MISMATCH on {sys.platform}: expected {expected}, got {skipped}; "
                      f"update plugin-tests/{_PIN.name} if the change is intended")
    return False, None


def pytest_sessionstart(session: pytest.Session) -> None:
    config = session.config
    if not hasattr(config, "workerinput") and _is_full_run(config):
        config.stash[_START] = _head()


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    config = session.config
    if hasattr(config, "workerinput") or not _is_full_run(config):
        return
    # Interrupted, a collection error, or stopped early by -x: not every test ran.
    if exitstatus not in (pytest.ExitCode.OK, pytest.ExitCode.TESTS_FAILED):
        return
    if session.shouldstop or session.shouldfail:
        return
    reporter = config.pluginmanager.get_plugin("terminalreporter")
    if reporter is None:
        return
    count = {key: len(reporter.stats.get(key, ())) for key in ("passed", "failed", "error", "skipped")}
    fails, line = _skip_problem(count["skipped"])
    # A test whose setup or teardown errored is counted as failed: the line has no other place for it.
    # A commit, a pull or an edit during the run: the tests ran on something else than HEAD now.
    head = _head()
    if config.stash.get(_START, None) != head:
        head += "+moved"
    lines = [f"gate line: {sys.platform} {head} {count['passed']} passed, "
             f"{count['failed'] + count['error']} failed, {count['skipped']} skipped"]
    if line:
        lines.insert(0, line)
    if fails:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
    config.stash[_LINES] = lines


def pytest_terminal_summary(terminalreporter, config: pytest.Config) -> None:
    for line in config.stash.get(_LINES, ()):
        terminalreporter.write_line(line)
