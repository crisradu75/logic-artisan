"""pr_checks.py tests: the verdict on a commit's checks, in this process, on a fake clock."""

from __future__ import annotations

import pytest

import pr_checks
from fake_github import FakeGitHub, answer, error

SHA = "a" * 40


class Commit:
    """One commit on the fake GitHub, and the script run against it."""

    def __init__(self, monkeypatch, capsys, root) -> None:
        self.hub = FakeGitHub().patch(monkeypatch, pr_checks._github)
        self.now, self.sleeps, self.capsys, self.root = 0.0, [], capsys, root
        monkeypatch.setattr(pr_checks, "_clock", lambda: self.now)
        monkeypatch.setattr(pr_checks, "_sleep", self._sleep)
        self.runs(answer("no_check_runs"))
        self.statuses(answer("no_statuses"))

    def _sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def runs(self, *reads) -> None:
        self.hub[f"{self.hub.base}/commits/{SHA}/check-runs"] = {"sequence": list(reads)}

    def statuses(self, *reads) -> None:
        self.hub[f"{self.hub.base}/commits/{SHA}/status"] = {"sequence": list(reads)}

    def check(self, *args: str, commit: str = SHA) -> tuple[int, list[str]]:
        code = pr_checks.main(["--commit", commit, "--root", str(self.root), *args])
        return code, self.capsys.readouterr().out.splitlines()


@pytest.fixture
def commit(monkeypatch, capsys, tmp_path) -> Commit:
    return Commit(monkeypatch, capsys, tmp_path)


def runs(*results: str | None, count: int | None = None) -> dict:
    """A page of check runs named c1, c2, ... None is one still running."""
    model = answer("check_runs")["check_runs"][0]
    listed = [{**model, "id": n, "name": f"c{n}", "status": "completed" if r else "in_progress", "conclusion": r}
              for n, r in enumerate(results, 1)]
    return {"total_count": len(listed) if count is None else count, "check_runs": listed}


def statuses(*states: str) -> dict:
    data = answer("statuses")
    data["statuses"] = [{**data["statuses"][0], "id": n, "context": f"s{n}", "state": s} for n, s in enumerate(states, 1)]
    data["total_count"] = len(states)
    return data


# requirement: change-chains / One command gives the verdict on a commit's remote checks
@pytest.mark.parametrize("result,code", [
    ("success", 0), ("neutral", 0), ("skipped", 0),
    ("failure", 1), ("cancelled", 1), ("timed_out", 1), ("action_required", 1), ("stale", 1),
    ("startup_failure", 1), ("a result GitHub adds later", 1),
])
def test_each_check_run_result_has_its_verdict(commit: Commit, result: str, code: int):
    commit.runs(runs("success", result, None if code else "success"))
    got, lines = commit.check()
    assert got == code, lines
    assert commit.sleeps == []
    if code:
        assert lines == ["FAIL pr-checks: checks not green", f"PROBLEM failed: c2 ({result})"]
    else:
        assert lines == ["OK pr-checks: 3 checks passed"]


# requirement: change-chains / One command gives the verdict on a commit's remote checks
@pytest.mark.parametrize("state,code", [("success", 0), ("failure", 1), ("error", 1), ("unknown", 1)])
def test_each_commit_status_has_its_verdict(commit: Commit, state: str, code: int):
    commit.runs(runs("success"))
    commit.statuses(statuses("success", state))
    got, lines = commit.check()
    assert got == code, lines
    if code:
        assert lines == ["FAIL pr-checks: checks not green", f"PROBLEM failed: s2 ({state})"]


@pytest.mark.parametrize("status", ["queued", "in_progress", "waiting", "requested", "pending", "a new one"])
def test_every_unfinished_status_is_pending(commit: Commit, status: str):
    page = runs("success")
    page["check_runs"][0].update(status=status, conclusion=None)
    commit.runs(page)
    assert commit.check("--wait", "0") == (1, ["FAIL pr-checks: checks still pending", f"PROBLEM pending: c1 ({status})"])


# requirement: change-chains / Checks that were not all read never pass
def test_a_pending_check_that_disappears_is_never_no_checks(commit: Commit):
    for later in (runs(), runs("success")):
        commit.runs(runs("success", None), later)
        code, lines = commit.check("--wait", "900")
        assert code == 2 and "no longer listed: c2" in lines[0], later


# requirement: change-chains / A commit with no checks is not held up
@pytest.mark.parametrize("wait", ["0", "900"])
def test_a_commit_with_no_checks_passes_after_a_second_look(commit: Commit, wait: str):
    # The real answer of a repository without CI: `state: pending`, `total_count: 0`.
    assert commit.check("--wait", wait) == (0, ["OK pr-checks: no checks were reported"])
    assert commit.sleeps == [60]


# requirement: change-chains / A commit with no checks is not held up
def test_a_check_that_registers_late_is_waited_for(commit: Commit):
    commit.runs(runs(), runs(None), runs("failure"))
    assert commit.check()[0] == 1
    assert commit.sleeps == [60, 60]


# requirement: change-chains / Waiting for checks ends
def test_the_wait_ends_at_its_limit_and_names_the_check(commit: Commit):
    commit.runs(runs("success", None))
    code, lines = commit.check("--wait", "150")
    assert (code, lines) == (1, ["FAIL pr-checks: checks still pending", "PROBLEM pending: c2 (in_progress)"])
    assert commit.sleeps == [60, 60, 30]
    commit.now, commit.sleeps = 0.0, []
    commit.check()
    assert sum(commit.sleeps) == 900


# requirement: change-chains / Waiting for checks ends
def test_checks_that_pass_during_the_wait_end_it(commit: Commit):
    commit.runs(runs(None), runs("success"))
    commit.statuses(statuses("pending"), statuses("success"))
    assert commit.check() == (0, ["OK pr-checks: 2 checks passed"])
    assert commit.sleeps == [60]


# requirement: change-chains / Checks that were not all read never pass
def test_a_failure_on_a_later_page_is_found(commit: Commit):
    commit.runs(runs(*["success"] * 249, "failure"))
    assert commit.check() == (1, ["FAIL pr-checks: checks not green", "PROBLEM failed: c250 (failure)"])


# requirement: change-chains / Checks that were not all read never pass
@pytest.mark.parametrize("bad", [
    runs("success", count=2), error(403), error(422, "No commit found for SHA"), {"check_runs": []}, runs() | {"total_count": 3},
], ids=["short", "refused", "unknown", "no-count", "empty-page"])
def test_a_list_that_was_not_read_in_full_never_passes(commit: Commit, bad: dict):
    commit.runs(bad)
    commit.statuses(statuses("success"))
    code, lines = commit.check()
    assert code == 2, lines
    assert lines[0].startswith("UNCHECKED gh: check runs:")
    assert commit.sleeps == [60]  # two reads in a row, not a wait of 900 seconds
    commit.runs(runs("success"))
    commit.statuses(bad if "check_runs" not in bad else {"total_count": 1, "statuses": []})
    code, lines = commit.check("--wait", "0")
    assert code == 2 and lines[0].startswith("UNCHECKED gh: commit statuses:")


def test_a_failed_check_decides_even_when_the_rest_was_not_read(commit: Commit):
    commit.runs(runs("failure", count=2))
    commit.statuses(error(502))
    code, lines = commit.check()
    assert code == 1
    assert lines[:2] == ["FAIL pr-checks: checks not green", "PROBLEM failed: c1 (failure)"]
    assert len([line for line in lines if line.startswith("UNCHECKED")]) == 2


# requirement: change-chains / Checks that were not all read never pass
def test_one_failed_read_during_the_wait_is_passed_over(commit: Commit):
    commit.runs(runs(None), error(502), runs(None), error(502), runs("success"))
    assert commit.check()[0] == 0
    commit.runs(runs(None), error(502), error(502), runs("success"))
    assert commit.check()[0] == 2


def test_a_repository_gh_cannot_resolve_is_not_retried(commit: Commit):
    commit.hub.down()
    code, lines = commit.check()
    assert code == 2 and lines[0].startswith("UNCHECKED gh:")
    assert commit.sleeps == []


@pytest.mark.parametrize("value", ["abc1234", "HEAD", "g" * 40])
def test_a_commit_that_is_not_a_full_id_is_refused(commit: Commit, value: str):
    code, lines = commit.check(commit=value)
    assert code == 2 and lines[0].startswith("UNCHECKED commit:")
    assert commit.hub.calls == []


def test_a_crash_is_not_a_verdict(commit: Commit, monkeypatch):
    monkeypatch.setattr(pr_checks, "verdict", lambda *_a: 1 / 0)
    code, lines = commit.check()
    assert code == 2 and lines[0].startswith("UNCHECKED error: unexpected ZeroDivisionError")
