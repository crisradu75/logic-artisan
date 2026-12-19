"""spec-to-pr and review-change: design alternatives, spec kept true, current PR body, wording fixes.

Prose a model reads, so each test pins what text can show: the sentence is in the place the run reads
it, and the wording defect it replaced is gone.
"""
from __future__ import annotations

import re
from pathlib import Path

_SKILLS = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills"
_SKILL = _SKILLS / "spec-to-pr" / "SKILL.md"
_HANDOFF = _SKILLS / "spec-to-pr" / "references" / "handoff.md"
_CHECKLIST = _SKILLS / "review-change" / "references" / "checklist.md"
_REVIEW_SKILL = _SKILLS / "review-change" / "SKILL.md"


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _section(text: str, heading: str) -> str:
    match = re.search(rf"^### {re.escape(heading)}\n(.*?)(?=^#{{2,3}} )", text, re.S | re.M)
    assert match, f"no '### {heading}' section"
    return match.group(1)


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_round_n_reruns_each_cited_search_instead_of_trusting_the_agent() -> None:
    """A round-2 agent can cite a search and still leave hits out of its list. The orchestrator
    re-runs the cited command, so the agent's word is not the evidence."""
    revise = _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    step_1 = revise.split("## For each round", 1)[1].split("1b. **Filter", 1)[0]
    for wanted in ("On a round ≥2 that asked the enumeration question (not one the skip rule above exempts)",
                   "because the agent's word is not the evidence",
                   "re-run the `searched:` command it cites and compare the hits with its list",
                   "the re-run succeeds, covers the named resource, and finds nothing the list left out",
                   "check each omitted hit yourself before triaging",
                   "**Cited but unusable** (the re-run fails, or its pattern or paths are too narrow for the named resource)",
                   "record Handoff Issue `round N enumeration unverified`",
                   "uncited again → Handoff Issue `round N enumeration uncited`",
                   "An omitted hit you confirm is a new finding: it enters this round's counts and triage."):
        assert wanted in step_1, f"Round N's enumeration check lost {wanted!r}"
    assert "The comparison changes no counts" not in step_1


# requirement: run-ledgers / The spec-to-pr run record rides its pull request
def test_handoff_prints_one_line_for_a_skipped_or_failed_closing_commit() -> None:
    text = _flat(_HANDOFF)
    step_6 = text.split("## 6. Commit the run-log line", 1)[1]
    assert ("After the report, print one more line naming every commit or push of this phase that was "
            "skipped or failed:** §3's `docs: TODO.md` commit or push, §5's append, or this step's commit or push.") in step_6
    assert "say so in the report" not in step_6


# requirement: change-workflow / A protected change records its rejected alternatives
def test_propose_asks_a_protected_change_to_list_its_rejected_alternatives() -> None:
    propose = " ".join(_section(_SKILL.read_text(encoding="utf-8"), "Propose").split())
    for wanted in ("touches a protected area", "lists its rejected alternatives in `design.md`",
                   "one line each", "`none considered` is a valid entry"):
        assert wanted in propose, f"Propose lost {wanted!r}"


# requirement: change-workflow / A build that departs from the spec updates the spec
def test_implement_edits_the_delta_spec_when_the_build_departs_on_purpose() -> None:
    implement = " ".join(_section(_SKILL.read_text(encoding="utf-8"), "Implement").split())
    assert "departs from a requirement on purpose" in implement
    assert "edit the change's delta spec in the same commit" in implement
    assert "re-run `openspec validate <change-name> --strict`" in implement


# requirement: change-workflow / The pull request body is current after the review rounds
def test_handoff_refreshes_the_risk_and_checks_lines_and_keeps_the_rest() -> None:
    text = _flat(_HANDOFF)
    for wanted in ("check that the PR body still describes the branch as it is now",
                   "its `Risk:` and `Checks:` clauses are current",
                   "Update only those two clauses within the one-liner",
                   "Keep the rest of the one-liner", "\"Stacked on #N.\"", "\"Closes openspec/changes/<name>/.\"",
                   "add no log of the review",
                   "`Risk: <level> — <reason>; reviewers: <list>.`"):
        assert wanted in text, f"handoff.md lost {wanted!r}"


def test_the_high_yield_check_count_leaves_out_the_overlay_labels() -> None:
    for path in (_SKILL, _REVIEW_SKILL):
        text = _flat(path)
        assert "12 high-yield" not in text, f"{path.parent.name} still advertises 12 checks"
        assert "the 8 high-yield checks (`0a`–`0e`, `0j`–`0l`; a repo overlay may add `0f`–`0i`)" in text


def test_generic_checks_0a_to_0c_name_no_one_stack() -> None:
    text = _CHECKLIST.read_text(encoding="utf-8")
    start = text.index("0a. **Symbol reality check**")
    end = text.index("0d. **Idempotency")
    block = text[start:end]
    for stack_word in ("TypeScript", "React", "i18n", "dashboard.example.label", "JSON"):
        assert stack_word not in block, f"checks 0a-0c still name {stack_word!r}"
    assert "translation files" not in text.split("Source files are authoritative", 1)[1].split("\n", 1)[0]


def test_review_change_says_it_only_reports_and_names_what_spec_to_pr_reads() -> None:
    text = _REVIEW_SKILL.read_text(encoding="utf-8")
    description = re.search(r'^description: "(.*)"$', text, re.M).group(1)
    assert "Reports only and edits nothing" in description
    body = " ".join(text.split())
    assert "reads `checklist.md` directly, and `dispatch.md` only for a large change" in body
    assert "also read directly by" not in body


def test_the_references_list_files_each_shared_file_under_one_read_condition() -> None:
    refs = _SKILL.read_text(encoding="utf-8").split("## References", 1)[1]
    trigger, revising = refs.split("Only when revising the skill:", 1)
    revising = revising.split("Shared, under", 1)[0]
    assert "`design-tradeoffs.md`" in revising and "`design-tradeoffs.md`" not in trigger
    for cited in ("blocking-findings.md", "test-quality.md", "orchestration-economy.md"):
        assert f"`{cited}`" in trigger, f"{cited} is cited in the body but not listed"
    assert "`implement-checks.md`" in trigger
    assert (_SKILLS / "spec-to-pr" / "references" / "implement-checks.md").is_file()


# requirement: change-workflow / The pull request body is current after the review rounds
def test_the_output_table_does_not_limit_the_body_update_to_issues() -> None:
    row = next(line for line in _SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("| PR body update (Handoff"))
    assert "only when issues exist" not in row
    assert "after any Revise fix round" in row and "`Risk:` and `Checks:` clauses" in row
    assert "when issues or a Test-phase `confirmed cause:` line exist" in row
