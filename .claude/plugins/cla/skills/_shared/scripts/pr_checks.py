#!/usr/bin/env python3
"""Say whether every remote check on one commit passed, waiting for those still running.

    python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/pr_checks.py" --commit <full sha> [--wait <seconds>] [--root <dir>]

It reads the commit's check runs and its commit statuses, all pages, on the repository ``gh``
resolves for ``--root`` (default: the working directory). It takes the commit the caller tested,
not a pull request, so a later push cannot swap what is judged. It writes nothing.

It reads again every 60 seconds while checks are unfinished, for at most ``--wait`` seconds
(default 900), so run it in the background; ``--wait 0`` does not wait for them. A commit with no
checks at all is read twice, 60 seconds apart, whatever ``--wait`` says, because checks can take a
moment to register.

OUTPUT. The first line is the verdict; each later line names one check or one failed read.
EXIT CODES, as in ``chain_check.py``:
  0  ``OK pr-checks: <n> checks passed`` or ``OK pr-checks: no checks were reported``
  1  ``FAIL pr-checks: checks not green`` -- one finished in any way but passed, skipped or neutral
     ``FAIL pr-checks: checks still pending`` -- some were unfinished when the wait ended
  2  ``UNCHECKED <kind>: <detail>`` -- the checks could not all be read. Never a pass.

A failed check decides at once, even when the rest could not be read. One failed read during the
wait is tolerated; two in a row end it. Check suites are not read: a suite with no runs can stay
``queued`` for good.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import _github  # noqa: E402

POLL_SECONDS = 60
DEFAULT_WAIT = 900
READ_SECONDS = 60  # one read of both lists, all pages
_PASSED = {"success", "neutral", "skipped"}

# Replaced by a test.
_clock = time.monotonic
_sleep = time.sleep


@dataclass
class Read:
    """One look at the commit: the checks by verdict, and what could not be read."""

    passed: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)
    names: set[str] = field(default_factory=set)
    waiting: set[str] = field(default_factory=set)  # the names of the pending ones


def _name(item: dict, key: str) -> str:
    return " ".join(str(item.get(key) or f"(no {key})").split())


def read_checks(gh: _github.Reader, commit: str) -> Read:
    gh.deadline = _clock() + READ_SECONDS
    out = Read()
    runs, why = gh.commit_list(commit, "check-runs", "check_runs")
    if why:
        out.unread.append(f"check runs: {why}")
    for run in runs:
        name, status, conclusion = _name(run, "name"), run.get("status"), run.get("conclusion")
        out.names.add(name)
        if status != "completed":
            out.waiting.add(name)
            out.pending.append(f"{name} ({status})")
        elif conclusion in _PASSED:
            out.passed.append(name)
        else:
            out.failed.append(f"{name} ({conclusion})")
    statuses, why = gh.commit_list(commit, "status", "statuses")
    if why:
        out.unread.append(f"commit statuses: {why}")
    # The combined `state` is not used: it is `pending` for a commit that has no status at all.
    for status in statuses:
        name, state = _name(status, "context"), status.get("state")
        out.names.add(name)
        if state == "pending":
            out.waiting.add(name)
        (out.passed if state == "success" else out.pending if state == "pending" else out.failed).append(
            name if state == "success" else f"{name} ({state})")
    return out


def verdict(gh: _github.Reader, commit: str, wait: float) -> tuple[int, list[str]]:
    """(exit code, output lines)."""
    end = _clock() + wait
    empty_reads = failed_reads = 0
    waited_for: set[str] = set()
    while True:
        read = read_checks(gh, commit)
        left = end - _clock()
        gone = waited_for - read.names
        if gone and not read.unread:
            read.unread.append(f"checks that were pending are no longer listed: {', '.join(sorted(gone))}")
        waited_for |= read.waiting
        if read.failed:
            return 1, ["FAIL pr-checks: checks not green"] + [f"PROBLEM failed: {c}" for c in read.failed] + \
                [f"UNCHECKED gh: {u}" for u in read.unread]
        if read.unread:
            failed_reads += 1
            if failed_reads == 2 or left <= 0:
                return 2, [f"UNCHECKED gh: {u}" for u in read.unread]
            pause = min(POLL_SECONDS, left)
        elif read.pending:
            failed_reads = 0
            if left <= 0:
                return 1, ["FAIL pr-checks: checks still pending"] + [f"PROBLEM pending: {c}" for c in read.pending]
            pause = min(POLL_SECONDS, left)
        elif read.passed:
            return 0, [f"OK pr-checks: {len(read.passed)} checks passed"]
        else:
            failed_reads = 0
            empty_reads += 1
            if empty_reads == 2:
                return 0, ["OK pr-checks: no checks were reported"]
            pause = POLL_SECONDS
        _sleep(pause)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verdict on a commit's remote checks. Exit 0 pass, 1 not green, 2 could not check.")
    ap.add_argument("--commit", required=True, help="the full id of the commit that was tested")
    ap.add_argument("--wait", type=int, default=DEFAULT_WAIT, help="seconds to wait for unfinished checks (default 900)")
    ap.add_argument("--root", default=".", help="a checkout of the repository (default: the working directory)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")  # a check's name must not crash the verdict's print
    commit = args.commit.lower()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        print(f"UNCHECKED commit: {args.commit!r} is not a full commit id (40 or 64 hex digits)")
        return 2
    try:
        root = Path(args.root).resolve()
        if not root.is_dir():
            raise _github.NotChecked(f"{root} is not a directory")
        gh = _github.Reader(root, clock=_clock)
        gh.repo()  # a repository gh cannot resolve will not resolve a minute later either
        code, lines = verdict(gh, commit, args.wait)
    except _github.NotChecked as exc:
        code, lines = 2, [f"UNCHECKED gh: {exc}"]
    except Exception as exc:  # noqa: BLE001 - a crash must read as "could not check", never as a verdict
        print(traceback.format_exc(), file=sys.stderr)
        code, lines = 2, [f"UNCHECKED error: unexpected {type(exc).__name__}: {exc}"]
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
