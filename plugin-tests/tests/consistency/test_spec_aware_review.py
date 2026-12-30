"""The spec checks on the default path: the proof checker in lite-pr and after spec-to-pr's review
fixes, and the code reviewer's spec-aware ask.

All of it is prose a model follows, so these tests read the prose at each site. Neither reviewer set
knows the ask, so the ask must reach the prompt from the caller's own text.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_SKILLS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "skills"
_ASK_FILE = _SKILLS / "_shared" / "references" / "spec-aware-review.md"
_CHECKER = "python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/check_spec_proof.py --root <work tree>"


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


# requirement: review-agents / A code reviewer checks the code against the change's specs
def test_the_ask_names_the_three_kinds_and_the_evidence() -> None:
    text = _flat(_ASK_FILE)
    ask = next(line for line in _ASK_FILE.read_text(encoding="utf-8").splitlines() if line.startswith("> "))
    for kind in ("(a) code that contradicts a requirement",
                 "(b) user-visible behaviour this change adds that no requirement or scenario describes",
                 "(c) a requirement this change adds or modifies whose marked test",
                 "would still pass if the code broke it",
                 "cite the requirement as `<spec> / <heading>` and the code line",
                 "still with no git command",
                 "Also return `spec_files_read`: the paths you read, an empty list when none was readable"):
        assert kind in ask, f"the ask lost {kind!r}"
    # Advisory: it blocks only through the one stakes filter.
    assert "blocks only when it meets `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`" in text
    assert "the prompt carries it verbatim" in text
    # No spec path, no ask; a reviewer that read no spec sets no count.
    assert "With none, leave the ask out" in text
    assert "its `spec_files_read` list is not empty; otherwise leave it out" in text


# requirement: review-agents / A code reviewer checks the code against the change's specs
@pytest.mark.parametrize("path", ["spec-to-pr/references/revise.md", "lite-pr/references/review-dispatch.md"])
def test_each_dispatcher_gives_code_reviewer_the_ask(path: str) -> None:
    text = _flat(_SKILLS / path)
    assert "${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/spec-aware-review.md" in text
    assert "the ask from that file verbatim" in text


def test_revise_round_n_does_not_repeat_the_ask() -> None:
    assert "Leave out the spec-aware ask, which is round 1 only." in _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")


# requirement: run-ledgers / Counting review findings that set the code against the specs
def test_revise_sets_the_count_only_after_a_reviewed_diff_and_a_read_spec() -> None:
    text = _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    assert "reviewed a diff and returned a non-empty `spec_files_read` list, also set the run's `spec_mismatches` now" in text
    assert "not refuted at 1b and not closed-by-disproof" in text
    # Both dispatch paths carry the list the count reads; without it the Workflow path never sets the count.
    assert "and `code-reviewer`'s `spec_files_read` list when it got the spec-aware ask" in text
    assert "spec_files_read?: [string]" in text
    assert "spec_files_read: reported.flatMap(r => r.spec_files_read ?? [])" in text


# requirement: change-workflow / Unproven requirements are reported without blocking the run
def test_lite_pr_runs_the_checker_after_tests_and_after_review_fixes() -> None:
    text = _flat(_SKILLS / "lite-pr" / "SKILL.md")
    check = text[text.index("**After the last item, the spec proof check**"):text.index("### Test")]
    assert _CHECKER in check
    assert "add the marker only above a test that really proves it, then re-run once" in check
    assert "`spec proof: not run — <stderr>` on any exit but 0 or 1 or an exit 1 with no `PROBLEM` line" in check
    assert "`changed requirements: unknown` or `changed scenarios: unknown` line as printed" in check
    assert "`<work tree>` is the root of this checkout" in check
    assert "nothing here stops the run" in check
    # The tests it writes carry the marker the checker reads, or every lite-pr run reports them all.
    assert "carries a comment line `requirement: <spec> / <heading>` above it" in text
    fixes = text[text.index("3. **Commit the fixes.**"):]
    assert "once Implement's spec proof check has re-run, and any file a marker edit touched" in fixes


# requirement: change-workflow / Unproven requirements are reported without blocking the run
def test_spec_to_pr_runs_the_checker_with_root_and_after_each_fix_commit() -> None:
    checks = _flat(_SKILLS / "spec-to-pr" / "references" / "implement-checks.md")
    assert _CHECKER in checks
    assert "Any exit but 0 or 1, or exit 1 with no `PROBLEM` line, means it did not run" in checks
    revise = _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    assert "**Re-run the spec proof check** after each fix commit" in revise
    assert "It reports only and does not `warn` Revise." in revise
    # The one merge a problem holds back is the run's own.
    single = _flat(_SKILLS / "_shared" / "references" / "single-merge.md")
    assert "Any exit but 0 → `spec proof: <its first PROBLEM line, or the last stderr line>`" in single


def test_autopilot_names_lite_pr_review_dispatch() -> None:
    text = _flat(_SKILLS / "autopilot" / "SKILL.md")
    assert "${CLAUDE_PLUGIN_ROOT}/skills/lite-pr/references/review-dispatch.md" in text
