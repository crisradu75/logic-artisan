"""probe_state.py tests.

Patches REPO_ROOT to the tmp repo so subprocess invocations of `git`/`openspec`/`gh`
operate against the test fixture. GitHub is `fake_github.FakeGitHub`; a fixture repo has no
remote unless a test adds one, and then the probe reads no pull request without asking.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

import probe_state
from fake_github import NAME, OWNER, FakeGitHub, answer, error, pull

# Loaded by PATH, not as `from conftest import ...`. The dev tree is one pytest
# scope holding five sibling `conftest.py` files, so a bare conftest import
# resolves to whichever one reached `sys.modules` first. That is import-order
# dependent, and the identical import in `tests/hooks/` resolved to the wrong
# module the first time this scope was collapsed into one.
_spec = importlib.util.spec_from_file_location(
    "_ut_spec_to_pr_conftest", Path(__file__).resolve().parent / "conftest.py"
)
_conftest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_conftest)
commit_on_branch = _conftest.commit_on_branch
make_change = _conftest.make_change


@pytest.fixture(autouse=True)
def _repo_root(tmp_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probe_state, "REPO_ROOT", tmp_repo)


@pytest.fixture(autouse=True)
def _reset_module_state() -> None:
    """`_base_branch_cache` and the two degradation lists are module globals, so
    one test's resolution would otherwise decide the next one's — and now that
    `probe()` reports the base branch, every test resolves it.

    `_resolved_branch_cache` joins them for the same reason: all three probes
    key off one resolution per change name, so without this a test that resolves
    a fallback branch answers for the next test's fresh repo."""
    probe_state._base_branch_cache = None
    probe_state._resolved_branch_cache.clear()
    probe_state._missing_tools.clear()
    probe_state._environment_errors.clear()
    yield
    probe_state._base_branch_cache = None
    probe_state._resolved_branch_cache.clear()
    probe_state._missing_tools.clear()
    probe_state._environment_errors.clear()


def _stub_run(returns: dict[tuple[str, ...], subprocess.CompletedProcess[str]]):
    def fake(cmd, cwd=None, check=False):
        key = tuple(cmd)
        if key in returns:
            return returns[key]
        # Default to subprocess.run for git commands
        return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return fake


def test_no_artifacts(tmp_repo: Path, monkeypatch):
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "missing", "--json"):
            subprocess.CompletedProcess([], 1, "", "no such change"),
    }))
    result = probe_state.probe("missing")
    assert result["propose"] is False
    assert result["implement"] is False
    assert result["branch"] is False
    assert result["pr"] == {"open": False, "url": None}
    assert result["fix_rounds_applied"] == 0
    assert result["archived"] is False


def test_archived_detection(tmp_repo: Path, monkeypatch):
    archive_dir = tmp_repo / "openspec" / "changes" / "archive" / "2026-05-03-demo"
    archive_dir.mkdir(parents=True)
    (archive_dir / "proposal.md").write_text("## Why\n", encoding="utf-8")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["archived"] is True
    assert result["propose"] is False


def test_archived_no_suffix_collision(tmp_repo: Path, monkeypatch):
    """Change `bar` must NOT match archive dir `2026-05-03-add-foo-bar`."""
    archive_dir = tmp_repo / "openspec" / "changes" / "archive" / "2026-05-03-add-foo-bar"
    archive_dir.mkdir(parents=True)
    (archive_dir / "proposal.md").write_text("## Why\n", encoding="utf-8")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "bar", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("bar")
    assert result["archived"] is False, "suffix collision: 'bar' wrongly matched 'add-foo-bar'"


def test_archived_no_match_when_archive_dir_present_but_different_name(tmp_repo: Path, monkeypatch):
    archive_dir = tmp_repo / "openspec" / "changes" / "archive" / "2026-05-03-other-change"
    archive_dir.mkdir(parents=True)
    (archive_dir / "proposal.md").write_text("## Why\n", encoding="utf-8")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["archived"] is False


def test_archived_ignores_non_date_prefixed_dirs(tmp_repo: Path, monkeypatch):
    bad = tmp_repo / "openspec" / "changes" / "archive" / "demo"
    bad.mkdir(parents=True)
    (bad / "proposal.md").write_text("## Why\n", encoding="utf-8")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["archived"] is False


def test_proposal_exists(tmp_repo: Path, monkeypatch):
    make_change(tmp_repo, "demo")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["propose"] is True
    assert result["implement"] is False


def test_implement_complete(tmp_repo: Path, monkeypatch):
    make_change(tmp_repo, "demo")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 0, json.dumps({"isComplete": True}), ""),
    }))
    result = probe_state.probe("demo")
    assert result["implement"] is True


def _status(apply_requires, artifacts):
    """An `openspec status --json` payload with `isComplete: false`.

    The shape is the one openspec 1.14.1 printed for a change with no
    design.md: design stays "ready", so `isComplete` never turns true.
    """
    payload = {"isComplete": False, "isPlanningComplete": False, "artifacts": artifacts}
    if apply_requires is not None:
        payload["applyRequires"] = apply_requires
    return subprocess.CompletedProcess([], 0, json.dumps(payload), "")


_NO_DESIGN = [
    {"id": "proposal", "status": "done"},
    {"id": "specs", "status": "done"},
    {"id": "design", "status": "ready"},
    {"id": "tasks", "status": "done"},
]


def _probe_with(monkeypatch, status):
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"): status,
    }))
    return probe_state.probe("demo")


# requirement: change-workflow / Resuming a partly done change
def test_implement_ready_without_design(tmp_repo: Path, monkeypatch):
    """Scenario: Resume on a change with no design.md."""
    make_change(tmp_repo, "demo")
    result = _probe_with(monkeypatch, _status(["tasks"], _NO_DESIGN))
    assert result["implement"] is True


# requirement: change-workflow / Resuming a partly done change
def test_implement_not_ready_when_a_required_artifact_is_not_done(tmp_repo: Path, monkeypatch):
    """Scenario: Required artifact not done."""
    make_change(tmp_repo, "demo")
    artifacts = [dict(a, status="ready") if a["id"] == "tasks" else a for a in _NO_DESIGN]
    result = _probe_with(monkeypatch, _status(["tasks"], artifacts))
    assert result["implement"] is False


# requirement: change-workflow / Resuming a partly done change
@pytest.mark.parametrize("apply_requires", [None, []], ids=["missing", "empty"])
def test_implement_not_ready_without_apply_requires(tmp_repo: Path, monkeypatch, capsys, apply_requires):
    """Scenario: No applyRequires — `all([])` must not read as ready."""
    make_change(tmp_repo, "demo")
    result = _probe_with(monkeypatch, _status(apply_requires, _NO_DESIGN))
    assert result["implement"] is False
    # `isComplete: false` is present, so this is a shape openspec prints: no warning.
    assert "openspec status JSON" not in capsys.readouterr().err


def test_implement_not_ready_when_a_required_artifact_is_absent(tmp_repo: Path, monkeypatch):
    make_change(tmp_repo, "demo")
    artifacts = [a for a in _NO_DESIGN if a["id"] != "tasks"]
    result = _probe_with(monkeypatch, _status(["tasks"], artifacts))
    assert result["implement"] is False


def test_implement_not_ready_when_apply_requires_is_a_string(tmp_repo: Path, monkeypatch, capsys):
    # `all(... for r in "tasks")` would walk the letters, none of which is an artifact id.
    # A done artifact per letter shows the type check, not the lookup, rejects it.
    make_change(tmp_repo, "demo")
    artifacts = _NO_DESIGN + [{"id": c, "status": "done"} for c in "tasks"]
    result = _probe_with(monkeypatch, _status("tasks", artifacts))
    assert result["implement"] is False
    assert "not a list" in capsys.readouterr().err


def test_implement_not_ready_when_artifacts_is_not_a_list(tmp_repo: Path, monkeypatch, capsys):
    make_change(tmp_repo, "demo")
    result = _probe_with(monkeypatch, _status(["tasks"], {"tasks": {"id": "tasks", "status": "done"}}))
    assert result["implement"] is False
    assert "not a list" in capsys.readouterr().err


def test_malformed_ids_are_skipped_without_raising(tmp_repo: Path, monkeypatch):
    make_change(tmp_repo, "demo")
    artifacts = [{"id": {"x": 1}, "status": "done"}, {"id": ["y"], "status": "done"}, *_NO_DESIGN]
    result = _probe_with(monkeypatch, _status(["tasks", {"z": 1}], artifacts))
    assert result["implement"] is False
    result = _probe_with(monkeypatch, _status(["tasks"], artifacts))
    assert result["implement"] is True


@pytest.mark.parametrize("payload", [{"artifacts": _NO_DESIGN}, ["tasks"]], ids=["no-keys", "not-an-object"])
def test_unrecognised_status_json_warns_on_stderr(tmp_repo: Path, monkeypatch, capsys, payload):
    make_change(tmp_repo, "demo")
    status = subprocess.CompletedProcess([], 0, json.dumps(payload), "")
    result = _probe_with(monkeypatch, status)
    assert result["implement"] is False
    assert "openspec status JSON" in capsys.readouterr().err


def test_branch_present_and_ahead(tmp_repo: Path, monkeypatch):
    commit_on_branch(tmp_repo, "feature/demo", "first feature commit")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["branch"] is True


# --------------------------------------------------------------------------- #
# The pull request, read from GitHub
# --------------------------------------------------------------------------- #


@pytest.fixture
def hub(tmp_repo: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    """A checkout whose `origin` is on the fake GitHub, and holds `feature/demo`."""
    make_change(tmp_repo, "demo")
    subprocess.run(["git", "remote", "add", "origin", f"https://github.com/{OWNER}/{NAME}.git"], cwd=tmp_repo, check=True)
    commit_on_branch(tmp_repo, "feature/demo", "feat: demo")
    return FakeGitHub().patch(monkeypatch, probe_state._github)


def _main(capsys) -> tuple[int, str, str]:
    code = probe_state.main(["demo"])
    said = capsys.readouterr()
    return code, said.out, said.err


# requirement: change-workflow / A resume finds only its own branch's pull request
def test_the_open_pull_request_wins_over_an_earlier_closed_one(hub: FakeGitHub, capsys):
    hub.pulls(pull(9, "CLOSED", ref="feature/demo"), pull(7, ref="feature/demo"))
    code, out, _ = _main(capsys)
    assert code == 0
    assert json.loads(out)["pr"] == {"open": True, "url": f"https://github.com/{OWNER}/{NAME}/pull/7"}
    assert any(f"head={OWNER}:feature/demo" in c for c in hub.calls)


# requirement: change-workflow / A resume finds only its own branch's pull request
def test_a_closed_pull_request_is_not_open_and_keeps_its_link(hub: FakeGitHub, capsys):
    hub.pulls(pull(7, "MERGED", ref="feature/demo"))
    assert json.loads(_main(capsys)[1])["pr"] == {"open": False, "url": f"https://github.com/{OWNER}/{NAME}/pull/7"}


# requirement: change-workflow / A resume finds only its own branch's pull request
def test_a_pull_request_from_a_fork_the_branch_was_pushed_to_is_found(hub: FakeGitHub, tmp_repo: Path, capsys):
    subprocess.run(["git", "remote", "add", "fork", "https://github.com/me/demo"], cwd=tmp_repo, check=True)
    subprocess.run(["git", "config", "branch.feature/demo.pushRemote", "fork"], cwd=tmp_repo, check=True)
    hub["repos/me/demo"] = {**answer("repository"), "owner": {"login": "me"}, "fork": True}
    hub.pulls(pull(7, ref="feature/demo", repo="me/demo"))
    assert json.loads(_main(capsys)[1])["pr"]["open"] is True


# requirement: change-workflow / A resume finds only its own branch's pull request
def test_other_branches_pull_requests_are_not_this_changes(hub: FakeGitHub, capsys):
    hub.pulls(pull(7, ref="feature/other"), pull(8, ref="feature/demo", repo="someone/demo"))
    code, out, _ = _main(capsys)
    assert code == 0 and json.loads(out)["pr"] == {"open": False, "url": None}


# requirement: change-workflow / A resume finds only its own branch's pull request
def test_an_answer_for_another_branch_stops_the_resume(hub: FakeGitHub, capsys, monkeypatch):
    monkeypatch.setattr(probe_state._github.Reader, "_in_repo", lambda *_a: [pull(7, ref="feature/other")])
    code, out, err = _main(capsys)
    assert (code, out) == (2, "") and "feature/other" in err


# requirement: change-workflow / A resume stops when GitHub cannot be checked
@pytest.mark.parametrize("route", ["", "/pulls"])
@pytest.mark.parametrize("status", [401, 403, 404, 502])
def test_a_refused_read_exits_2_with_the_reason_and_no_json(hub: FakeGitHub, capsys, route: str, status: int):
    hub[hub.base + route] = error(status, "Refused")
    code, out, err = _main(capsys)
    assert (code, out) == (2, "")
    assert "GitHub could not be checked" in err and f"Refused (HTTP {status})" in err


# requirement: change-workflow / A resume stops when GitHub cannot be checked
@pytest.mark.parametrize("raised,said", [(None, "not found on PATH"), (subprocess.TimeoutExpired("gh", 30), "did not finish")])
def test_a_gh_that_is_missing_or_hangs_exits_2_with_no_json(hub: FakeGitHub, capsys, monkeypatch, raised, said: str):
    if raised is None:
        monkeypatch.setattr(probe_state._github._proc, "find_program", lambda name: None)
    else:
        real = probe_state._github._proc.run

        def run(tool, args, **kw):
            if tool == "gh":
                assert kw["timeout"] <= probe_state._TIMEOUT_SECONDS
                raise raised
            return real(tool, args, **kw)

        monkeypatch.setattr(probe_state._github._proc, "run", run)
    code, out, err = _main(capsys)
    assert (code, out) == (2, "") and said in err


# requirement: change-workflow / A resume stops when GitHub cannot be checked
def test_a_checkout_with_no_remote_has_no_pull_request(tmp_repo: Path, capsys, monkeypatch):
    hub = FakeGitHub().patch(monkeypatch, probe_state._github)
    hub.down()
    code, out, _ = _main(capsys)
    assert code == 0 and json.loads(out)["pr"] == {"open": False, "url": None}
    assert hub.calls == []


# requirement: change-workflow / A resume stops when GitHub cannot be checked
def test_a_checkout_whose_remote_gh_cannot_resolve_stops(hub: FakeGitHub, capsys):
    hub.down("none of the git remotes configured for this repository point to a known GitHub host")
    code, out, err = _main(capsys)
    assert (code, out) == (2, "") and "known GitHub host" in err


# requirement: change-workflow / A resume stops when GitHub cannot be checked
def test_the_resume_step_stops_on_a_non_zero_exit():
    skill = Path(probe_state.__file__).resolve().parents[1] / "SKILL.md"
    (step,) = [line for line in skill.read_text(encoding="utf-8").splitlines() if line.startswith("- **Implicit resume:**")]
    assert "Any non-zero exit stops the run" in step and "start no phase" in step
    assert '"no pull request"' in step and "Stopped: resume check" in step


def test_fix_rounds_counted(tmp_repo: Path, monkeypatch):
    commit_on_branch(tmp_repo, "feature/demo", "feat: demo")
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 1")
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 2")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["fix_rounds_applied"] == 2


def test_fix_rounds_uses_distinct_count_not_max(tmp_repo: Path, monkeypatch):
    """Regression: _fix_rounds_applied counts DISTINCT round numbers, not max(N).

    A manual squash that drops round 2 but keeps rounds 1 and 3 must report 2
    (distinct rounds present), not 3 (max number). The round counter is
    consumed downstream as 'next round to apply' and a wrong count silently
    breaks Revise's diff-scoping.
    """
    commit_on_branch(tmp_repo, "feature/demo", "feat: demo")
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 1")
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 3")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["fix_rounds_applied"] == 2, (
        "must count distinct round numbers (1 and 3 present, round 2 squashed) "
        "and not max(N)"
    )


def test_fix_rounds_dedupes_repeated_round_numbers(tmp_repo: Path, monkeypatch):
    """Two commits both labeled `fix: review round 1` (e.g. round 1 was squashed
    and re-applied) must collapse to 1, not 2. Pins the dedup behavior so a
    refactor from `set` to `list` would be caught."""
    commit_on_branch(tmp_repo, "feature/demo", "feat: demo")
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 1")
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 1")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    result = probe_state.probe("demo")
    assert result["fix_rounds_applied"] == 1, (
        "duplicate round numbers must dedupe — len(set(rounds)), not len(rounds)"
    )


def test_tools_missing_surfaces_in_result(tmp_repo: Path, monkeypatch):
    """Regression: when openspec.cmd or gh is not on PATH, _run catches the
    FileNotFoundError and records the tool as missing. probe() must surface
    `tools_missing` in the JSON so the orchestrator distinguishes "phase
    not done" from "tool unavailable" — the documented Windows-degradation
    contract. Without this, missing tools look identical to incomplete
    workflows and resume picks the wrong phase."""
    def fake_run(cmd, cwd=None, check=False):
        # Simulate openspec.cmd missing on PATH (the typical Windows path).
        if cmd and cmd[0] == "openspec":
            if cmd[0] not in probe_state._missing_tools:
                probe_state._missing_tools.append(cmd[0])
            return subprocess.CompletedProcess(
                cmd, returncode=probe_state._TOOL_MISSING_RC, stdout="",
                stderr=f"executable not found: {cmd[0]}")
        # Other commands fall through to a generic non-zero so the rest of
        # probe() can complete without exploding.
        return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    result = probe_state.probe("demo")
    assert "tools_missing" in result, (
        "tools_missing must appear in result whenever any required tool is unavailable"
    )
    assert "openspec" in result["tools_missing"]
    assert result["implement"] is False  # not "complete" — we couldn't tell


# --------------------------------------------------------------------------- #
# Degradation must be reported, never mistaken for a legitimate negative
# --------------------------------------------------------------------------- #


def test_run_survives_an_unusable_working_directory(tmp_repo: Path, monkeypatch):
    """`cwd=` raises `NotADirectoryError`/`PermissionError` — both `OSError`,
    neither `FileNotFoundError`. Catching only the latter meant the script died
    with an uncaught traceback and emitted NO JSON at all, which is strictly
    worse for a caller that parses stdout than any reported failure. Uses a
    real FILE as cwd (not merely a nonexistent path) — the actual "cwd is not
    a directory" trigger the surrounding code comment describes."""
    not_a_directory = tmp_repo / "README.md"
    assert not_a_directory.is_file(), "fixture must provide a real file, not a missing path"

    def raise_not_a_directory(*args, **kwargs):
        raise NotADirectoryError(20, "Not a directory")

    monkeypatch.setattr(probe_state, "REPO_ROOT", not_a_directory)
    monkeypatch.setattr(probe_state.subprocess, "run", raise_not_a_directory)
    result = probe_state._run(["git", "status"])
    assert result.returncode == probe_state._ENVIRONMENT_RC
    assert "working directory unusable" in result.stderr


def test_run_survives_a_permission_denied_working_directory(tmp_repo: Path, monkeypatch):
    """`Path.is_dir()` does NOT swallow every `OSError` — `EACCES` is not in its
    ignored-errno set, so it RE-RAISES a `PermissionError` from `.stat()`. Since
    the classifier here calls `Path(target_cwd).is_dir()` from inside the
    `except (OSError, ...)` handling a `PermissionError` from `subprocess.run`,
    an unguarded call would let that second `PermissionError` escape `_run`
    entirely — a raise during exception handling, and precisely the "no JSON
    at all" failure this function's own docstring says must never happen."""
    def raise_permission_denied(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(probe_state.subprocess, "run", raise_permission_denied)
    monkeypatch.setattr(
        probe_state.Path, "is_dir",
        lambda self: (_ for _ in ()).throw(PermissionError(13, "Permission denied")),
    )
    result = probe_state._run(["git", "status"], cwd=tmp_repo)
    assert result.returncode == probe_state._ENVIRONMENT_RC
    assert "working directory unusable" in result.stderr


def test_a_bad_cwd_is_not_reported_as_a_missing_tool(tmp_repo: Path, monkeypatch):
    """A bad cwd that raises `FileNotFoundError` was recorded as
    `tools_missing: ["git"]` — a false diagnostic pointing at PATH for a
    problem PATH has nothing to do with."""
    probe_state._missing_tools.clear()
    probe_state._environment_errors.clear()

    def raise_not_found(*args, **kwargs):
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(probe_state, "REPO_ROOT", tmp_repo / "definitely-not-here")
    monkeypatch.setattr(probe_state.subprocess, "run", raise_not_found)
    result = probe_state._run(["git", "status"])
    assert result.returncode == probe_state._ENVIRONMENT_RC
    assert probe_state._missing_tools == []
    assert probe_state._environment_errors, "the environment failure must be recorded"


def test_a_genuinely_missing_executable_is_still_reported_as_such(tmp_repo: Path, monkeypatch):
    probe_state._missing_tools.clear()
    probe_state._environment_errors.clear()

    def raise_not_found(*args, **kwargs):
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(probe_state.subprocess, "run", raise_not_found)
    result = probe_state._run(["openspec", "status"])
    assert result.returncode == probe_state._TOOL_MISSING_RC
    assert probe_state._missing_tools == ["openspec"]
    assert probe_state._environment_errors == []


def test_run_passes_a_timeout_and_survives_expiry(tmp_repo: Path, monkeypatch):
    """Unbounded, every call could hang on a credential prompt — the one
    failure an orchestrator waiting on stdout can never recover from."""
    captured = {}

    def fake_run(cmd, **kwargs):
        captured.update(kwargs)
        raise subprocess.TimeoutExpired(cmd, 30)

    monkeypatch.setattr(probe_state.subprocess, "run", fake_run)
    probe_state._environment_errors.clear()
    result = probe_state._run(["git", "fetch"])
    assert captured.get("timeout"), "_run must pass a subprocess timeout"
    assert result.returncode == probe_state._ENVIRONMENT_RC
    assert probe_state._environment_errors


def test_environment_errors_surface_in_the_probe_result(tmp_repo: Path, monkeypatch):
    def fake_run(cmd, cwd=None, check=False):
        probe_state._environment_errors.append("working directory unusable: /nope")
        return subprocess.CompletedProcess(cmd, returncode=probe_state._ENVIRONMENT_RC,
                                           stdout="", stderr="working directory unusable")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    result = probe_state.probe("demo")
    assert "environment_errors" in result
    assert "tools_missing" not in result


def test_probe_resets_the_base_branch_cache_between_calls(tmp_repo: Path, monkeypatch):
    # `probe()` clears `_missing_tools`/`_environment_errors` between calls;
    # `_base_branch_cache` must reset alongside them, or a second `probe()` in
    # the same process reports a `base_branch` resolved under the PREVIOUS
    # call's conditions with no re-warning.
    probe_state._base_branch_cache = "stale-from-a-previous-call"
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", "no such change"),
        ("git", "rev-parse", "--verify", "--quiet", "refs/heads/main"):
            subprocess.CompletedProcess([], 0, "abc123\n", ""),
    }))
    result = probe_state.probe("demo")
    assert result["base_branch"] != "stale-from-a-previous-call"


def test_probe_reports_the_resolved_base_branch(tmp_repo: Path, monkeypatch):
    """`branch` and `fix_rounds_applied` are both computed from a
    `<base>..<branch>` range, so a wrongly-resolved base turns them into
    plausible-looking negatives. Report the value rather than making the reader
    infer it from work being redone."""
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", "no such change"),
    }))
    result = probe_state.probe("demo")
    assert result["base_branch"] == probe_state._base_branch()
    assert result["base_branch"], "a base branch is always resolved to something"


def test_base_branch_ignores_a_dangling_origin_head(tmp_repo: Path, monkeypatch):
    """`refs/remotes/origin/HEAD` is a clone-time cache git never refreshes and
    `symbolic-ref` exits 0 on a dangling symref, so after an upstream
    `master`→`main` rename it names a ref that is gone. Trusting it unverified
    returned `master` in a `main` repo — and the caller's `master..HEAD` then
    died with `unknown revision`, the exact failure this resolver prevents."""
    def fake_run(cmd, cwd=None, check=False):
        if cmd[:2] == ["git", "symbolic-ref"]:
            return subprocess.CompletedProcess(cmd, 0, "refs/remotes/origin/master\n", "")
        if cmd[:4] == ["git", "rev-parse", "--verify", "--quiet"]:
            ref = cmd[4]
            ok = ref == "refs/heads/main"
            return subprocess.CompletedProcess(cmd, 0 if ok else 1, "abc123\n" if ok else "", "")
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    assert probe_state._base_branch() == "main"


def test_base_branch_announces_the_master_guess(tmp_repo: Path, monkeypatch, capsys):
    monkeypatch.setattr(probe_state, "_run",
                        lambda cmd, cwd=None, check=False:
                        subprocess.CompletedProcess(cmd, 1, "", ""))
    assert probe_state._base_branch() == "master"
    assert "could not resolve the base branch" in capsys.readouterr().err


def test_base_branch_handles_a_slash_containing_default_branch(tmp_repo: Path, monkeypatch):
    # `rsplit("/", 1)[-1]` would truncate `release/main` to `main`, and
    # `rev-parse --verify` on the FULL target succeeds regardless of what
    # candidate name was derived from it — so the truncated name passed every
    # check and resolved to a branch that doesn't exist.
    def fake_run(cmd, cwd=None, check=False):
        if cmd[:2] == ["git", "symbolic-ref"]:
            return subprocess.CompletedProcess(cmd, 0, "refs/remotes/origin/release/main\n", "")
        if cmd[:4] == ["git", "rev-parse", "--verify", "--quiet"] and cmd[4] == "refs/remotes/origin/release/main":
            return subprocess.CompletedProcess(cmd, 0, "abc123\n", "")
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    assert probe_state._base_branch() == "release/main"


def _real_repo(path: Path, branch: str) -> Path:
    """A real git repo (no mocks) with one commit on `branch`."""
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(path), *args], check=True,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    path.mkdir()
    git("init", "-q", "-b", branch)
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
        "--allow-empty", "-m", "init")
    return path


@pytest.mark.parametrize("case", [
    "origin_head_set", "origin_head_dangling", "only_master", "only_main",
    "detached_head", "unborn_no_branches", "no_origin_other_branch",
])
def test_base_branch_against_a_real_repo(tmp_path: Path, monkeypatch, capsys, case: str):
    """The same inputs the retired hooks-side copy was tested on, run through the
    one resolver left, against real git rather than stubbed calls."""
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(repo), *args], check=True,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")

    guess_expected = False
    if case == "unborn_no_branches":
        repo = tmp_path / "r"
        repo.mkdir()
        git("init", "-q", "-b", "trunk")
        expected, guess_expected = "master", True
    else:
        repo = _real_repo(tmp_path / "r", {
            "only_master": "master", "no_origin_other_branch": "dev",
        }.get(case, "main"))
        expected = {"only_master": "master", "no_origin_other_branch": "master"}.get(case, "main")
        guess_expected = case == "no_origin_other_branch"
        if case in ("origin_head_set", "origin_head_dangling"):
            target = "trunk" if case == "origin_head_set" else "gone"
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            if case == "origin_head_set":
                git("update-ref", "refs/remotes/origin/trunk", "HEAD")
            git("symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{target}")
            expected = "trunk" if case == "origin_head_set" else "main"
        elif case == "detached_head":
            git("checkout", "-q", "--detach")
    monkeypatch.setattr(probe_state, "REPO_ROOT", repo)
    assert probe_state._base_branch() == expected
    assert ("could not resolve the base branch" in capsys.readouterr().err) is guess_expected


def test_base_branch_is_silent_on_success(tmp_repo: Path, monkeypatch, capsys):
    # The stderr note belongs to the GUESS, not to every call.
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("git", "rev-parse", "--verify", "--quiet", "refs/heads/main"):
            subprocess.CompletedProcess([], 0, "abc123\n", ""),
    }))
    assert probe_state._base_branch() == "main"
    assert capsys.readouterr().err == ""


def test_branch_state_reports_a_failed_range(tmp_repo: Path, monkeypatch, capsys):
    """`False` reads as "no feature branch yet" and the orchestrator re-runs
    completed work — so an `unknown revision` from a wrong base must say so."""
    def fake_run(cmd, cwd=None, check=False):
        if cmd[:3] == ["git", "rev-parse", "--verify"] and cmd[-1].startswith("feature/"):
            return subprocess.CompletedProcess(cmd, 0, "abc123\n", "")
        if cmd[:2] == ["git", "rev-list"]:
            return subprocess.CompletedProcess(cmd, 128, "", "fatal: unknown revision")
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    assert probe_state._branch_state("demo") is False
    assert "unknown revision" in capsys.readouterr().err


def _git_in(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True, encoding="utf-8", errors="replace")


def _drift_merged_repo(repo: Path) -> None:
    """A feature branch holding a base-drift merge: the base gained a
    `fix: review round 1` commit, `origin/master` records it, the local `master`
    stays behind (a fetch never moves it), and `feature/demo` merged it in."""
    commit_on_branch(repo, "feature/demo", "feat: demo")
    _git_in(repo, "checkout", "-q", "-b", "base-side", "master")
    commit_on_branch(repo, "base-side", "fix: review round 1", file="base.txt")
    _git_in(repo, "update-ref", "refs/remotes/origin/master", "base-side")
    _git_in(repo, "checkout", "-q", "feature/demo")
    _git_in(repo, "merge", "-q", "--no-ff", "--no-edit", "base-side")


# requirement: change-workflow / Merged-in base commits are not counted as review rounds
def test_fix_rounds_ignores_a_review_round_merged_in_from_a_stale_local_base(
    tmp_repo: Path, monkeypatch,
):
    _drift_merged_repo(tmp_repo)
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    assert probe_state.probe("demo")["fix_rounds_applied"] == 0


# requirement: change-workflow / Merged-in base commits are not counted as review rounds
def test_fix_rounds_still_counts_the_branchs_own_round_beside_a_merged_in_one(
    tmp_repo: Path, monkeypatch,
):
    _drift_merged_repo(tmp_repo)
    commit_on_branch(tmp_repo, "feature/demo", "fix: review round 1", file="own.txt")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    assert probe_state.probe("demo")["fix_rounds_applied"] == 1


# requirement: change-workflow / Merged-in base commits are not counted as review rounds
def test_fix_rounds_uses_the_full_remote_ref_not_a_local_branch_named_like_it(
    tmp_repo: Path, monkeypatch,
):
    _drift_merged_repo(tmp_repo)
    _git_in(tmp_repo, "branch", "origin/master", "master")
    monkeypatch.setattr(probe_state, "_run", _stub_run({
        ("openspec", "status", "--change", "demo", "--json"):
            subprocess.CompletedProcess([], 1, "", ""),
    }))
    assert probe_state.probe("demo")["fix_rounds_applied"] == 0


def test_fix_rounds_reports_a_failed_range(tmp_repo: Path, monkeypatch, capsys):
    """Same hazard: `0` reads as "no fix rounds applied yet"."""
    def fake_run(cmd, cwd=None, check=False):
        if cmd[:2] == ["git", "log"]:
            return subprocess.CompletedProcess(cmd, 128, "", "fatal: unknown revision")
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    assert probe_state._fix_rounds_applied("demo") == 0
    assert "unknown revision" in capsys.readouterr().err


def test_branch_state_suppresses_the_diagnostic_when_the_tool_is_already_reported_missing(
    tmp_repo: Path, monkeypatch, capsys,
):
    # A missing tool is already surfaced via `tools_missing` — printing a
    # SECOND "range failed" diagnostic for the same root cause would be
    # confusing noise, not a new fact.
    def fake_run(cmd, cwd=None, check=False):
        if cmd[:3] == ["git", "rev-parse", "--verify"] and cmd[-1].startswith("feature/"):
            return subprocess.CompletedProcess(cmd, 0, "abc123\n", "")
        if cmd[:4] == ["git", "rev-parse", "--verify", "--quiet"] and cmd[4] == "refs/heads/main":
            return subprocess.CompletedProcess(cmd, 0, "abc123\n", "")  # base branch resolves silently
        if cmd[:2] == ["git", "rev-list"]:
            return subprocess.CompletedProcess(
                cmd, probe_state._TOOL_MISSING_RC, "", "executable not found: git")
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    assert probe_state._branch_state("demo") is False
    assert capsys.readouterr().err == ""


def test_fix_rounds_suppresses_the_diagnostic_when_the_tool_is_already_reported_missing(
    tmp_repo: Path, monkeypatch, capsys,
):
    def fake_run(cmd, cwd=None, check=False):
        if cmd[:4] == ["git", "rev-parse", "--verify", "--quiet"] and cmd[4] == "refs/heads/main":
            return subprocess.CompletedProcess(cmd, 0, "abc123\n", "")  # base branch resolves silently
        if cmd[:2] == ["git", "log"]:
            return subprocess.CompletedProcess(
                cmd, probe_state._TOOL_MISSING_RC, "", "executable not found: git")
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(probe_state, "_run", fake_run)
    assert probe_state._fix_rounds_applied("demo") == 0
    assert capsys.readouterr().err == ""


# --------------------------------------------------------------------------- #
# _resolve_branch -- the clean false negative that made the orchestrator
# redo finished work
# --------------------------------------------------------------------------- #


def test_the_configured_branch_is_used_when_it_exists(tmp_repo: Path):
    """Non-vacuity partner, and it must come first: if the fallback ran even
    when the configured name resolves, every repo would pay a `for-each-ref`
    and the suffix search could adopt a DIFFERENT branch than the one the run
    actually created."""
    commit_on_branch(tmp_repo, "feature/add-auth", "work")
    assert probe_state._resolve_branch("add-auth") == "feature/add-auth"


def test_a_branch_on_another_convention_is_found_and_announced(tmp_repo, capsys):
    """The reported bug. `_shared/references/ship.md` permits shortening a change name,
    and a convention varying its MIDDLE segment (`claude/fix/x`) cannot be
    expressed by any single prefix — so all three probes missed, `rev-parse
    --verify --quiet` exited 1 with empty stderr, and the orchestrator read
    `branch: false, pr: {open: false}, fix_rounds_applied: 0` as "nothing done
    yet". It then redoes finished work and can open a duplicate branch and PR.
    """
    commit_on_branch(tmp_repo, "claude/fix/add-auth", "work")
    assert probe_state._resolve_branch("add-auth") == "claude/fix/add-auth"
    err = capsys.readouterr().err
    assert "claude/fix/add-auth" in err, "adopting a different branch must be announced"


def test_an_ambiguous_match_refuses_to_guess(tmp_repo, capsys):
    """Committing onto the wrong one of several same-named branches is worse
    than reporting nothing, so ambiguity falls back to the configured name."""
    commit_on_branch(tmp_repo, "claude/fix/add-auth", "a")
    commit_on_branch(tmp_repo, "claude/feature/add-auth", "b")
    assert probe_state._resolve_branch("add-auth") == "feature/add-auth"
    err = capsys.readouterr().err
    assert "refusing to guess" in err


def test_a_partial_name_match_is_not_accepted(tmp_repo):
    """Matching the final path SEGMENT, not a bare `endswith`: otherwise
    `feature/hotfix-add-auth` answers for change `add-auth` and the probe
    reports against a branch belonging to different work."""
    commit_on_branch(tmp_repo, "feature/hotfix-add-auth", "unrelated")
    assert probe_state._resolve_branch("add-auth") == "feature/add-auth"


def test_no_match_at_all_is_silent_and_keeps_the_configured_name(tmp_repo, capsys):
    """The ordinary "not started yet" case must stay quiet — a note here would
    fire on every first run of every change."""
    assert probe_state._resolve_branch("add-auth") == "feature/add-auth"
    assert capsys.readouterr().err == ""
