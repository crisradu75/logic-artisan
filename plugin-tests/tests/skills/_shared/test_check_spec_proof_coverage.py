"""Tests for `check_spec_proof.py`: which requirements and scenarios a marker or manual line proves, archived and active deltas, the facts line, prompt halves and waiting lines, and the base-comparison errors. One of the files split from `test_check_spec_proof.py`; helpers are in `check_spec_proof_harness.py`."""

from __future__ import annotations
from check_spec_proof_harness import FACTS, NEW_REQ, SPEC, _REPO, _SCRIPT, _delta_text, _git, _marker, _problems, _scenario_repo, _scn, _spec_text, _write, csp, repo, run  # noqa: F401
import subprocess
import sys
from pathlib import Path
import pytest


_REAL_RUN = subprocess.run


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
    monkeypatch.setattr(csp._proc, "find_program", lambda name: None)
    code, out, _ = run(repo, capsys, "--validate")
    assert code == 0 and "validate: skipped" in out


def test_validate_failure_is_a_problem(repo, capsys, monkeypatch):
    # Only openspec's lookup is faked; any other name keeps the real `find_program`.
    real_find = csp._proc.find_program
    monkeypatch.setattr(csp._proc, "find_program", lambda name: sys.executable if name == "openspec" else real_find(name))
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
