"""The spec checks on the default path: the proof checker in lite-pr and after spec-to-pr's review
fixes, and the code reviewer's spec-aware ask.

All of it is prose a model follows, so these tests read the prose at each site. A `pr-review-toolkit`
reviewer does not know the ask, so the ask must reach the prompt from the caller's own text.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_SKILLS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "skills"
_ASK_FILE = _SKILLS / "_shared" / "references" / "spec-aware-review.md"
_CHECKER = "python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/check_spec_proof.py"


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
                 "cite the requirement as `<spec> / <heading>` and the code line"):
        assert kind in ask, f"the ask lost {kind!r}"
    # Advisory: it blocks only through the one stakes filter.
    assert "blocks only when it meets `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`" in text
    assert "the prompt carries it in full" in text


# requirement: review-agents / A code reviewer checks the code against the change's specs
@pytest.mark.parametrize("path", ["spec-to-pr/references/revise.md", "lite-pr/references/review-dispatch.md"])
def test_each_dispatcher_gives_code_reviewer_the_ask(path: str) -> None:
    text = _flat(_SKILLS / path)
    assert "${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/spec-aware-review.md" in text
    assert "the ask from that file verbatim" in text


# requirement: run-ledgers / Counting review findings that set the code against the specs
def test_revise_sets_the_count_where_triage_closes_round_one() -> None:
    text = _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    assert "also set the run's `spec_mismatches` now" in text


# requirement: change-workflow / The proof check runs after the tests and after review fixes
def test_lite_pr_runs_the_checker_after_tests_and_after_review_fixes() -> None:
    text = _flat(_SKILLS / "lite-pr" / "SKILL.md")
    step5 = text[text.index("5. **Spec proof check**"):text.index("### Test")]
    assert _CHECKER in step5
    assert "nothing here stops the run" in step5
    # The tests it writes carry the marker the checker reads, or every lite-pr run reports them all.
    assert "carries a comment line `requirement: <spec> / <heading>` above it" in text
    fixes = text[text.index("3. **Commit the fixes.**"):]
    assert "once Implement's spec proof check (step 5) has re-run on them" in fixes


# requirement: change-workflow / The proof check runs after the tests and after review fixes
def test_spec_to_pr_reruns_the_checker_after_each_fix_commit() -> None:
    text = _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    assert "**Re-run the spec proof check** after each fix commit" in text
    assert "It reports only and does not `warn` Revise." in text
