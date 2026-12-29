"""`time_budget.budget` never tightens a limit, never removes one, and can be overridden."""

from __future__ import annotations

import pytest

import time_budget


@pytest.fixture(autouse=True)
def _fresh_factor(monkeypatch):
    monkeypatch.delenv(time_budget.OVERRIDE_ENV, raising=False)
    time_budget.factor.cache_clear()
    yield
    time_budget.factor.cache_clear()


def test_the_measured_factor_stays_in_its_range():
    assert time_budget.MIN_FACTOR <= time_budget.factor() <= time_budget.MAX_FACTOR


@pytest.mark.parametrize(("times_reference", "expected"), [(0.1, 1.0), (1.0, 1.0), (3.0, 3.0), (500.0, 10.0)])
def test_a_slower_machine_gets_more_time_within_the_clamp(monkeypatch, times_reference, expected):
    monkeypatch.setattr(
        time_budget, "_workload_seconds", lambda: time_budget.REFERENCE_SECONDS * times_reference)
    assert time_budget.budget(2.0) == pytest.approx(2.0 * expected)


def test_the_workload_is_timed_once_per_process(monkeypatch):
    calls = []
    monkeypatch.setattr(time_budget, "_workload_seconds", lambda: calls.append(1) or 1.0)
    time_budget.budget(1), time_budget.budget(2)
    assert len(calls) == 1


def test_the_environment_variable_replaces_the_measurement(monkeypatch):
    monkeypatch.setenv(time_budget.OVERRIDE_ENV, "25")
    monkeypatch.setattr(time_budget, "_workload_seconds", lambda: pytest.fail("measured anyway"))
    assert time_budget.budget(2.0) == 50.0


@pytest.mark.parametrize("bad", ["0", "-1", "nan", "inf", "fast"])
def test_an_override_that_is_no_positive_number_is_refused(monkeypatch, bad):
    monkeypatch.setenv(time_budget.OVERRIDE_ENV, bad)
    with pytest.raises(ValueError):
        time_budget.factor()
