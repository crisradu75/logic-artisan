"""Tests for check_spec_proof.py, the shipped requirement-to-proof checker.

Each test builds a throwaway git repo under tmp_path: a base commit on `main`,
then edits on top of it, so "changed since the merge-base" is a real git diff.
The marker strings the fixtures write are built as single-line f-strings so no
line of THIS file starts with a comment token followed by a marker, which the
checker (run read-only over the real repo) would otherwise read as a marker.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[4]
_SCRIPT = _REPO / ".claude" / "plugins" / "cla" / "skills" / "_shared" / "scripts" / "check_spec_proof.py"
_REAL_RUN = subprocess.run
_spec = importlib.util.spec_from_file_location("check_spec_proof", _SCRIPT)
csp = importlib.util.module_from_spec(_spec)
sys.modules["check_spec_proof"] = csp
_spec.loader.exec_module(csp)

FACTS = "cla.io/project-facts.md"
SPEC = "openspec/specs/alpha/spec.md"


def _spec_text(*reqs: tuple[str, str]) -> str:
    """A live spec: each req is (heading, body-with-scenarios)."""
    out = ["# alpha Specification", "", "## Purpose", "", "Something.", "", "## Requirements", ""]
    for heading, body in reqs:
        out += [f"### Requirement: {heading}", "", body, ""]
    return "\n".join(out)


def _delta_text(added: list[tuple[str, str]] = (), modified: list[tuple[str, str]] = ()) -> str:
    out = ["# Spec Delta", "", "## Purpose", "", "Something.", ""]
    for title, reqs in (("ADDED", added), ("MODIFIED", modified)):
        if reqs:
            out += [f"## {title} Requirements", ""]
            for heading, body in reqs:
                out += [f"### Requirement: {heading}", "", body, ""]
    return "\n".join(out)


def _scn(name: str, then: str = "it works") -> str:
    return f"#### Scenario: {name}\n\n- **WHEN** x\n- **THEN** {then}"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def _marker(kind: str, spec: str, heading: str) -> str:
    return f"# {kind}: {spec} / {heading}\ndef test_x():\n    pass\n"


def _build_repo(root: Path) -> None:
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    _git(root, "config", "commit.gpgsign", "false")
    _write(root, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(root, "tests/test_old.py", _marker("requirement", "alpha", "Old rule"))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "checkout", "-q", "-b", "feat")


@pytest.fixture
def repo(tmp_path: Path, cached_git_repo):
    """A repo whose base commit (branch main) holds one live spec with one proven requirement."""
    return cached_git_repo("check_spec_proof", _build_repo, tmp_path / "r")


def run(root: Path, capsys, *extra: str) -> tuple[int, str, str]:
    code = csp.main(["--root", str(root), "--base", "main", *extra])
    cap = capsys.readouterr()
    return code, cap.out, cap.err


NEW_REQ = ("New rule", "New SHALL.\n\n" + _scn("New case"))


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_new_requirement_with_no_proof_is_reported(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert "PROBLEM uncovered" in out and "alpha / New rule" in out
    assert "alpha / Old rule" not in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_marker_in_a_test_file_proves_it(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "tests/test_new.py", _marker("requirement", "alpha", "New rule"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "problems: 0" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_an_untracked_test_file_counts(repo, capsys):
    # Nothing is committed or added: a marker in a new file must still be read.
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "tests/untracked.py", _marker("requirement", "alpha", "New rule"))
    assert run(repo, capsys)[0] == 0


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_manual_line_in_a_touched_change_proves_it(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "openspec/changes/c1/tasks.md", "# Tasks\n\nmanual: New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "manual lines: 1" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_manual_line_in_an_untouched_change_does_not_count(repo, capsys):
    # The change dir exists at the base, so the branch never touches it.
    _git(repo, "checkout", "-q", "main")
    _write(repo, "openspec/changes/c1/tasks.md", "# Tasks\n\nmanual: New rule: old note\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c1 on main")
    _git(repo, "checkout", "-q", "-b", "feat2")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "alpha / New rule" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_manual_heading_containing_a_colon_is_matched(repo, capsys):
    heading = "Resume: partly done"
    # "Resume" is a prefix of the other heading, so only the longest match names the right one.
    _write(
        repo,
        SPEC,
        _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Resume", "Short."), (heading, "SHALL.\n\n" + _scn("c"))),
    )
    _write(repo, "tests/test_short.py", _marker("requirement", "alpha", "Resume"))
    _write(repo, "openspec/changes/c1/tasks.md", f"- [x] 1.1 manual: {heading}: a reason\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_pure_heading_rename_needs_no_new_proof(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule renamed", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(repo, "tests/test_old.py", _marker("requirement", "alpha", "Old rule renamed"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "changed requirements: 0" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_changed_body_needs_proof_again(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL, now different.\n\n" + _scn("Old case"))))
    _write(repo, "tests/test_old.py", "")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "alpha / Old rule" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_changed_scenario_changes_its_requirement(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case", then="something else"))))
    _write(repo, "tests/test_old.py", "")
    assert run(repo, capsys)[0] == 1


# requirement: spec-proof / A checker reports requirements with no proof
def test_an_active_delta_is_checked_against_its_own_changes_tasks(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "openspec/changes/c2/tasks.md", "manual: New rule: elsewhere\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "beta / New rule" in out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: New rule: here\n")
    assert run(repo, capsys)[0] == 0


# requirement: spec-proof / A checker reports requirements with no proof
def test_only_added_and_modified_sections_of_a_delta_count(repo, capsys):
    text = _delta_text(added=[NEW_REQ]) + "\n## REMOVED Requirements\n\n### Requirement: Gone\n\nReason.\n"
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", text)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: New rule: ok\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "Gone" not in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_archiving_a_delta_unchanged_asks_for_no_new_proof(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "tests/test_new.py", _marker("requirement", "beta", "New rule"))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c1")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "feat")
    _git(repo, "checkout", "-q", "-b", "arch")
    (repo / "openspec/changes/archive").mkdir()
    (repo / "openspec/changes/c1").rename(repo / "openspec/changes/archive/2026-01-01-c1")
    (repo / "tests/test_new.py").unlink()
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(NEW_REQ))
    code, out, _ = run(repo, capsys)
    # The live spec is new on this branch and its marker is gone, so it is reported;
    # the moved delta text equals the active copy at the base and adds no demand.
    problems = [line for line in out.splitlines() if line.startswith("PROBLEM")]
    assert code == 1 and len(problems) == 1 and "openspec/specs/beta/spec.md" in problems[0]
    assert "archived delta 1" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_without_a_default_branch_the_changed_rule_is_off_and_said(tmp_path, capsys):
    root = tmp_path / "plain"
    _write(root, SPEC, _spec_text(NEW_REQ))
    _write(root, "tests/t.py", "x = 1")
    code = csp.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "rule is off" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_repo_with_no_commits_turns_the_rule_off_too(tmp_path, capsys):
    root = tmp_path / "fresh"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _write(root, SPEC, _spec_text(NEW_REQ))
    _write(root, "tests/t.py", "x = 1")
    code = csp.main(["--root", str(root)])
    assert code == 0 and "rule is off" in capsys.readouterr().out


# requirement: spec-proof / A checker reports requirements with no proof
def test_the_script_runs_as_a_program_and_exits_nonzero(repo):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    r = subprocess.run([sys.executable, str(_SCRIPT), "--root", str(repo), "--base", "main"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 1 and "PROBLEM uncovered" in r.stdout


# requirement: spec-proof / A checker reports requirements with no proof
def test_the_checker_edits_nothing(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    before = subprocess.run(["git", "status", "--porcelain", "--ignored", "-uall"], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    run(repo, capsys)
    after = subprocess.run(["git", "status", "--porcelain", "--ignored", "-uall"], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    assert before == after


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_dangling_marker_names_its_file(repo, capsys):
    _write(repo, "tests/test_bad.py", _marker("requirement", "alpha", "No such rule"))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert "PROBLEM dangling: tests/test_bad.py" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_marker_naming_an_unknown_spec_dangles(repo, capsys):
    _write(repo, "tests/test_bad.py", _marker("requirement", "nope", "Old rule"))
    assert "PROBLEM dangling" in run(repo, capsys)[1]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_marker_for_an_active_delta_requirement_is_live(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "tests/test_new.py", _marker("requirement", "beta", "New rule"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_marker_naming_only_an_archived_requirement_dangles(repo, capsys):
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[("Gone rule", "Was SHALL.")]))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "archived on main")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "feat")
    _git(repo, "checkout", "-q", "-b", "next")
    _write(repo, "tests/test_gone.py", _marker("requirement", "beta", "Gone rule"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM dangling: tests/test_gone.py" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_manual_line_in_a_change_the_branch_archives_proves_a_live_requirement(repo, capsys):
    _write(repo, "openspec/changes/c1/tasks.md", "manual: Live rule: needs a run\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c1")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "feat")
    _git(repo, "checkout", "-q", "-b", "arch")
    (repo / "openspec/changes/archive").mkdir()
    (repo / "openspec/changes/c1").rename(repo / "openspec/changes/archive/2026-01-01-c1")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Live rule", "New SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


OLD_REQ = ("Old rule", "Old SHALL.\n\n" + _scn("Old case"))
ARCH_A = "openspec/changes/archive/2026-01-01-a/specs/alpha/spec.md"
ARCH_B = "openspec/changes/archive/2026-01-02-b/specs/alpha/spec.md"


def _removed_text(*headings: str, renamed: tuple[str, str] | None = None, then: str = "") -> str:
    """A delta that removes `headings` (and renames FROM -> TO), followed by `then` (more delta sections)."""
    out = ["# Spec Delta", ""]
    if headings:
        out += ["## REMOVED Requirements", ""]
        for h in headings:
            out += [f"### Requirement: {h}", "", "**Reason**: rewritten", "", "**Migration**: none", ""]
    if renamed:
        out += ["## RENAMED Requirements", "", f"- FROM: `### Requirement: {renamed[0]}`", f"- TO: `### Requirement: {renamed[1]}`", ""]
    return "\n".join(out) + then


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_requirement_one_archived_change_adds_and_another_removes_needs_no_proof(repo, capsys):
    # Both changes are archived on this branch; the live spec ends as it was at the base.
    _write(repo, ARCH_A, _delta_text(added=[NEW_REQ]))
    _write(repo, ARCH_B, _removed_text("New rule"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "New rule" not in out
    assert "changed requirements: 0" in out and "1 more in archived deltas need no proof" in out


REWRITE = ("Newer rule", "Newer SHALL.\n\n" + _scn("New case"))


# requirement: spec-proof / A checker reports requirements with no proof
@pytest.mark.parametrize(
    "later",
    [
        _removed_text("New rule", then="\n" + _delta_text(added=[REWRITE])),  # a REMOVED+ADDED rewrite
        _removed_text(renamed=("New rule", "Newer rule"), then="\n## MODIFIED Requirements\n\n### Requirement: Newer rule\n\nNewer SHALL.\n\n" + _scn("New case") + "\n"),
    ],
    ids=["removed-and-added", "renamed-and-modified"],
)
def test_add_then_rewrite_on_one_branch_asks_proof_for_the_final_heading_only(repo, capsys, later):
    _write(repo, ARCH_A, _delta_text(added=[NEW_REQ]))
    _write(repo, ARCH_B, later)
    _write(repo, SPEC, _spec_text(OLD_REQ, REWRITE))
    code, out, _ = run(repo, capsys)
    problems = [line for line in out.splitlines() if line.startswith("PROBLEM")]
    assert code == 1 and problems and all("alpha / Newer rule" in p for p in problems), out
    assert "alpha / New rule" not in out
    _write(repo, "tests/test_newer.py", _marker("requirement", "alpha", "Newer rule"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports requirements with no proof
def test_add_then_modify_under_the_same_heading_still_needs_proof(repo, capsys):
    _write(repo, ARCH_A, _delta_text(added=[NEW_REQ]))
    changed = ("New rule", "New SHALL, changed.\n\n" + _scn("New case"))
    _write(repo, ARCH_B, _delta_text(modified=[changed]))
    _write(repo, SPEC, _spec_text(OLD_REQ, changed))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM uncovered" in out and "alpha / New rule" in out
    assert "need no proof" not in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_plain_archived_add_still_needs_proof(repo, capsys):
    _write(repo, ARCH_A, _delta_text(added=[NEW_REQ]))
    _write(repo, SPEC, _spec_text(OLD_REQ, NEW_REQ))
    code, out, _ = run(repo, capsys)
    assert code == 1 and f"PROBLEM uncovered: {ARCH_A}: alpha / New rule" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_an_archived_add_missing_from_the_live_spec_with_no_removal_is_still_reported(repo, capsys):
    # An archive that never reached the live spec is not a removal: nothing on the branch removed the rule.
    _write(repo, ARCH_A, _delta_text(added=[NEW_REQ]))
    _write(repo, ARCH_B, _removed_text("Another rule"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and f"PROBLEM uncovered: {ARCH_A}: alpha / New rule" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_removal_in_another_spec_does_not_excuse_the_heading(repo, capsys):
    _write(repo, ARCH_A, _delta_text(added=[NEW_REQ]))
    _write(repo, "openspec/changes/archive/2026-01-02-b/specs/beta/spec.md", _removed_text("New rule"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and f"PROBLEM uncovered: {ARCH_A}: alpha / New rule" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_scenario_a_later_archived_change_drops_needs_no_proof(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, ARCH_A, _delta_text(added=[("New rule", "New SHALL.\n\n" + _scn("First case"))]))
    _write(repo, ARCH_B, _delta_text(modified=[("New rule", "New SHALL.\n\n" + _scn("Second case"))]))
    _write(repo, SPEC, _spec_text(OLD_REQ, ("New rule", "New SHALL.\n\n" + _scn("Second case"))))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "alpha / Second case" in out
    assert "First case" not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_marker_in_a_markdown_file_is_not_a_marker(repo, capsys):
    _write(repo, "docs/guide.md", _marker("requirement", "nope", "Nothing"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_other_comment_tokens_are_read(repo, capsys):
    _write(repo, "web/a.js", "// requirement: nope / Nothing\n")
    _write(repo, "web/b.sql", "-- requirement: nope / Other\n")
    _write(repo, "web/c.css", "/* requirement: nope / Third */\n")
    out = run(repo, capsys)[1]
    assert out.count("PROBLEM dangling") == 3


# requirement: spec-proof / A checker reports proof that points at nothing
def test_tests_glob_limits_the_scan(repo, capsys):
    _write(repo, "other/test_bad.py", _marker("requirement", "alpha", "No such rule"))
    assert run(repo, capsys, "--tests", "tests/*")[0] == 0
    assert run(repo, capsys, "--tests", "other/*")[0] == 1


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_manual_line_naming_nothing_in_an_active_change_dangles(repo, capsys):
    _write(repo, "openspec/changes/c1/tasks.md", "manual: Made up: because\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM dangling: openspec/changes/c1/tasks.md" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_manual_line_in_an_archived_change_is_left_alone(repo, capsys):
    _write(repo, "openspec/changes/archive/2026-01-01-c0/tasks.md", "manual: Long gone: renamed since\n")
    assert run(repo, capsys)[0] == 0


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_template_placeholder_line_is_not_a_note(repo, capsys):
    _write(repo, "openspec/changes/c1/tasks.md", "manual: <heading>: <reason>\n")
    assert run(repo, capsys)[0] == 0


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_repeated_requirement_heading_is_reported(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "A."), ("Old rule", "B.")))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM repeated: openspec/specs/alpha/spec.md" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_heading_repeated_across_added_and_modified_is_reported(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ], modified=[NEW_REQ]))
    assert "PROBLEM repeated" in run(repo, capsys)[1]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_headings_inside_a_code_fence_are_not_requirements(repo, capsys):
    body = "SHALL.\n\n```\n### Requirement: Fenced\n```\n"
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Real", body)))
    _write(repo, "tests/test_r.py", _marker("requirement", "alpha", "Real"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "Fenced" not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_an_empty_corpus_exits_two(tmp_path, capsys):
    root = tmp_path / "empty"
    root.mkdir()
    code = csp.main(["--root", str(root)])
    err = capsys.readouterr().err
    assert code == 2 and "no spec files" in err


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_no_facts_line_means_requirement(repo, capsys):
    out = run(repo, capsys)[1]
    assert "granularity: requirement (default" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_scenario_repo_reports_an_unproven_scenario(repo, capsys):
    _write(repo, FACTS, "# Facts\n\n- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case") + "\n\n" + _scn("Added case"))))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert "alpha / Added case" in out and "alpha / Old rule" not in out
    assert "granularity: scenario" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_scenario_marker_proves_a_scenario_and_a_requirement_marker_is_the_wrong_kind(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case") + "\n\n" + _scn("Added case"))))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "Added case"))
    assert run(repo, capsys)[0] == 0
    _write(repo, "tests/test_wrong.py", _marker("requirement", "alpha", "Old rule"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "this repo proves per scenario" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_requirement_repo_rejects_the_retired_scenario_marker(repo, capsys):
    _write(repo, "tests/test_old2.py", _marker("scenario", "alpha", "Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "this repo proves per requirement" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_repeated_scenario_heading_is_reported_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, SPEC, _spec_text(("One", _scn("Same")), ("Two", _scn("Same", then="y"))))
    repeated = [p for p in _problems(run(repo, capsys)[1]) if "PROBLEM repeated" in p]
    # One line, the per-file one: the cross-file check leaves a heading one file repeats to that file's line.
    assert repeated == [f"PROBLEM repeated: {SPEC}: heading 'Same' appears 2 times"], repeated


DELTA = "openspec/changes/c1/specs/alpha/spec.md"


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_scenario_heading_under_two_requirements_in_two_files_is_reported(repo, capsys):
    """Issue #457: proof is keyed by (spec, scenario heading), so a marker for `Old rule / Old case` also proved the
    `Old case` a delta adds under `New rule`. Neither file repeats the heading, so the per-file check missed it."""
    _scenario_repo(repo, ("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(repo, DELTA, _delta_text(added=[("New rule", "New SHALL.\n\n" + _scn("Old case", then="other"))]))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    repeated = [p for p in _problems(out) if "PROBLEM repeated" in p]
    assert code == 1 and len(repeated) == 1, out
    assert (
        "PROBLEM repeated: alpha: scenario 'Old case' sits under more than one requirement "
        f"('New rule' in {DELTA}; 'Old rule' in {SPEC})"
    ) in repeated[0]


_RENAME = "## RENAMED Requirements\n\n{b}FROM: `### Requirement: Old rule`\n{b}TO: `### Requirement: Renamed rule`\n\n"
_MOD_RENAMED = "## MODIFIED Requirements\n\n### Requirement: Renamed rule\n\nOld SHALL.\n\n" + _scn("Old case") + "\n\n"
_ADD_NEW = "## ADDED Requirements\n\n### Requirement: New rule\n\nN SHALL.\n\n" + _scn("Old case", then="other") + "\n"
_LIVE_OLD = (("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Kept", "K SHALL.\n\n" + _scn("Kept case")))


C2 = "openspec/changes/c2/specs/alpha/spec.md"


@pytest.mark.parametrize(
    "deltas",
    [
        {DELTA: _RENAME.format(b="- ") + _MOD_RENAMED},
        {DELTA: _RENAME.format(b="* ") + _MOD_RENAMED},
        {DELTA: _RENAME.format(b="") + _MOD_RENAMED},
        {DELTA: "## REMOVED Requirements\n\n### Requirement: Old rule\n\n**Reason**: moved\n\n" + _ADD_NEW},
        {DELTA: "## REMOVED Requirements\n\n- `### Requirement: Old rule`\n\n" + _ADD_NEW},
        {DELTA: "## MODIFIED Requirements\n\n### Requirement: Old rule\n\nOld SHALL.\n\n" + _scn("Other case") + "\n\n" + _ADD_NEW},
        # c2 builds on c1's rename: judged against the live spec alone it is not safe to place, so it is skipped.
        {DELTA: _RENAME.format(b="- "), C2: _MOD_RENAMED},
        # c2 modifies the requirement c1 adds in place of the one it removes.
        {DELTA: "## REMOVED Requirements\n\n### Requirement: Old rule\n\n**Reason**: moved\n\n" + _ADD_NEW,
         C2: _ADD_NEW.replace("## ADDED", "## MODIFIED")},
        # c2 removes the requirement c1 adds and moves `Old case` on again: after both, one requirement holds it.
        {DELTA: "## REMOVED Requirements\n\n### Requirement: Old rule\n\n**Reason**: moved\n\n" + _ADD_NEW,
         C2: "## REMOVED Requirements\n\n### Requirement: New rule\n\n**Reason**: moved\n\n" + _ADD_NEW.replace("New rule", "Newest rule")},
        # A rename onto live `Kept`, which the delta keeps, is a collision OpenSpec rejects: not guessed at.
        {DELTA: "## RENAMED Requirements\n\n- FROM: `### Requirement: Old rule`\n- TO: `### Requirement: Kept`\n\n"
         + _ADD_NEW.replace("Old case", "Kept case")},
    ],
    ids=["renamed", "renamed-star-bullet", "renamed-no-bullet", "removed", "removed-bullet", "moved-by-modified",
         "modifies-another-changes-rename", "modifies-another-changes-addition", "removes-another-changes-addition",
         "rename-collides-with-live"],
)
# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_requirement_a_delta_replaces_does_not_share_its_scenario(repo, capsys, deltas):
    # Archiving the delta leaves `Old case` under one requirement only, so the live copy is not a second one.
    _scenario_repo(repo, *_LIVE_OLD)
    for rel, text in deltas.items():
        _write(repo, rel, "# Spec Delta\n\n" + text)
    _write(repo, "tests/test_old.py", "".join(_marker("scenario", "alpha", s) for s in ("Old case", "Kept case", "Other case")))
    code, out, _ = run(repo, capsys)
    assert "PROBLEM repeated" not in out, out


@pytest.mark.parametrize(
    "deltas, where",
    [
        # Renamed with no MODIFIED block: the scenario moves with the name, so it still clashes with the ADDED copy.
        ({DELTA: _RENAME.format(b="- ") + _ADD_NEW}, f"'New rule' in {DELTA}; 'Renamed rule' in {SPEC}"),
        ({DELTA: _RENAME.format(b="* ") + _ADD_NEW}, f"'New rule' in {DELTA}; 'Renamed rule' in {SPEC}"),
        ({DELTA: _RENAME.format(b="") + _ADD_NEW}, f"'New rule' in {DELTA}; 'Renamed rule' in {SPEC}"),
        # A rename shown inside a code fence is an example, not an operation.
        ({DELTA: "## RENAMED Requirements\n\n```\n- FROM: `### Requirement: Old rule`\n- TO: `### Requirement: New rule`\n```\n\n" + _ADD_NEW},
         f"'New rule' in {DELTA}; 'Old rule' in {SPEC}"),
        # c1 removing `Old rule` does not hide it from c2, which leaves it in place.
        ({DELTA: "## REMOVED Requirements\n\n### Requirement: Old rule\n\n**Reason**: gone\n",
          C2: _ADD_NEW},
         f"'New rule' in {C2}; 'Old rule' in {SPEC}"),
        # One file repeating the heading does not hide the live copy.
        ({DELTA: _ADD_NEW + "\n### Requirement: Newer rule\n\nN SHALL.\n\n" + _scn("Old case", then="third") + "\n"},
         f"'New rule' in {DELTA}; 'Newer rule' in {DELTA}; 'Old rule' in {SPEC}"),
    ],
    ids=["renamed-without-modified", "renamed-without-modified-star-bullet", "renamed-without-modified-no-bullet",
         "fenced-rename", "removed-by-another-change", "one-file-repeats-plus-live"],
)
# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_scenario_heading_two_requirements_will_hold_is_reported(repo, capsys, deltas, where):
    _scenario_repo(repo, *_LIVE_OLD)
    for rel, text in deltas.items():
        _write(repo, rel, "# Spec Delta\n\n" + text)
    _write(repo, "tests/test_old.py", "".join(_marker("scenario", "alpha", s) for s in ("Old case", "Kept case", "Shared case")))
    code, out, _ = run(repo, capsys)
    assert code == 1 and f"sits under more than one requirement ({where})" in out, out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_heading_one_delta_file_repeats_is_reported_once_by_that_file(repo, capsys):
    # Every copy sits in one file, so that file's own `repeated` line reports it and the cross-file check adds none.
    _scenario_repo(repo, ("Kept", "K SHALL.\n\n" + _scn("Kept case")))
    _write(repo, DELTA, "# Spec Delta\n\n" + _ADD_NEW + "\n### Requirement: Newer rule\n\nN SHALL.\n\n" + _scn("Old case", then="third") + "\n")
    _write(repo, "tests/test_old.py", "".join(_marker("scenario", "alpha", s) for s in ("Kept case", "Old case")))
    repeated = [p for p in _problems(run(repo, capsys)[1]) if "PROBLEM repeated" in p]
    assert len(repeated) == 1 and "sits under more than one requirement" not in repeated[0], repeated


@pytest.mark.parametrize(
    "line",
    [
        "- Test proof granularity: per-scenario",
        "- Test proof granularity: Scenario",
        "- Test proof granularity:",
        "* Test proof granularity: scenario",
        "- test proof granularity: scenario",
        "- **Test proof granularity**: scenario",
        "Test proof granularity: scenario",
        "- Test proof granularity: scenario # note",
    ],
)
# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_malformed_facts_line_exits_two_and_names_it(repo, capsys, line):
    _write(repo, FACTS, f"# Facts\n\n{line}\n")
    code, out, err = run(repo, capsys)
    assert code == 2 and not out
    assert f"{FACTS}:3" in err and "requirement" in err and "scenario" in err


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_repeated_facts_line_exits_two(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n- Test proof granularity: requirement\n")
    code, _, err = run(repo, capsys)
    assert code == 2 and "lines 1, 2" in err


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_prose_that_mentions_the_phrase_mid_line_is_not_the_fact(repo, capsys):
    _write(repo, FACTS, "The Test proof granularity fact is set below.\n\n- Test proof granularity: requirement\n")
    out = run(repo, capsys)[1]
    assert f"granularity: requirement ({FACTS}:3)" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_this_repos_facts_line_and_cla_setup_agree_with_the_checker():
    mode, source = csp.read_granularity(_REPO)
    assert mode == "requirement" and source == f"{FACTS}:{_line_of(_REPO / FACTS)}"
    setup = (_REPO / ".claude" / "plugins" / "cla" / "skills" / "cla-setup" / "references" / "facts-file.md").read_text(encoding="utf-8")
    assert "`- Test proof granularity: requirement`" in setup and "`- Test proof granularity: scenario`" in setup


def _line_of(path: Path) -> int:
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("- Test proof granularity:"):
            return n
    raise AssertionError("no facts line")


# requirement: spec-proof / Half-proven and waiting requirements are counted apart
def test_a_prompt_half_with_a_marker_is_accepted_and_counted_apart(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "tests/test_new.py", _marker("requirement", "alpha", "New rule"))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: New rule: the skill step (prompt half)\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "manual lines: 1 (prompt half: 1)" in out


# requirement: spec-proof / Half-proven and waiting requirements are counted apart
def test_a_prompt_half_without_a_marker_is_reported(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: New rule: the skill step (prompt half)\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM prompt-half" in out and "PROBLEM uncovered" not in out


# requirement: spec-proof / Half-proven and waiting requirements are counted apart
def test_a_waiting_line_covers_a_changed_requirement_and_is_counted(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "openspec/changes/c1/tasks.md", "- [ ] 3.1 waiting: New rule: waiting on PR B (FIX 2)\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "waiting lines: 1 (covering a changed requirement: 1)" in out


# requirement: spec-proof / Half-proven and waiting requirements are counted apart
def test_a_waiting_line_in_an_archived_change_is_reported(repo, capsys):
    _write(repo, "openspec/changes/archive/2026-01-01-c0/tasks.md", "waiting: Old rule: waiting on PR B\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM waiting" in out and "archived but still waiting" in out


# requirement: spec-proof / Half-proven and waiting requirements are counted apart
def test_a_waiting_line_beside_a_proven_requirement_is_reported(repo, capsys):
    _write(repo, "openspec/changes/c1/tasks.md", "waiting: Old rule: waiting on PR B\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "already proven" in out


# requirement: spec-proof / Half-proven and waiting requirements are counted apart
def test_a_waiting_line_for_an_unproven_requirement_is_not_reported_when_unchanged(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "openspec/changes/c1/tasks.md", "waiting: New rule: later\n")
    out = run(repo, capsys)[1]
    assert "PROBLEM waiting" not in out


def test_counts_are_printed(repo, capsys):
    out = run(repo, capsys)[1]
    for label in ("granularity:", "specs:", "markers:", "manual lines:", "waiting lines:", "repo-wide coverage (information only): 1/1", "problems: 0"):
        assert label in out


def test_validate_is_skipped_and_said_when_the_cli_is_absent(repo, capsys, monkeypatch):
    monkeypatch.setattr(csp.shutil, "which", lambda name: None)
    code, out, _ = run(repo, capsys, "--validate")
    assert code == 0 and "validate: skipped" in out


def test_validate_failure_is_a_problem(repo, capsys, monkeypatch):
    # Only openspec's lookup is faked: git resolves through `shutil.which` too (in `_proc.run`).
    real_which = shutil.which
    monkeypatch.setattr(csp.shutil, "which", lambda name: sys.executable if name == "openspec" else real_which(name))
    monkeypatch.setattr(
        csp.subprocess, "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, stdout="bad spec\n", stderr="") if cmd[0] == sys.executable else _REAL_RUN(cmd, **kw),
    )
    code, out, _ = run(repo, capsys, "--validate")
    assert code == 1 and "PROBLEM validate" in out and "bad spec" in out


# requirement: spec-proof / A checker reports requirements with no proof
def test_an_unresolvable_explicit_base_exits_two_not_zero(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    code = csp.main(["--root", str(repo), "--base", "mian"])
    cap = capsys.readouterr()
    assert code == 2 and "mian" in cap.err and not cap.out


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_base_with_no_common_history_exits_two(repo, capsys):
    _git(repo, "checkout", "-q", "--orphan", "other")
    _write(repo, "z.txt", "z")
    _git(repo, "add", "z.txt")
    _git(repo, "commit", "-q", "-m", "unrelated")
    _git(repo, "checkout", "-q", "feat")
    code = csp.main(["--root", str(repo), "--base", "other"])
    assert code == 2 and "merge-base" in capsys.readouterr().err


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_root_below_the_repo_top_still_compares_with_the_base(repo, capsys):
    sub = repo / "pkg"
    _write(repo, "pkg/" + SPEC, _spec_text(("Old rule", "Old SHALL.")))
    _write(repo, "pkg/tests/t.py", "x = 1")  # Old rule carries no marker: only an unchanged verdict spares it
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "pkg")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "feat")
    _git(repo, "checkout", "-q", "-b", "feat3")
    _write(repo, "pkg/" + SPEC, _spec_text(("Old rule", "Old SHALL."), NEW_REQ))
    code = csp.main(["--root", str(sub), "--base", "main"])
    out = capsys.readouterr().out
    assert code == 1 and "alpha / New rule" in out and "alpha / Old rule" not in out
    # A COMMITTED tasks.md is only seen through `git diff`, whose paths must be relative to the root.
    _write(repo, "pkg/openspec/changes/c1/tasks.md", "manual: New rule: ok\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "tasks")
    assert csp.main(["--root", str(sub), "--base", "main"]) == 0, capsys.readouterr().out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_specs_that_parse_to_nothing_exit_two(repo, capsys):
    _write(repo, SPEC, "# alpha\n\n## Purpose\n\nx\n\n## Notes\n\n### Requirement: Hidden\n\nSHALL.\n")
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2 and "no requirement parsed" in capsys.readouterr().err


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_requirements_heading_with_a_suffix_is_still_read(repo, capsys):
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ).replace("## Requirements", "## Requirements (v2)")
    _write(repo, SPEC, text)
    assert "alpha / New rule" in run(repo, capsys)[1]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_test_file_in_another_encoding_is_still_scanned(repo, capsys):
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_latin.py").write_bytes("# caf\xe9\n# requirement: alpha / No such rule\n".encode("latin-1"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM dangling: tests/test_latin.py" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_binary_file_is_skipped_and_named(repo, capsys):
    (repo / "tests" / "blob.dat").write_bytes(b"\0\1\2# requirement: alpha / X\n")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "skipped 1 binary: tests/blob.dat" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_tests_glob_that_matches_nothing_exits_two(repo, capsys):
    code, _, err = run(repo, capsys, "--tests", "nope/*")
    assert code == 2 and "matched nothing" in err


# requirement: spec-proof / A checker reports proof that points at nothing
@pytest.mark.parametrize("line", ["# requirement: Alpha / Old rule", "# requirement: alpha/Old rule", "# requirement: my_spec / Old rule"])
def test_a_marker_that_misses_the_format_is_reported_not_dropped(repo, capsys, line):
    _write(repo, "tests/test_bad.py", line + "\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "looks like a marker" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_repeat_inside_an_archived_delta_is_not_reported(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[("A", _scn("Same")), ("B", _scn("Same"))]))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "archived with a repeat")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "feat")
    _git(repo, "checkout", "-q", "-b", "next")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_byte_order_mark_does_not_hide_the_facts_line(repo, capsys):
    (repo / "cla.io").mkdir()
    (repo / FACTS).write_bytes(b"\xef\xbb\xbf- Test proof granularity: scenario\n")
    assert "granularity: scenario" in run(repo, capsys)[1]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
@pytest.mark.parametrize("line", ["1. Test proof granularity: scenario", "> - Test proof granularity: scenario"])
def test_a_numbered_or_quoted_facts_line_is_malformed(repo, capsys, line):
    _write(repo, FACTS, line + "\n")
    assert run(repo, capsys)[0] == 2


def test_an_unexpected_crash_exits_two_not_one(repo, capsys, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(csp, "check", boom)
    code, _, err = run(repo, capsys)
    assert code == 2 and "RuntimeError" in err


CONFIG = "openspec/config.yaml"


def _config(root: Path, chars: str = "500 characters or fewer", scn: str = "at most 3 scenarios", reqs: str = "at most 8 requirements") -> None:
    rule = "Write each requirement as one sentence of " + chars + ", with " + scn + ". A spec holds " + reqs + "."
    _write(
        root,
        CONFIG,
        "schema: spec-driven\n\nrules:\n  proposal:\n    - Keep it short, at most 2 scenarios of prose.\n  specs:\n    - \""
        + rule
        + "\"\n    - Another rule.\n  tasks:\n    - Keep tasks at most 99 requirements long.\n",
    )


_BUDGET_CONFIG = (
    "rules:\n  proposal:\n    - \"Budget: at most {reqs} requirements across all its specs and at most {words} words in total.\"\n"
    "  specs:\n    - \"One sentence of 500 characters or fewer, with at most 3 scenarios.\"\n"
)


def _budget_problems(root: Path, capsys) -> tuple[int, str]:
    code, out, _ = run(root, capsys)
    return code, "\n".join(line for line in out.splitlines() if line.startswith("PROBLEM budget"))


def _change(root: Path, name: str, n_reqs: int, filler_words: int = 0) -> None:
    adds = [(f"R{i}", "SHALL.\n\n" + _scn(f"S{i}")) for i in range(n_reqs)]
    _write(root, f"openspec/changes/{name}/specs/beta/spec.md", _delta_text(added=adds))
    _write(root, f"openspec/changes/{name}/tasks.md", "manual: beta / R0: ok\n" + "\n".join(f"manual: beta / R{i}: ok" for i in range(n_reqs)) + "\n")
    if filler_words:
        _write(root, f"openspec/changes/{name}/proposal.md", "word " * filler_words)


def _fmt(root: Path, capsys) -> tuple[int, str]:
    code, out, _ = run(root, capsys)
    return code, "\n".join(line for line in out.splitlines() if line.startswith("PROBLEM format"))


FOUR = ("Four", "SHALL.\n\n" + "\n\n".join(_scn(f"S{i}", then=f"t{i}") for i in range(4)))


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_requirement_with_too_many_scenarios_is_reported(repo, capsys):
    _config(repo)
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), FOUR))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "alpha/spec.md" in fmt and "'Four' has 4 scenarios, the limit is 3" in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_repo_with_different_limits_is_held_to_its_own(repo, capsys):
    _config(repo, scn="at most 5 scenarios")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), FOUR))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "scenarios 5" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_long_statement_is_reported_and_scenario_text_does_not_count(repo, capsys):
    _config(repo, chars="80 characters or fewer")
    long_stmt = "word " * 30
    ok = ("Fine", "Short SHALL.\n\n" + _scn("A", then="x " * 100))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Long", long_stmt + "\n\n" + _scn("B")), ok))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Long") + _marker("requirement", "alpha", "Fine"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "'Long' states 149 characters" in fmt and "'Fine'" not in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_spec_with_too_many_requirements_is_reported(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Two", "B."), ("Three", "C.")))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Two") + _marker("requirement", "alpha", "Three"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "3 requirements, the limit is 2" in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_delta_is_held_to_the_requirement_limits_but_an_archived_delta_is_not(repo, capsys):
    _config(repo)
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[FOUR]))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[FOUR]))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: Four: ok\n")
    code, fmt = _fmt(repo, capsys)
    assert "openspec/changes/c1/specs/beta/spec.md" in fmt and "archive" not in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_limit_the_config_does_not_state_is_not_enforced_and_is_named(repo, capsys):
    _config(repo, scn="a modest number of scenarios")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Long", "word " * 200 + "\n\n" + _scn("B"))))
    _write(repo, "tests/test_long.py", _marker("requirement", "alpha", "Long"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'Long' states" in out
    assert "not enforced, not found: scenarios" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_config_with_no_per_spec_cap_names_none_as_missing(repo, capsys):
    # The per-spec requirement cap is retired: a config without it is complete, not short of a limit.
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="6,000"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "not enforced" not in out
    assert csp.read_format_limits(repo) == ({"chars": 500, "scenarios": 3}, [])


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_the_budget_sentence_is_not_read_as_a_per_spec_cap(repo):
    # Under `specs:` itself, where the per-spec reader looks, the budget still is not a per-spec cap.
    _write(repo, CONFIG, "rules:\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios, at most 1 requirements across all its specs.\"\n")
    assert csp.read_format_limits(repo) == ({"chars": 500, "scenarios": 3}, [])
    assert csp.read_change_budget(repo) == ({"requirements": 1}, {})


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_no_config_means_no_limits_and_the_output_says_so(repo, capsys):
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "not enforced, not found: chars, scenarios, requirements" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_limits_come_from_the_specs_rules_only(repo):
    # The fixture's proposal and tasks groups use the same words with other numbers.
    _config(repo)
    limits, missing = csp.read_format_limits(repo)
    assert limits == {"chars": 500, "scenarios": 3, "requirements": 8} and not missing


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_this_repos_config_states_its_limits_and_its_specs_meet_them():
    limits, missing = csp.read_format_limits(_REPO)
    assert set(limits) == {"chars", "scenarios"} and not missing
    files = csp._spec_files(_REPO, "requirement")
    assert csp.check_format(files, limits) == []


# requirement: spec-proof / A checker reports proof that points at nothing
def test_prose_that_starts_like_a_marker_is_not_one(repo, capsys):
    prose = "# scenario: empty input returns []\n// requirement: must be positive\n * scenario: user not logged in\n"
    _write(repo, "tests/test_prose.py", prose + "# requirement: <spec> / <heading>\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports proof that points at nothing
@pytest.mark.parametrize(
    "line",
    ["<!-- requirement: Alpha / Old rule -->", "# Requirement: alpha / Old rule", "# requirement:alpha/Old rule", "<!-- requirement: alpha/Rejects <empty> input -->"],
)
def test_near_miss_markers_including_html_comments_are_reported(repo, capsys, line):
    _write(repo, "web/page.html", line + "\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "looks like a marker" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_utf16_test_file_is_scanned_not_skipped(repo, capsys):
    (repo / "tests" / "t.ps1").write_bytes("# requirement: alpha / No such rule\r\n".encode("utf-16"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM dangling: tests/t.ps1" in out and "skipped" not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_repo_git_refuses_is_an_error_not_a_non_repo(tmp_path, capsys):
    root = tmp_path / "broken"
    _write(root, SPEC, _spec_text(NEW_REQ))
    _write(root, "tests/t.py", "x = 1")
    (root / ".git").mkdir()  # git cannot read this, as with a dubious-ownership refusal
    code = csp.main(["--root", str(root)])
    assert code == 2 and "git refused" in capsys.readouterr().err


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_delta_with_requirements_under_no_delta_heading_is_reported(repo, capsys):
    text = "# Spec Delta\n\n## Requirements\n\n### Requirement: Lost\n\nSHALL.\n"
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", text)
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM empty: openspec/changes/c1/specs/beta/spec.md" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_removed_only_delta_is_not_empty(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", "## REMOVED Requirements\n\n### Requirement: Gone\n\n**Migration**: x\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_live_spec_with_no_unit_is_reported_even_when_others_parse(repo, capsys):
    _write(repo, "openspec/specs/beta/spec.md", "# beta\n\n## Notes\n\n### Requirement: Hidden\n\nSHALL.\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM empty: openspec/specs/beta/spec.md" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_archived_deltas_alone_do_not_satisfy_the_corpus_check(tmp_path, capsys):
    root = tmp_path / "arch"
    _write(root, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(root, "tests/t.py", "x = 1")
    code = csp.main(["--root", str(root)])
    assert code == 2 and "live spec or active delta" in capsys.readouterr().err


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_fetched_origin_with_no_local_commit_turns_the_rule_off(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    _git(src, "init", "-q", "-b", "main")
    _git(src, "config", "user.email", "t@example.com")
    _git(src, "config", "user.name", "t")
    _git(src, "config", "commit.gpgsign", "false")
    _write(src, "a.txt", "a")
    _git(src, "add", "-A")
    _git(src, "commit", "-q", "-m", "a")
    root = tmp_path / "unborn"
    root.mkdir()
    _git(root, "init", "-q", "-b", "work")
    _git(root, "remote", "add", "origin", str(src))
    _git(root, "fetch", "-q", "origin")
    _write(root, SPEC, _spec_text(NEW_REQ))
    _write(root, "tests/t.py", "x = 1")
    code = csp.main(["--root", str(root)])
    assert code == 0 and "no commit on HEAD yet" in capsys.readouterr().out


def test_a_crash_prints_its_traceback(repo, capsys, monkeypatch):
    monkeypatch.setattr(csp, "check", lambda *a, **k: 1 / 0)
    code, _, err = run(repo, capsys)
    assert code == 2 and "Traceback" in err and "ZeroDivisionError" in err


def _raw_config(root: Path, text: str) -> None:
    _write(root, CONFIG, text)


_RULE = "Each requirement is one sentence of 500 characters or fewer with at most 3 scenarios, and a spec holds at most 8 requirements."


# requirement: spec-proof / A checker reports specs over the repo's format limits
@pytest.mark.parametrize(
    "text",
    [
        f"rules:\n  specs:\n  - \"{_RULE}\"\n",  # list items at the key's own indent
        f"rules:\n    specs:\n      - \"{_RULE}\"\n",  # four-space indent
        f"rules:\n  specs: |\n    {_RULE}\n",  # block scalar
        f"rules:\n  specs:  # format\n    - \"{_RULE}\"\n",
        f"other:\n  specs:\n    - x\nrules:\n  specs:\n    - \"{_RULE}\"\n",  # an earlier `specs:` under another key
        f"rules:\n  specs:\n    - \"At most 3 scenarios, 500 characters or less, no more than 8 requirements.\"\n",
        f"rules:\r\n  specs:\r\n    - \"{_RULE}\"\r\n",
    ],
)
def test_the_limits_are_read_from_any_valid_layout_of_rules_specs(repo, text):
    _raw_config(repo, text)
    assert csp.read_format_limits(repo) == ({"chars": 500, "scenarios": 3, "requirements": 8}, [])


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_yml_config_is_read_for_the_change_budget_too(repo):
    # The budget reader has its own config lookup; a repo with only config.yml must not read as
    # "no budget stated, none enforced".
    _write(repo, "openspec/config.yml",
           "rules:\n  proposal:\n    - \"at most 7 requirements across all its specs and at most 900 words in total.\"\n")
    assert csp.read_change_budget(repo) == ({"requirements": 7, "words": 900}, {})


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_yml_config_is_read_too(repo):
    _write(repo, "openspec/config.yml", f"rules:\n  specs:\n    - \"{_RULE}\"\n")
    assert csp.read_format_limits(repo)[0]["scenarios"] == 3


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_rules_without_a_specs_group_state_no_limits(repo):
    _raw_config(repo, "rules:\n  tasks:\n    - at most 3 scenarios\n")
    assert csp.read_format_limits(repo) == ({}, ["chars", "scenarios", "requirements"])


# requirement: spec-proof / A checker reports specs over the repo's format limits
@pytest.mark.parametrize("sentence", ["Keep it plain.", "Each spec holds a modest number of requirements."])
def test_a_specs_group_that_states_no_limit_is_an_error(repo, capsys, sentence):
    _raw_config(repo, f"rules:\n  specs:\n    - \"{sentence}\"\n")
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2 and "states none of the format limits" in capsys.readouterr().err


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_limit_given_in_words_the_reader_does_not_know_is_an_error(repo, capsys):
    _raw_config(repo, "rules:\n  specs:\n    - \"500 characters or fewer, at most three scenarios, at most 8 requirements.\"\n")
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2 and "scenarios in wording" in capsys.readouterr().err


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_delta_is_counted_with_the_live_spec_it_will_join(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Second", "B.")))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Second"))
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "tests/test_n.py", _marker("requirement", "alpha", "New rule"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "openspec/changes/c1/specs/alpha/spec.md: 3 requirements" in fmt
    removal = "\n## REMOVED Requirements\n\n### Requirement: Second\n\n**Migration**: x\n"
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]) + removal)
    assert _fmt(repo, capsys)[1] == ""
    # A requirement the delta only MODIFIES does not grow the spec.
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(modified=[("Second", "B, changed.")]))
    assert _fmt(repo, capsys)[1] == ""


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_fence_in_a_statement_does_not_end_it_and_a_subsection_does(repo, capsys):
    _config(repo, chars="60 characters or fewer")
    fenced = "word " * 8 + "\n\n```\n#### Scenario: not one\n```\n\n" + "more " * 10 + "\n\n" + _scn("Real")
    notes = "short.\n\n#### Notes\n\n" + "long " * 40 + "\n\n" + _scn("Real")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Fenced", fenced), ("Notes", notes)))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Fenced") + _marker("requirement", "alpha", "Notes"))
    code, fmt = _fmt(repo, capsys)
    assert "'Fenced' states" in fmt and "'Notes'" not in fmt


# requirement: spec-proof / A checker reports proof that points at nothing
def test_an_oversize_file_is_a_problem_not_a_quiet_skip(repo, capsys, monkeypatch):
    monkeypatch.setattr(csp, "_MAX_BYTES", 100)
    _write(repo, "tests/big.py", "# requirement: alpha / No such rule\n" + "x = 1\n" * 20)
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM unchecked: tests/big.py" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_statement_exactly_at_the_limit_passes_and_one_over_is_reported(repo, capsys):
    _config(repo, chars="80 characters or fewer")
    at_limit = ("At limit", "a" * 80 + "\n\n" + _scn("A"))
    over = ("Over", "a" * 81 + "\n\n" + _scn("B"))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), at_limit, over))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "At limit") + _marker("requirement", "alpha", "Over"))
    code, fmt = _fmt(repo, capsys)
    assert "'Over' states 81" in fmt and "'At limit'" not in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_spec_with_exactly_the_allowed_requirements_passes(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Second", "B.")))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Second"))
    assert _fmt(repo, capsys) == (0, "")


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_exactly_the_allowed_scenarios_pass(repo, capsys):
    _config(repo, scn="at most 4 scenarios")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), FOUR))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    assert _fmt(repo, capsys) == (0, "")


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_change_over_the_requirement_budget_is_reported_across_its_specs(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=3, words="6,000"))
    _change(repo, "c1", 2)
    _write(repo, "openspec/changes/c1/specs/gamma/spec.md", _delta_text(added=[("G1", "SHALL.\n\n" + _scn("G")), ("G2", "SHALL.\n\n" + _scn("H"))]))
    _write(repo, "openspec/changes/c1/tasks.md", "".join(f"manual: {s} / {h}: ok\n" for s, h in [("beta", "R0"), ("beta", "R1"), ("gamma", "G1"), ("gamma", "G2")]))
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and "openspec/changes/c1: 4 requirements, the budget is 3" in problems


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_change_over_the_word_budget_is_reported_with_the_total_over_every_md_file(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="1,000"))
    _change(repo, "c1", 1, filler_words=990)
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and "openspec/changes/c1:" in problems and "words, the budget is 1000" in problems
    # The same change under the budget passes: the words come from the folder, not one file.
    _change(repo, "c1", 1, filler_words=100)
    assert _budget_problems(repo, capsys)[1] == ""


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_change_exactly_at_the_budget_passes_and_one_over_is_reported(repo, capsys):
    _change(repo, "c1", 2)
    reqs, words = csp.change_totals(repo / "openspec" / "changes" / "c1")
    assert reqs == 2
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=reqs, words=f"{words:,}"))
    assert _budget_problems(repo, capsys) == (0, "")
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=reqs - 1, words=f"{words - 1:,}"))
    problems = _budget_problems(repo, capsys)[1]
    assert f"{reqs} requirements, the budget is {reqs - 1}" in problems and f"{words} words, the budget is {words - 1}" in problems


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_an_archived_change_is_not_held_to_the_budget(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=1, words="10"))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[FOUR]))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/proposal.md", "word " * 500)
    assert _budget_problems(repo, capsys)[1] == ""


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_config_with_no_budget_enforces_none_and_says_so(repo, capsys):
    _config(repo)
    _change(repo, "c1", 2, filler_words=50_000)
    code, out, _ = run(repo, capsys)
    assert "PROBLEM budget" not in out
    assert "change budget (from openspec/config.yaml): none, not enforced" in out


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_the_run_prints_each_active_changes_totals(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="6,000"))
    _change(repo, "c1", 2)
    out = run(repo, capsys)[1]
    assert "change budget (from openspec/config.yaml): requirements 25, words 6000" in out
    assert "change c1: 2 requirements," in out


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_this_repos_config_states_a_budget_and_its_active_changes_meet_it():
    budget, override = csp.read_change_budget(_REPO)
    assert set(budget) == {"requirements", "words"} and set(override) == {"requirements", "words"}
    assert csp.check_change_budget(_REPO, budget, override)[0] == []


_OVERRIDE_CONFIG = (
    "rules:\n  proposal:\n"
    "    - \"Keep the whole change within its budget: at most 2 requirements across all its specs and at most 100 words in total.\"\n"
    "    - \"A change whose proposal.md carries the line `Budget: protected` is held to this budget instead: at most 4 requirements across all its specs and at most 100,000 words in total.\"\n"
    "  specs:\n    - \"One sentence of 500 characters or fewer, with at most 3 scenarios.\"\n"
)


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_protected_line_holds_that_change_to_the_protected_budget_only(repo, capsys):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "plain", 3)
    _change(repo, "raised", 3)
    _write(repo, "openspec/changes/raised/proposal.md", "Why.\n\nBudget: protected\n")
    code, problems = _budget_problems(repo, capsys)
    assert "changes/plain: 3 requirements, the budget is 2" in problems
    assert "changes/raised" not in problems
    assert "protected override: requirements 4, words 100000" in run(repo, capsys)[1]


# requirement: spec-proof / A change can opt in to the protected budget
def test_the_protected_budget_is_a_ceiling_a_change_can_still_exceed(repo, capsys):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "raised", 5)
    _write(repo, "openspec/changes/raised/proposal.md", "Budget: protected\n")
    assert "changes/raised: 5 requirements, the budget is 4" in _budget_problems(repo, capsys)[1]


# requirement: spec-proof / A change can opt in to the protected budget
@pytest.mark.parametrize("value", ["lean", "Protected", "none", ""])
def test_a_budget_line_with_another_value_is_a_problem(repo, capsys, value):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "c1", 1)
    _write(repo, "openspec/changes/c1/proposal.md", f"Budget: {value}\n")
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and f"'Budget: {value}' is not a budget" in problems


# requirement: spec-proof / A change can opt in to the protected budget
def test_budget_protected_with_no_override_sentence_is_a_problem(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="6,000"))
    _change(repo, "c1", 1)
    _write(repo, "openspec/changes/c1/proposal.md", "Budget: protected\n")
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and "states no protected budget sentence" in problems


# requirement: spec-proof / A change can opt in to the protected budget
@pytest.mark.parametrize(
    "sentence",
    [
        "at most twenty-five requirements across all its specs and at most 6,000 words in total",
        "at most 25 requirements across all its specs and at most 6 000 words in total",
        "at most 25 requirements across all its specs and at most 6.000 words in total",
        "25 requirements across all its specs and at most 6,000 words in total",
    ],
)
def test_a_budget_in_wording_the_reader_does_not_know_is_an_error(repo, capsys, sentence):
    _write(repo, CONFIG, f"rules:\n  proposal:\n    - \"Keep it within budget: {sentence}.\"\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n")
    with pytest.raises(csp.CheckerError, match="does not read"):
        csp.read_change_budget(repo)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


# requirement: spec-proof / A change can opt in to the protected budget
def test_the_override_sentence_alone_does_not_state_the_repo_budget(repo):
    only = "\n".join(line for line in _OVERRIDE_CONFIG.splitlines() if "within its budget" not in line) + "\n"
    _write(repo, CONFIG, only)
    assert csp.read_change_budget(repo) == ({}, {"requirements": 4, "words": 100000})


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_protected_line_inside_a_code_fence_selects_nothing(repo, capsys):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "c1", 3)
    fence = "`" * 3
    _write(repo, "openspec/changes/c1/proposal.md", f"Why.\n\n{fence}text\nBudget: protected\n{fence}\n")
    assert "changes/c1: 3 requirements, the budget is 2" in _budget_problems(repo, capsys)[1]


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_byte_order_mark_adds_no_word_and_hides_no_requirement(repo):
    d = repo / "openspec" / "changes" / "c1"
    _write(repo, "openspec/changes/c1/proposal.md", "\ufeff\nword word\n")
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", "\ufeff### Requirement: R0\n")
    reqs, words = csp.change_totals(d)
    assert (reqs, words) == (1, 5)  # "word word" plus "###", "Requirement:", "R0"


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_every_active_change_is_held_to_the_budget_whatever_the_base_or_tests_filter(repo, capsys):
    # The budget is a property of the change in the tree: a branch that does not touch the change,
    # and a --tests glob that matches only the old test, still report it.
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=1, words="6,000"))
    _change(repo, "c1", 2)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c1")
    code, out, _ = run(repo, capsys, "--base", "HEAD", "--tests", "tests/test_old.py")
    assert code == 1 and "PROBLEM budget: openspec/changes/c1: 2 requirements, the budget is 1" in out


_WRAPPED_OVERRIDE = (
    "    - \"A change whose proposal.md carries the line `Budget: protected` is held to this budget instead:\n"
    "      at most 25 requirements across all its specs and at most 6,000 words in total.\"\n"
)
_REPO_SENTENCE = "    - \"Repo budget: at most 12 requirements across all its specs and at most 3,000 words in total.\"\n"
_TAIL = "  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n"


# requirement: spec-proof / A change can opt in to the protected budget
@pytest.mark.parametrize("override_first", [True, False])
def test_an_override_sentence_wrapped_onto_a_second_line_stays_the_override(repo, override_first):
    body = _WRAPPED_OVERRIDE + _REPO_SENTENCE if override_first else _REPO_SENTENCE + _WRAPPED_OVERRIDE
    _write(repo, CONFIG, "rules:\n  proposal:\n" + body + _TAIL)
    assert csp.read_change_budget(repo) == (
        {"requirements": 12, "words": 3000},
        {"requirements": 25, "words": 6000},
    )


# requirement: spec-proof / A change can opt in to the protected budget
def test_two_budget_phrases_for_one_budget_are_an_error(repo):
    twice = "    - \"Also: at most 20 requirements across all its specs.\"\n"
    _write(repo, CONFIG, "rules:\n  proposal:\n" + _REPO_SENTENCE + twice + _TAIL)
    with pytest.raises(csp.CheckerError, match="more than once"):
        csp.read_change_budget(repo)
    _write(repo, CONFIG, "rules:\n  proposal:\n" + _WRAPPED_OVERRIDE + _WRAPPED_OVERRIDE.replace("25", "30") + _TAIL)
    with pytest.raises(csp.CheckerError, match="more than once"):
        csp.read_change_budget(repo)


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_missing_one_number_names_it_as_not_enforced(repo, capsys):
    _write(repo, CONFIG, "rules:\n  proposal:\n    - \"At most 3 requirements across all its specs.\"\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n")
    _change(repo, "c1", 2, filler_words=500)
    code, out, _ = run(repo, capsys)
    assert "requirements 3; not enforced, not found: words" in out and "PROBLEM budget" not in out


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_outside_the_rules_block_is_not_read(repo):
    _write(
        repo, CONFIG,
        "context: |\n  Older guide said up to 2 requirements across all specs.\n  and at most 2 requirements across all its specs, at most 9 words in total.\n"
        "rules:\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n",
    )
    assert csp.read_change_budget(repo) == ({}, {})
    # Nor is one after the block, under the next top-level key.
    _write(repo, CONFIG, "rules:\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\ncontext: |\n  at most 2 requirements across all its specs and at most 9 words in total.\n")
    assert csp.read_change_budget(repo) == ({}, {})
    # A commented-out line inside rules: is not read either.
    _write(repo, CONFIG, "rules:\n  proposal:\n    # - at most 2 requirements across all its specs and at most 9 words in total\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n")
    assert csp.read_change_budget(repo) == ({}, {})


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_git_refused_working_directory_is_an_error_when_no_root_is_given(tmp_path, capsys, monkeypatch):
    root = tmp_path / "broken2"
    _write(root, SPEC, _spec_text(NEW_REQ))
    (root / ".git").mkdir()
    monkeypatch.chdir(root)
    code = csp.main([])
    assert code == 2 and "git refused" in capsys.readouterr().err


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_requirement_with_no_scenario_is_reported_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Bare", "Bare SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert f"PROBLEM empty: {SPEC}: requirement 'Bare' has no '#### Scenario:' heading" in out
    assert "'Old rule'" not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_live_spec_with_only_a_bare_requirement_gets_the_generic_line_and_names_it_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "beta", "Old case"))
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(repo, SPEC, _spec_text(("Bare", "Bare SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert [l for l in out.splitlines() if f"PROBLEM empty: {SPEC}" in l] == [
        f"PROBLEM empty: {SPEC}: a live spec with no scenario parsed",
        f"PROBLEM empty: {SPEC}: requirement 'Bare' has no '#### Scenario:' heading, so none is checked",
    ]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_scenario_free_requirement_is_fine_in_requirement_mode(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Bare", "Bare SHALL.")))
    _write(repo, "tests/test_bare.py", _marker("requirement", "alpha", "Bare"))
    assert run(repo, capsys)[0] == 0


# requirement: spec-proof / A checker reports proof that points at nothing
def test_an_unclosed_code_fence_is_reported_per_file(repo, capsys):
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(("Cut", "SHALL.\n\n```\nnever closed\n\n### Requirement: Hidden\n\nSHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert "PROBLEM fence: openspec/specs/beta/spec.md" in out
    assert "PROBLEM fence: " + SPEC not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_closed_code_fence_is_not_reported(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n```\nx\n```\n\n" + _scn("Old case"))))
    assert "PROBLEM fence" not in run(repo, capsys)[1]


# ---- purpose notes (advisory: a NOTE line, never a problem, never the exit code) ----


def _with_purpose(root: Path, purpose: str) -> None:
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(root, SPEC, text.replace("Something.", purpose))


def _purpose_out(root: Path, capsys, purpose: str) -> tuple[int, list[str]]:
    _with_purpose(root, purpose)
    code, out, _ = run(root, capsys)
    return code, [l for l in out.splitlines() if l.startswith("NOTE purpose")]


GOOD_PURPOSES = [
    "**Serves:** maintainers.\n\nWhat the plugin promises.",
    "**Serves:** maintainers.\nWhat the plugin promises.",
    "**Serves:** the U.S. team at Acme Inc. and approx. 5 others.\n\nPromises one thing about No. 5 and `a. b` and https://x.io/a.b in a row...  still one.",
]


@pytest.mark.parametrize("purpose", GOOD_PURPOSES)
def test_a_serves_line_and_one_sentence_gets_no_note(repo, capsys, purpose):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0 and notes == []


def test_a_purpose_with_no_serves_line_gets_a_note_and_still_exits_zero(repo, capsys):
    code, notes = _purpose_out(repo, capsys, "What the plugin promises.")
    assert code == 0
    assert notes == [f"NOTE purpose: {SPEC}: Purpose does not open with a '**Serves:** <who or what it serves>' line"]


@pytest.mark.parametrize("purpose", ["TBD", "tbd - created by archiving change x. Update Purpose after archive.", "**TBD**", "**Serves:** TBD\n\nTBD."])
def test_a_tbd_purpose_gets_a_note(repo, capsys, purpose):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0 and notes == [f"NOTE purpose: {SPEC}: Purpose is empty or TBD"]


def test_an_empty_purpose_and_a_missing_purpose_get_a_note(repo, capsys):
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(repo, SPEC, text.replace("## Purpose\n\nSomething.\n", "## Purpose\n"))
    assert f"NOTE purpose: {SPEC}: Purpose is empty or TBD" in run(repo, capsys)[1]
    _write(repo, SPEC, text.replace("## Purpose\n\nSomething.\n\n", ""))
    assert f"NOTE purpose: {SPEC}: has no '## Purpose' section" in run(repo, capsys)[1]


def test_a_lower_case_purpose_heading_is_read(repo, capsys):
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(repo, SPEC, text.replace("## Purpose\n\nSomething.", "## purpose\n\n**Serves:** maintainers.\n\nOne sentence."))
    assert [l for l in run(repo, capsys)[1].splitlines() if l.startswith("NOTE purpose")] == []


def test_a_two_sentence_purpose_gets_a_note(repo, capsys):
    code, notes = _purpose_out(repo, capsys, "**Serves:** maintainers.\n\nFirst thing. Second thing.")
    assert code == 0
    assert notes == [f"NOTE purpose: {SPEC}: Purpose has 2 sentences after the Serves line, expected one"]


def test_a_serves_line_with_nothing_after_it_gets_a_note(repo, capsys):
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: Purpose has no sentence after the Serves line"]


def test_a_serves_line_holding_two_sentences_gets_a_note(repo, capsys):
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers. Also users.\n\nOne.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: the Serves line holds more than one sentence"]


def test_an_empty_serves_line_gets_the_missing_serves_note(repo, capsys):
    assert "does not open with" in _purpose_out(repo, capsys, "**Serves:**\n\nOne sentence.")[1][0]


def test_a_purpose_in_an_active_delta_or_archive_is_not_noted(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "tests/test_new.py", _marker("requirement", "alpha", "New rule"))
    out = run(repo, capsys)[1]
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    out = run(repo, capsys)[1]
    assert "NOTE purpose: openspec/changes" not in out


def test_a_purpose_note_is_not_a_problem(repo, capsys):
    _with_purpose(repo, "TBD")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "PROBLEM" not in out and "problems: 0" in out


def _commit_on_base(root: Path, rel: str, text: str) -> None:
    """Add a file to `main`, then bring the feature branch level with it, so the branch does not touch it."""
    _git(root, "checkout", "-q", "main")
    _write(root, rel, text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base2")
    _git(root, "checkout", "-q", "feat")
    _git(root, "merge", "-q", "main")


BETA = "openspec/specs/beta/spec.md"


def _beta_text() -> str:
    return _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))).replace("# alpha", "# beta")


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
def test_an_untouched_spec_with_a_plain_purpose_gets_no_note(repo, capsys):
    _commit_on_base(repo, BETA, _beta_text())
    _with_purpose(repo, "**Serves:** maintainers.\n\nOne sentence.")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "NOTE purpose" not in out
    assert "purpose notes: 1 live spec(s) the branch touches" in out


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
def test_a_spec_edited_on_the_branch_is_noted_and_its_untouched_neighbour_is_not(repo, capsys):
    _commit_on_base(repo, BETA, _beta_text())
    _with_purpose(repo, "What the plugin promises.")
    code, out, _ = run(repo, capsys)
    notes = [l for l in out.splitlines() if l.startswith("NOTE purpose")]
    assert code == 0
    assert notes == [f"NOTE purpose: {SPEC}: Purpose does not open with a '**Serves:** <who or what it serves>' line"]


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
@pytest.mark.parametrize(
    "rel",
    ["openspec/changes/c1/specs/beta/spec.md", "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md"],
)
def test_a_spec_named_by_a_delta_of_the_branch_is_noted(repo, capsys, rel):
    _commit_on_base(repo, BETA, _beta_text())
    _with_purpose(repo, "**Serves:** maintainers.\n\nOne sentence.")
    _write(repo, rel, _delta_text(modified=[("Old rule", "Old SHALL, edited.\n\n" + _scn("Old case"))]))
    _write(repo, "tests/test_old2.py", _marker("requirement", "beta", "Old rule"))
    out = run(repo, capsys)[1]
    assert f"NOTE purpose: {BETA}: Purpose does not open with" in out
    assert f"NOTE purpose: {SPEC}" not in out


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
def test_every_live_spec_is_noted_when_there_is_no_base_to_compare_with(tmp_path, capsys):
    root = tmp_path / "nogit"
    _write(root, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(root, "openspec/specs/beta/spec.md", _beta_text())
    _write(root, "tests/test_old.py", _marker("requirement", "alpha", "Old rule") + _marker("requirement", "beta", "Old rule"))
    code = csp.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert code == 0
    assert f"NOTE purpose: {SPEC}" in out and f"NOTE purpose: {BETA}" in out
    assert "purpose notes: every live spec, since the touched specs are unknown" in out


@pytest.mark.parametrize(
    "path, name",
    [
        ("openspec/specs/alpha/spec.md", "alpha"),
        ("openspec/changes/c1/specs/beta/spec.md", "beta"),
        ("openspec/changes/archive/2026-01-01-c0/specs/gamma/spec.md", "gamma"),
    ],
)
def test_spec_names_come_from_live_active_and_archived_paths(path, name):
    assert csp._spec_names_in({path, "openspec/changes/c1/tasks.md", "README.md"}) == {name}


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
@pytest.mark.parametrize(
    "purpose",
    [
        "**Serves:** maintainers who release the\nplugin and the repos that install it.\n\nWhat the plugin promises.",
        "**Serves:** maintainers who release the\nplugin and the repos that\ninstall it.\n\nWhat the plugin promises\nin a wrapped line.",
    ],
)
def test_a_hard_wrapped_serves_line_gets_no_note(repo, capsys, purpose):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0 and notes == []


def test_a_wrapped_serves_line_is_still_checked_for_extra_sentences(repo, capsys):
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers\nwho release it. Also users.\n\nOne.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: the Serves line holds more than one sentence"]
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers\nwho release it.\n\nOne. Two.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: Purpose has 2 sentences after the Serves line, expected one"]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_live_spec_of_bare_requirements_names_each_one_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "beta", "Old case"))
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(repo, SPEC, _spec_text(("Bare one", "Bare SHALL."), ("Bare two", "Bare SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert [l for l in out.splitlines() if f"PROBLEM empty: {SPEC}" in l] == [
        f"PROBLEM empty: {SPEC}: a live spec with no scenario parsed",
        f"PROBLEM empty: {SPEC}: requirement 'Bare one' has no '#### Scenario:' heading, so none is checked",
        f"PROBLEM empty: {SPEC}: requirement 'Bare two' has no '#### Scenario:' heading, so none is checked",
    ]


def _stdout_in(monkeypatch, encoding: str):
    import io

    buf = io.BytesIO()
    wrapper = io.TextIOWrapper(buf, encoding=encoding, errors="strict", newline="\n")
    monkeypatch.setattr(sys, "stdout", wrapper)
    return wrapper, buf


def test_non_ascii_output_does_not_crash_a_cp1252_console(repo, monkeypatch):
    heading = "Café ✓ done"
    _write(repo, "tests/test_u.py", _marker("requirement", "alpha", heading))
    wrapper, buf = _stdout_in(monkeypatch, "cp1252")
    code = csp.main(["--root", str(repo), "--base", "main"])
    wrapper.flush()
    text = buf.getvalue().decode("cp1252")
    assert code == 1  # the dangling marker is a PROBLEM; a crash would be an uncaught error
    assert "Café \\u2713 done" in text and "problems: 1" in text


def test_non_ascii_output_is_unchanged_on_a_utf8_console(repo, monkeypatch):
    heading = "Café ✓ done"
    _write(repo, "tests/test_u.py", _marker("requirement", "alpha", heading))
    wrapper, buf = _stdout_in(monkeypatch, "utf-8")
    csp.main(["--root", str(repo), "--base", "main"])
    wrapper.flush()
    assert "Café ✓ done" in buf.getvalue().decode("utf-8")


def _deep_archived_path(root: Path) -> str:
    """An archived delta path that fits the Windows 260-character limit under `root`, while `root` plus
    the 41-character `<sha>:` prefix plus the path does not (what `git show` stats as a file name)."""
    head, tail = "openspec/changes/archive/2026-01-01-", "/specs/alpha/spec.md"
    pad = 235 - len(str(root)) - 1 - len(head) - len(tail)
    if pad < 1:
        pytest.skip("the temp folder path is too long to build the case")
    return head + "p" * pad + tail


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="only Windows' 260-character path limit makes `git show` fail on the long path, so elsewhere this passes with or "
    "without the fix; test_a_path_git_lists_but_cannot_read_is_an_error_not_a_new_file below proves the fix on every platform",
)
def test_a_long_archive_path_in_a_deep_repo_reports_no_false_uncovered(repo, capsys):
    # Unchanged since the base, so no unit is changed. Where git cannot read the base copy by the long
    # path, the file was read as new and each of its units drew a false `uncovered`.
    _commit_on_base(repo, _deep_archived_path(repo), _delta_text(added=[NEW_REQ]))
    code, out, _ = run(repo, capsys)
    assert code == 0 and "PROBLEM" not in out, out
    assert "changed requirements: 0" in out


def test_the_base_copy_is_none_only_for_a_path_absent_at_base(repo):
    base = csp.resolve_base(repo, "main")[0]
    assert "Old rule" in csp._base_text(repo, base, SPEC)
    assert csp._base_text(repo, base, "openspec/specs/zzz/spec.md") is None


def test_a_git_failure_reading_the_base_is_an_error_not_a_new_file(repo, monkeypatch):
    monkeypatch.setattr(csp, "_git", lambda root, *args: (128, "", ""))
    with pytest.raises(csp.CheckerError, match="cannot read"):
        csp._base_text(repo, "0" * 40, SPEC)


def test_a_path_git_lists_but_cannot_read_is_an_error_not_a_new_file(repo, monkeypatch, capsys):
    # The long-path failure on Windows: cat-file fails although the path is in the tree.
    real = csp._git

    def fake(root, *args):
        if args[0] == "cat-file":
            return 128, "", ""
        return real(root, *args)

    monkeypatch.setattr(csp, "_git", fake)
    base = csp.resolve_base(repo, "main")[0]
    with pytest.raises(csp.CheckerError, match="cat-file exit 128, ls-tree exit 0"):
        csp._base_text(repo, base, SPEC)
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL, edited.\n\n" + _scn("Old case"))))
    assert run(repo, capsys)[0] == 2


def test_a_failed_changed_path_list_is_an_error_not_an_empty_list(repo, monkeypatch):
    real = csp._git
    monkeypatch.setattr(csp, "_git", lambda root, *args: (128, "", "") if args[0] == "diff" else real(root, *args))
    base = csp.resolve_base(repo, "main")[0]
    with pytest.raises(csp.CheckerError, match="changed paths are unknown"):
        csp.changed_paths(repo, base)


@pytest.mark.parametrize(
    "text, n",
    [
        ("", 0),
        ("   ", 0),
        ("One sentence.", 1),
        ("No terminator", 1),
        ("One. Two.", 2),
        ("One! Two? Three.", 3),
        # a second sentence may open with a code span, digit, quote, paren or bold
        ("It does x. `check` runs it.", 2),
        ("It does x. 3 more things follow.", 2),
        ('It does x. "Quoted" things follow.', 2),
        ("It does x. (Aside) things follow.", 2),
        ("It does x. **Bold** things follow.", 2),
        ("It does x. \u201cCurly\u201d things follow.", 2),
        ('He said "stop." Then left.', 2),
        # abbreviations are not boundaries
        ("Built for the U.S. market.", 1),
        ("Built for U.S. Customs and e.g. others.", 1),
        ("Owned by Acme Inc. and Beta Ltd. together.", 1),
        ("Costs approx. five euros.", 1),
        ("It waits 5 ms. Then it retries.", 2),
        ("Costs approx. 5 euros.", 1),
        ("See No. 5 for this.", 1),
        ("Dogs, cats, etc. and more.", 1),
        # `No.` that is not before a digit ends a sentence
        ("The answer is no. Next thing.", 2),
        ("The answer is No. Next thing.", 2),
        # urls, code spans and link targets
        ("See https://example.com/a.b/c.html for it.", 1),
        ("See https://example.com/a. Then more.", 2),
        ("See www.example.com for it.", 1),
        ("Run `a. b. c` now.", 1),
        # the pattern that matched any single-backtick pair read this as `` + `a. b` + `` and counted 2
        ("Run ``a. b`` now.", 1),
        ("See [the doc](http://x.io/a. b) now.", 1),
        # a backtick left unpaired must not pair with a later one and hide the break between them
        ("A stray ` mark. Then `code` here.", 2),
        ("Two spans `a. b` and `c. d` stay masked.", 1),
        # ellipses never end a sentence
        ("Wait... and then more.", 1),
        ("Wait\u2026 and then more.", 1),
        ("Wait.... and then more.", 1),
        # a period with no space after is not a boundary; a closing quote or paren is skipped over
        ("Version 1.2 shipped.", 1),
        ("It does x.) Then y.", 2),
        ("It does **x.** Then y.", 2),
    ],
)
def test_count_sentences(text, n):
    assert csp.count_sentences(text) == n


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_lower_case_requirement_heading_cannot_dodge_the_requirement_count(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    reqs = [("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("B", "SHALL."), ("C", "SHALL.")]
    text = _spec_text(*reqs).replace("### Requirement: B", "### requirement: B").replace("### Requirement: C", "### REQUIREMENT: C")
    _write(repo, SPEC, text)
    _write(repo, "tests/test_bc.py", _marker("requirement", "alpha", "B") + _marker("requirement", "alpha", "C"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "3 requirements, the limit is 2" in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_lower_case_scenario_heading_cannot_dodge_the_scenario_count(repo, capsys):
    _config(repo)
    four = FOUR[1].replace("#### Scenario:", "#### scenario:")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Four", four)))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "'Four' has 4 scenarios" in fmt


def test_a_delta_with_lower_case_requirement_headings_under_no_section_is_reported(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", "# d\n\n## Requirements\n\n### requirement: X\n\nSHALL.\n")
    assert "PROBLEM empty: openspec/changes/c1/specs/alpha/spec.md" in run(repo, capsys)[1]


# ---- the `manual: <spec> / <heading>` line, and the older heading-only form ----


def _two_specs_share_a_heading(root: Path) -> None:
    """Change c1 adds `New rule` to both alpha and beta, so one heading is changed in two specs."""
    _write(root, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    _write(root, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))


def _problems(out: str) -> list[str]:
    return [l for l in out.splitlines() if l.startswith("PROBLEM")]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
# requirement: spec-proof / A checker reports requirements with no proof
def test_a_manual_line_naming_a_spec_covers_that_spec_only(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: alpha / New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert len(_problems(out)) == 1 and "PROBLEM uncovered" in out and "beta / New rule" in out
    assert "alpha / New rule" not in out
    # the suggestion in the message is the new form, with the spec named
    assert "no 'manual: beta / New rule: <reason>' line" in out
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: alpha / New rule: a\n- [x] 1.2 manual: beta / New rule: b\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "NOTE manual" not in out and "manual lines: 2" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_the_older_heading_only_line_still_covers_every_spec_of_its_change_and_draws_a_note(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert _problems(out) == []
    notes = [l for l in out.splitlines() if l.startswith("NOTE manual")]
    assert notes == [
        "NOTE manual: openspec/changes/c1/tasks.md: 'manual: New rule: ...' names only the heading, so it covers 'New rule' in every "
        "spec of the change; write 'manual: <spec> / New rule: ...' to cover one spec (specs holding it: alpha, beta)"
    ]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_spec_named_line_for_a_heading_holding_a_colon_matches_the_longest_heading(repo, capsys):
    # "Resume" is a prefix of the other heading, so only the longest match names the right requirement.
    heading = "Resume: partly done"
    _write(
        repo,
        SPEC,
        _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Resume", "Short."), (heading, "SHALL.\n\n" + _scn("c"))),
    )
    _write(repo, "tests/test_short.py", _marker("requirement", "alpha", "Resume"))
    _write(repo, "openspec/changes/c1/tasks.md", f"- [x] 1.1 manual: alpha / {heading}: a reason\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "NOTE manual" not in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_the_note_names_the_one_spec_that_holds_the_heading(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "write 'manual: beta / New rule: ...' to cover one spec" in out and "specs holding it" not in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_an_older_line_in_an_archived_change_draws_no_note_since_an_archive_is_not_edited(repo, capsys):
    _write(repo, "openspec/changes/archive/2026-01-01-c0/tasks.md", "manual: Old rule: long ago\n")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "NOTE manual" not in out and "manual lines: 1" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
@pytest.mark.parametrize(
    "line", ["manual: gamma / New rule: x", "manual: alpha / No such rule: x", "manual: beta / Old rule: x"]
)
def test_a_line_naming_a_spec_or_heading_that_is_not_there_is_dangling(repo, capsys, line):
    # beta holds New rule, not Old rule; gamma is no spec; alpha holds no `No such rule`.
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "openspec/changes/c1/tasks.md", f"- [x] 1.1 {line}\n- [x] 1.2 manual: beta / New rule: fine\n")
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert _problems(out) == [f"PROBLEM dangling: openspec/changes/c1/tasks.md: '{line}' names no requirement heading"]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_prompt_half_line_and_a_waiting_line_read_the_new_form_too(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: the skill step (prompt half)\nwaiting: beta / New rule: later change\n")
    code, out, _ = run(repo, capsys)
    assert code == 1
    problems = _problems(out)
    assert len(problems) == 1 and problems[0].startswith("PROBLEM prompt-half: openspec/changes/c1/specs/alpha/spec.md: alpha / New rule: ")
    assert "waiting lines: 1 (covering a changed requirement: 1)" in out
    _write(repo, "tests/test_new.py", _marker("requirement", "alpha", "New rule"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_manual_line_for_one_spec_does_not_make_another_spec_waiting_line_stale(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nwaiting: beta / New rule: later\n")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "already proven" not in out, out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nwaiting: alpha / New rule: later\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM waiting" in out and "'New rule' is already proven" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_an_older_waiting_line_stays_while_one_spec_named_manual_line_leaves_a_spec_unproven(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nwaiting: New rule: later\n")
    code, out, _ = run(repo, capsys)
    # beta's New rule is still unproven, so the older waiting line (which stands for it) is not stale
    assert "already proven" not in out and "PROBLEM uncovered" not in out, out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nmanual: beta / New rule: b\nwaiting: New rule: later\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM waiting" in out and "'New rule' is already proven" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_the_note_lists_only_the_specs_the_change_touches(repo, capsys):
    # alpha holds `Old rule` live and the change adds it to beta: the change's note names beta alone
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[("Old rule", "SHALL.\n\n" + _scn("c"))]))
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: Old rule: by hand\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "write 'manual: beta / Old rule: ...' to cover one spec" in out and "specs holding it" not in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_repo_wide_coverage_counts_a_spec_named_line_for_its_spec_only(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\n")
    out = run(repo, capsys)[1]
    assert "repo-wide coverage (information only): 2/3" in out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: New rule: a\n")
    assert "repo-wide coverage (information only): 3/3" in run(repo, capsys)[1]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_scenario_heading_takes_the_new_form_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: beta / New case: wrong spec\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and any("PROBLEM dangling" in p for p in _problems(out))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New case: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# ---- the three-part scenario marker: `scenario: <spec> / <requirement> / <scenario>` ----


def _scenario_repo(repo, *reqs: tuple[str, str]) -> None:
    """A scenario-granularity repo whose live spec holds `reqs` and whose only marker is a `tests/` file the caller writes."""
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, SPEC, _spec_text(*reqs))
    _write(repo, "tests/test_old.py", "")


TWO_REQS = (
    ("Old rule", "Old SHALL.\n\n" + _scn("Old case")),
    ("New rule", "New SHALL.\n\n" + _scn("New case")),
)


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_scenario_marker_proves_its_scenario(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "repo-wide coverage (information only): 2/2" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_under_the_wrong_requirement_says_so(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "New rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "wrong requirement: scenario 'Old case' sits under 'Old rule', not under requirement 'New rule'" in dangling[0]
    assert "names no scenario" not in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_with_an_unknown_requirement_says_so(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Gone rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "unknown requirement: spec 'alpha' has no requirement 'Gone rule'" in dangling[0]
    assert "names no scenario" not in dangling[0]
    assert "repo-wide coverage (information only): 1/2" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_naming_no_scenario_keeps_the_plain_message(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old rule / No such case") + _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "'scenario: alpha / Old rule / No such case' names no scenario in any live spec or active delta" in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_names_no_spec_that_does_not_exist(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "beta", "Old rule / Old case") + _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'scenario: beta / Old rule / Old case' names no scenario" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_that_two_readings_both_prove_is_ambiguous(repo, capsys):
    """Issue #431: `A / B / C` reads as scenario `B / C` under `A` and as scenario `C` under `A / B`. Both are
    real here, so the first split used to win silently, and the marker could prove another scenario than meant."""
    reqs = (
        ("A", "SHALL.\n\n" + _scn("B / C")),
        ("A / B", "SHALL.\n\n" + _scn("C")),
    )
    _scenario_repo(repo, *reqs)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "A / B / C") + _marker("scenario", "alpha", "C"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "ambiguous: it reads as scenario 'B / C' under requirement 'A'; scenario 'C' under requirement 'A / B'" in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_with_one_valid_reading_still_proves_it(repo, capsys):
    # Both splits name a real scenario, but only one names the requirement it sits under: `C` sits under `Z`,
    # not under `A / B`. One reading proves, so the marker is not ambiguous and proves `B / C`.
    reqs = (
        ("A", "SHALL.\n\n" + _scn("B / C")),
        ("A / B", "SHALL.\n\n" + _scn("D")),
        ("Z", "SHALL.\n\n" + _scn("C")),
    )
    _scenario_repo(repo, *reqs)
    markers = _marker("scenario", "alpha", "A / B / C") + _marker("scenario", "alpha", "D") + _marker("scenario", "alpha", "Z / C")
    _write(repo, "tests/test_old.py", markers)
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_marker_that_is_a_whole_heading_and_a_valid_split_is_ambiguous(repo, capsys):
    # `A / B / C` is a scenario heading of its own, and `C` sits under requirement `A / B`: both readings hold.
    reqs = (
        ("X", "SHALL.\n\n" + _scn("A / B / C")),
        ("A / B", "SHALL.\n\n" + _scn("C")),
    )
    _scenario_repo(repo, *reqs)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "A / B / C") + _marker("scenario", "alpha", "C"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "ambiguous: it reads as scenario 'A / B / C'; scenario 'C' under requirement 'A / B'" in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_slashes_inside_headings_do_not_confuse_either_form(repo, capsys):
    reqs = (
        ("Input / output", "SHALL.\n\n" + _scn("Read / write works") + "\n\n" + _scn("Plain")),
        ("Other", "SHALL.\n\n" + _scn("Third")),
    )
    _scenario_repo(repo, *reqs)
    # two-part with a slash in the scenario heading; three-part with a slash in the requirement and in the scenario
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Read / write works") + _marker("scenario", "alpha", "Input / output / Plain") + _marker("scenario", "alpha", "Other / Third"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Input / output / Read / write works") + _marker("scenario", "alpha", "Input / output / Plain") + _marker("scenario", "alpha", "Third"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    # a three-part marker whose scenario holds the slash, filed under the wrong requirement, is still named
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Other / Read / write works") + _marker("scenario", "alpha", "Input / output / Plain") + _marker("scenario", "alpha", "Third"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "wrong requirement: scenario 'Read / write works' sits under 'Input / output', not under requirement 'Other'" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_marker_that_fits_both_forms_proves_neither(repo, capsys):
    # "Other / Third" is a whole scenario heading under "Input", and also "requirement Other, scenario Third".
    # Issue #431: both readings hold, so the marker is ambiguous and proves neither. (Until #456 the two-part
    # reading won silently.)
    _scenario_repo(repo, ("Input", "SHALL.\n\n" + _scn("Other / Third")), ("Other", "SHALL.\n\n" + _scn("Third", then="differently")))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Other / Third"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "ambiguous: it reads as scenario 'Other / Third'; scenario 'Third' under requirement 'Other'" in dangling[0]
    uncovered = [p for p in _problems(out) if "uncovered" in p]
    assert len(uncovered) == 1 and "alpha / Third:" in uncovered[0], out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_reads_a_scenario_moved_by_an_active_delta(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    # the delta MODIFIES "New rule" and puts "Old case" under it as well, so both requirements hold that scenario
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(modified=[("New rule", "New SHALL.\n\n" + _scn("New case") + "\n\n" + _scn("Old case"))]))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "New rule / Old case") + _marker("scenario", "alpha", "Old rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    assert not [p for p in _problems(out) if "dangling" in p], out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_requirement_repo_gets_no_three_part_form_for_either_marker(repo, capsys):
    # requirement granularity (the fixture default): a scenario marker is the wrong kind, in either form
    _write(repo, "tests/test_old2.py", _marker("scenario", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'scenario: alpha / Old rule / Old case' is a scenario marker; this repo proves per requirement" in out
    # and a requirement marker keeps everything after the spec as its heading: no split into parts
    _write(repo, "tests/test_old2.py", _marker("requirement", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'requirement: alpha / Old rule / Old case' names no requirement in any live spec or active delta" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_scenario_repo_still_calls_a_requirement_marker_the_wrong_kind_in_either_form(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "New case") + _marker("requirement", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'requirement: alpha / Old rule / Old case' is a requirement marker; this repo proves per scenario" in out


# ---- purpose notes: where the Serves line ends ----


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
@pytest.mark.parametrize(
    ("purpose", "expected"),
    [
        # the first line already ends the Serves sentence; the rest of that paragraph and the next are text after it
        ("**Serves:** maintainers.\nOne sentence.\n\nMore text here.", "Purpose has 2 sentences after the Serves line, expected one"),
        ("**Serves:** maintainers.\nOne sentence. Two.\n\nMore.", "Purpose has 3 sentences after the Serves line, expected one"),
        # a hard-wrapped Serves line is still one line, also when it breaks after an abbreviation
        ("**Serves:** maintainers who\nrelease the plugin.\n\nOne sentence.", None),
        ("**Serves:** teams at Acme Inc.\nand friends.\n\nOne sentence.", None),
        ("**Serves:** the U.S.\nteam.\n\nOne sentence.", None),
        # a wrapped Serves line that holds two sentences is still reported
        ("**Serves:** maintainers\nwho release. And others.\n\nOne sentence.", "the Serves line holds more than one sentence"),
    ],
)
def test_text_after_a_serves_sentence_is_not_read_as_a_wrapped_serves_line(repo, capsys, purpose, expected):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0
    assert notes == ([] if expected is None else [f"NOTE purpose: {SPEC}: {expected}"])


# ---- failure paths ----


def test_git_returns_what_it_said_on_stderr(repo):
    rc, out, err = csp._git(repo, "rev-parse", "--verify", "no-such-ref")
    assert rc != 0 and out == "" and err.strip()


def test_git_that_cannot_start_returns_127_and_the_os_error(repo, monkeypatch):
    def boom(*a, **k):
        raise OSError("no git here")

    monkeypatch.setattr(csp.subprocess, "run", boom)
    assert csp._git(repo, "status") == (127, "", "no git here")


def test_a_git_failure_reading_the_base_quotes_what_git_said(repo):
    # A base that is no object: git's own words are in the message beside the exit codes.
    with pytest.raises(csp.CheckerError) as err:
        csp._base_text(repo, "0" * 40, SPEC)
    assert "git cat-file exit" in str(err.value) and "; git said: " in str(err.value)


def test_a_failed_changed_path_list_quotes_what_git_said(repo, monkeypatch):
    real = csp._git
    monkeypatch.setattr(csp, "_git", lambda root, *args: (128, "", "fatal: bad\nrevision") if args[0] == "diff" else real(root, *args))
    with pytest.raises(csp.CheckerError, match=r"git diff failed \(exit 128; git said: fatal: bad revision\)"):
        csp.changed_paths(repo, csp.resolve_base(repo, "main")[0])


class _ClosedPipe:
    """A stdout whose reader has gone away (`| head`): every write and flush raises BrokenPipeError."""

    encoding = "utf-8"

    def write(self, text):
        raise BrokenPipeError(32, "Broken pipe")

    def flush(self):
        raise BrokenPipeError(32, "Broken pipe")


def test_a_report_that_cannot_be_written_exits_two_and_says_so_even_when_the_run_was_clean(repo, capsys, monkeypatch):
    assert run(repo, capsys)[0] == 0
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2
    assert "cannot write the report" in capsys.readouterr().err


def test_a_report_that_cannot_be_written_exits_two_when_there_were_problems_too(repo, capsys, monkeypatch):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


def test_a_report_with_no_stdout_at_all_exits_two_and_does_not_raise(repo, capsys, monkeypatch):
    # `python check_spec_proof.py >&-`: descriptor 1 was closed at start, so sys.stdout is None.
    monkeypatch.setattr(sys, "stdout", None)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2
    assert "cannot write the report: standard output is closed" in capsys.readouterr().err


def test_a_report_to_a_closed_stdout_and_a_closed_stderr_still_exits_two(repo, monkeypatch):
    import io

    for name in ("stdout", "stderr"):
        closed = io.StringIO()
        closed.close()
        monkeypatch.setattr(sys, name, closed)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


def test_a_report_to_a_closed_stdout_exits_two(repo, capsys, monkeypatch):
    import io

    closed = io.StringIO()
    closed.close()
    monkeypatch.setattr(sys, "stdout", closed)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


def test_an_unknown_console_encoding_falls_back_to_ascii_escapes(monkeypatch):
    class Odd:
        encoding = "no-such-codec"

    monkeypatch.setattr(sys, "stdout", Odd())
    assert csp._console_safe("Café ✓ done") == "Caf\\xe9 \\u2713 done"


# --- #462: a fence closes only on its own marker; a requirement name drops a closing `#` run ---


def _req_names(text: str, delta: bool = False) -> list[str]:
    return [h for h, _, _ in csp._blocks(text, delta)]


@pytest.mark.parametrize(
    "opener, inner, closer",
    [
        ("```", "~~~", "```"),  # a tilde line inside a backtick fence is content
        ("~~~", "```", "~~~"),  # and the other way round
        ("````", "```", "````"),  # a shorter run does not close
        ("```", "```python", "```"),  # a run with an info string does not close
    ],
)
def test_a_mismatched_fence_marker_does_not_close_a_fence(opener, inner, closer):
    text = f"## Requirements\n\n### Requirement: Real\n\nSHALL.\n\n{opener}\n{inner}\n### Requirement: Fenced\n{closer}\n"
    assert _req_names(text) == ["Real"]
    assert csp._unclosed_fence(text) is False
    # the same fence in a delta's REMOVED section hides its example heading from the operations
    delta = f"## REMOVED Requirements\n\n### Requirement: Gone\n\n{opener}\n{inner}\n### Requirement: Fenced\n{closer}\n"
    assert csp._delta_ops(delta)[0] == {"Gone"}


@pytest.mark.parametrize("indent", ["", "   ", "    ", "        "])
@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_a_fence_indented_any_amount_counts_as_a_fence(indent, eol):
    # Pins the documented intent (`_fence_step`): a fence inside a list item sits 4 or more spaces in and still
    # renders as a fence, so indentation is not capped at 3. An indented closer closes it too.
    lines = ["## Requirements", "", "### Requirement: Real", "", "SHALL.", "", f"{indent}```",
             "### Requirement: Fenced", f"{indent}```", "", "### Requirement: After", "", "SHALL."]
    text = eol.join(lines) + eol
    assert _req_names(text) == ["Real", "After"]
    assert csp._unclosed_fence(text) is False


def test_a_fence_still_open_after_a_mismatched_marker_is_unclosed():
    assert csp._unclosed_fence("```\n~~~\nx\n") is True
    assert csp._unclosed_fence("````\n```\nx\n") is True


def test_a_mismatched_marker_in_a_statement_or_purpose_does_not_end_the_fence():
    assert "#### Scenario: hidden" in csp._statement(["SHALL.", "```", "~~~", "#### Scenario: hidden", "```", "#### Scenario: real"])
    assert "#### Scenario: real" not in csp._statement(["SHALL.", "```", "~~~", "x", "```", "#### Scenario: real"])
    purpose = "## Purpose\n\nOne.\n\n```\n~~~\n## Requirements\n```\n\nTwo.\n\n## Requirements\n"
    paras = csp._purpose_paragraphs(purpose)
    assert paras is not None and ["Two."] in paras and ["```", "~~~", "## Requirements", "```"] in paras


def test_a_closing_hash_run_is_not_part_of_a_requirement_name():
    text = "## Requirements\n\n### Requirement: Foo ##\n\nSHALL.\n\n### Requirement: C#\n\nSHALL.\n\n### Requirement: Bar #  \n\nSHALL.\n"
    assert _req_names(text) == ["Foo", "C#", "Bar"]
    delta = (
        "## RENAMED Requirements\n\n- FROM: `### Requirement: Old ##`\n- TO: `### Requirement: New ###`\n\n"
        "## REMOVED Requirements\n\n### Requirement: Gone ##\n\n- `### Requirement: Also gone #`\n\n"
        "## MODIFIED Requirements\n\n### Requirement: Mod ##\n"
    )
    removed, renames, modified = csp._delta_ops(delta)
    assert removed == {"Gone", "Also gone"} and renames == {"Old": "New"} and modified == {"Mod"}
    assert csp._removed_headings(delta) == {"Gone"}


def test_a_hash_only_requirement_name_is_empty_and_a_scenario_name_drops_a_closing_hash_run():
    text = (
        "## Requirements\n\n### Requirement: ##\n\nSHALL.\n\n### Requirement: Real\n\nSHALL.\n\n"
        "#### Scenario: Case ##\n\n#### Scenario: C#\n"
    )
    blocks = csp._blocks(text, False)
    assert [h for h, _, _ in blocks] == ["", "Real"]
    assert [s for s, _ in blocks[1][2]] == ["Case", "C#"]


def test_a_requirement_with_a_closing_hash_run_is_proven_by_its_bare_name(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Hashed ##", "SHALL.\n\n" + _scn("Hashed case"))))
    _write(repo, "tests/test_h.py", _marker("requirement", "alpha", "Hashed"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


@pytest.mark.parametrize("damage", ["missing", "syntax"])
def test_a_missing_part_module_exits_2_not_1(tmp_path, damage):
    """Review of the split (PR 550): a part that cannot be imported, as in a partial or stale
    install, must read as "could not run" (exit 2). Callers treat exit 1 as "problems found"
    and exit 2 as unchecked, so a crash on exit 1 would pass as a finding list."""
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    src = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills" / "_shared" / "scripts"
    dst = tmp_path / "scripts"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    part = dst / "spec_proof_notes.py"
    if damage == "missing":
        part.unlink()
    else:  # a half-written file, e.g. an interrupted install
        part.write_text(part.read_text(encoding="utf-8") + "\ndef broken(:\n", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-I", str(dst / "check_spec_proof.py"), "--root", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert "cannot load its parts" in r.stderr
    assert "spec_proof_notes" in r.stderr or damage == "syntax"
