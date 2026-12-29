"""lite-pr's bug-fix, description-rewrite and duplicate-match rules, read from its SKILL.md.

The rules are prose a model follows, so these tests read the prose: each pins the sentence that
carries the rule, so deleting it fails here.
"""

from __future__ import annotations

from pathlib import Path

_LITE_PR = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills" / "lite-pr"
_SKILL = (_LITE_PR / "SKILL.md").read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _line(prefix: str) -> str:
    return next(line for line in _SKILL.splitlines() if line.startswith(prefix))


# requirement: lite-change-workflow / A bug fix starts with its regression test
def test_a_bug_fix_test_comes_in_step_1_before_the_code_change_and_records_a_missing_seam() -> None:
    step = _flat(_line("1. Make the code change."))
    assert step.index("write its regression test first") > step.index("Make the code change")
    assert "`/cla:diagnose` Phase 5" in step
    assert "only then the fix" in step
    assert "no regression test: no correct seam for <cause>" in step
    assert "`Checks:` line" in step
    assert "write no `cla.io/feedback/` file" in step


# requirement: lite-change-workflow / A bug fix starts with its regression test
def test_a_bug_fix_test_written_after_the_fix_is_routed_to_the_stash_or_revert_check() -> None:
    step = _flat(_line("1. Make the code change."))
    assert "test comes after the fix" in step
    assert "${CLAUDE_PLUGIN_ROOT}/skills/lite-pr/references/regression-test-first.md" in step
    ref = _flat((_LITE_PR / "references" / "regression-test-first.md").read_text(encoding="utf-8"))
    assert "stash or revert the fix and watch the new test go red" in ref
    assert "non-vacuity" in ref or "not_vacuous" in ref, "the guard-shaped branch of the rule was dropped"


# requirement: lite-change-workflow / The pull request description describes the branch as it is
def test_the_fix_round_rewrites_the_pr_description_and_keeps_the_risk_and_checks_lines() -> None:
    step = _flat(_line("3. **Commit the fixes.** Stage the fixed files"))
    assert "rewrite the PR description" in step
    assert "describes the branch as it is now, with no log of the review" in step
    assert "Keep the `Risk:` line on one line in its format and the `Checks:` line in its format" in step
    assert "\"Change a pull request's description\" in" in step and "file outside the working tree" in step
    # The Ship step's Checks list names the no-seam note the Implement step records.
    ship = _flat(_line("Before it opens the PR, make the risk call"))
    assert "no-seam (`no regression test: no correct seam for <cause>`) note" in ship


# requirement: lite-change-workflow / The pull request says what was checked
def test_the_ship_checks_line_names_the_no_seam_note_next_to_the_risk_line() -> None:
    ship = _flat(_line("Before it opens the PR, make the risk call"))
    assert "`Risk: <level> — <reason>; reviewers: <list>.`" in ship
    assert "one `Checks:` line" in ship
    assert "no-seam (`no regression test: no correct seam for <cause>`) note" in ship


# requirement: lite-change-workflow / A duplicate match shares a concrete detail
def test_a_duplicate_match_shares_a_concrete_detail_and_is_confirmed_by_the_user() -> None:
    plan = _flat(_SKILL)
    assert "A match shares a concrete detail with the change (a function name, error text or file path), not only key words." in plan
    assert "show it and wait for their reply to confirm it" in plan


def test_the_stop_list_names_the_git_state_halt() -> None:
    """Review of the skill found stop lists that left out the question halt Ship describes. The list
    is now stated once, in Autonomy."""
    autonomy = _flat(_SKILL.split("\n## Autonomy", 1)[1].split("\n## ", 1)[0])
    assert "plain-text question halt" in autonomy


def test_an_empty_spec_validation_is_not_a_pass_in_an_openspec_repo() -> None:
    """A trim once dropped "not a pass" and let "skip" cover every repo, so an OpenSpec repo that
    validated nothing read as clean. spec-to-pr's archive.md states the same outcome."""
    skill = _flat(_SKILL)
    assert "`No items found to validate.` is **not** a pass" in skill
    assert "In a repo that does not use OpenSpec, say so once and skip the step; in one that does, find why nothing was checked and fix it" in skill
    assert "until the `Totals:` line of `openspec validate --specs` names at least one item" in skill
    assert "record `spec validation: nothing checked — <reason>` on the PR's `Checks:` line" in skill


def test_the_plan_posts_then_searches_for_duplicates_then_implements() -> None:
    plan = _flat(_line("Post the plan"))
    assert "Post the plan in the conversation as plain text, run the duplicate search below, then go to Implement" in plan


def test_review_fixes_widen_to_other_reads_of_the_guarded_input() -> None:
    """The sibling-site grep widens a fix; it survived the cut of the self-read step."""
    step = _flat(_line("1. Filter, then triage."))
    assert "grep the same file for every other place that reads that same input" in step


# requirement: lite-change-workflow / The pull request description describes the branch as it is
def test_spec_to_pr_revise_does_not_rewrite_the_one_line_pr_body() -> None:
    """Only lite-pr rewrites the description. spec-to-pr's body is one minimal line written by Ship and
    Handoff, which keep `Stacked on #N.` and `Closes openspec/changes/<name>/.` verbatim."""
    revise = (_LITE_PR.parent / "spec-to-pr" / "references" / "revise.md").read_text(encoding="utf-8")
    assert "describes the branch as it is now" not in _flat(revise)
