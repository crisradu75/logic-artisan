"""The blocking-findings filter is stated once, and no shipped file restates it differently.

`_shared/references/blocking-findings.md` is the one definition of which review findings
are fixed in a change (the blocking ones) and which go to `TODO.md`. A skill that says
"fix every Critical and Important" sends back the old rule: it spends a fix round on a
finding the filter calls non-blocking, and nothing else notices because each file reads
correctly alone.

Two checks. The reference must hold the floor, the default list and the blocking cases.
And no other shipped file may tell its reader to fix, apply or triage *every* Critical
and Important finding without saying "blocking". The rule for the copies of the protected
list is held by `test_cla_setup_rules_match_config.py`; this file holds the filter.
"""

from __future__ import annotations

import re
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
_REFERENCE = _PLUGIN_ROOT / "skills" / "_shared" / "references" / "blocking-findings.md"

# Four forms of "every Critical and Important finding is dealt with", none saying "blocking":
#   active   "fix every Critical and Important", "Apply all Critical/Important findings"
#   split    "fix all Critical and all Important"
#   passive  "Every Critical and Important finding is fixed"
#   verbless "0 Critical+Important after cap"
# A word between the quantifier and "Critical" is allowed unless it is "blocking".
# Severity definitions, ledger notes about old records and "N Critical or Important
# findings that block a merge" do not match: none pairs a quantifier or a count with
# one of these verbs, and the verbless form excludes a trailing "that block".
_SEP = r"\s*(?:/|\+|,|and|or)\s*"
_VERB = r"(?:apply|applies|fix|fixes|triage|triages|address|addresses|resolve|resolves)"
_QUANT = r"(?:every|all|each)"
_PAIR = rf"(?:(?!blocking\b)\w+\s+)?Critical{_SEP}(?:{_QUANT}\s+)?Important"
_RESTATED_FILTER = re.compile(
    rf"\b{_VERB}\s+{_QUANT}\s+{_PAIR}"
    rf"|\b{_QUANT}\s+{_PAIR}(?:\s+\w+){{0,2}}?\s+(?:is|are|was|were|gets|get|must be)\s+"
    r"(?:fixed|applied|triaged|addressed|resolved)\b"
    rf"|\b(?:0|zero)\s+Critical(?:/|\+){{1}}Important\b(?!\s+findings?\s+that\s+block)",
    re.IGNORECASE,
)


def _flat(path: Path) -> str:
    """The file's text on one line, so a wrapped sentence still matches."""
    return " ".join(path.read_text(encoding="utf-8").split())


def restated_filters(text: str) -> list[str]:
    """Each phrase in `text` that says to fix every Critical and Important finding."""
    return [m.group(0) for m in _RESTATED_FILTER.finditer(" ".join(text.split()))]


def test_the_reference_holds_the_floor_the_default_list_and_the_blocking_cases() -> None:
    text = _flat(_REFERENCE)
    # The three conditions under which a finding blocks.
    assert "It touches a protected area." in text
    assert "It is a real correctness bug in what the change ships." in text
    assert "It leaves something unbuildable or unproven." in text
    assert "`openspec validate --strict`" in text
    # A protected-area finding is never filtered out.
    assert "A grounded finding that is not pre-existing and names a protected area is never non-blocking." in text
    # A brief to a no-read agent carries the tag section with the rest.
    assert ("the three conditions, \"Grounded, suspected and pre-existing\", \"What is protected\", "
            "and the repo's Stakes section") in text
    tags = text.split("## Grounded, suspected and pre-existing", 1)[1].split("## What is protected", 1)[0]
    assert "Only a **grounded** finding that is not pre-existing and meets a condition above blocks a merge" in tags
    # Grounded is a traced path; anything assumed is suspected.
    assert "cited the line and traced the failing input or path through code it read" in tags
    assert "rests on code the reviewer did not read or on runtime behaviour it assumed" in tags
    # Pre-existing is judged against the base revision, not by where the line sits.
    assert "present and reachable the same way on the base revision, without this change" in tags
    assert "One the change causes, exposes or makes worse, in any line, is not pre-existing." in tags
    # Tags fail safe: untagged or unknown values count as grounded and not pre-existing.
    assert "A finding with no confidence tag" in tags
    assert "or with any value other than `suspected` (such as `high` or `likely`), counts as grounded" in tags
    assert "one with no `pre_existing` value counts as not pre-existing" in tags
    # The orchestrator, not a no-read filter agent, opens the cited code.
    assert "**The orchestrator checks these rows itself, never a filter agent that reads no files:**" in tags
    assert ("every suspected or pre-existing finding that names a protected area, and every suspected "
            "Critical. It opens the code the finding cites") in tags
    assert "a pre-existing one the change makes reachable or worse is not pre-existing" in tags
    # A row the read cannot settle fails safe: it blocks, carrying the step that would settle it.
    assert "One the read refutes stays non-blocking." in tags
    assert ("One the read can neither confirm nor refute (it depends on runtime behaviour, say) blocks, "
            "carrying the reviewer's \"what would settle it\" step") in tags
    # Nothing non-blocking is dropped.
    assert "**Every non-blocking finding is recorded with its tags**" in tags
    # The default list, used with no Stakes section.
    default = text.split("The default list", 1)[1].split("The floor", 1)[0]
    for area in ("money", "personal data", "accessibility", "the user's own files", "anything shipped to other repos"):
        assert area in default, f"blocking-findings.md default list lacks {area}"
    # The floor, protected whatever the Stakes list says.
    floor = text.split("The floor", 1)[1].split("## What a fix buys", 1)[0]
    for area in ("security", "safety of writes to a user's files", "honesty claims"):
        assert area in floor, f"blocking-findings.md floor lacks {area}"
    # What a fix buys: both triggers stay distinct.
    assert "The by-hand mutation check" in text and "A second review round" in text


_SKILLS = _PLUGIN_ROOT / "skills"


def test_revise_carries_the_tags_through_the_merge_and_checks_cited_code_itself() -> None:
    """Revise's merge keeps the tags the filter reads, and its filter agent reads no code, so the
    orchestrator's check of suspected and pre-existing protected-area rows must be stated there."""
    revise = _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    assert "{findings: [{severity, confidence?, pre_existing?, file, line, summary}]" in revise
    merge = "`grounded` over `suspected`, `pre_existing` only when every merged finding has it"
    assert revise.count(merge) == 2, "both the by-hand merge and dedupeByFileAndLine state the tag rules"
    step = revise.split("1b. **Filter: which findings block a merge?**", 1)[1].split("2. **Triage", 1)[0]
    assert ("(the three conditions, \"Grounded, suspected and pre-existing\", the floor and the default list)"
            in step)
    assert "each with its quoted evidence and its tags" in step
    assert ("for each suspected or pre-existing row that names a protected area, and each suspected "
            "Critical, open the code it cites with `Read`") in step
    assert "is relabelled `blocks`" in step
    assert ("and so is one the read can neither confirm nor refute, carrying the reviewer's \"what would "
            "settle it\" step; only a row the read refutes stays `non-blocking`") in step


def test_an_unattended_count_takes_the_orchestrators_relabels_not_the_raw_tags() -> None:
    """A row the orchestrator confirmed still says `suspected` in the agent's report; a re-count by
    tag would drop it, write `deferred: 0` and let an unattended run merge it."""
    loop = _flat(_SKILLS / "multi-lite" / "references" / "candidate-loop.md")
    assert ("Count the verdicts after that file's orchestrator check, not the raw tags: a suspected or "
            "pre-existing row the check relabelled blocking counts as blocking") in loop
    assert "`relabelled blocking: <what the check read>` for a relabelled row, so a resume keeps the verdict" in loop
    autopilot = _flat(_SKILLS / "autopilot" / "SKILL.md")
    assert ("counting the verdicts after the orchestrator check in `blocking-findings.md`, so a suspected or "
            "pre-existing row it relabelled blocking counts whatever tag the report carries") in autopilot
    assert "each relabel with what the check read, in `deferred` and under `## Deferred findings`" in autopilot


def test_every_site_that_writes_non_blocking_findings_keeps_their_tags() -> None:
    sites = {
        "lite-pr/SKILL.md": "suspected and pre-existing ones included: append them to the repo-root "
                            "`TODO.md` (create it if absent), one line each with its severity and tags",
        "autopilot/SKILL.md": "Every non-blocking finding, at any severity and including suspected and "
                              "pre-existing ones, goes to `TODO.md`, one line with its severity and tags.",
        "spec-to-pr/references/handoff.md": "[<original label: Critical, Important or Suggestion>]"
                                            "[ suspected][ pre-existing] <path:line> <issue>",
    }
    for rel, phrase in sites.items():
        assert phrase in _flat(_SKILLS / rel), f"{rel} drops a non-blocking finding's tags"


def test_the_detector_fires_on_a_restated_filter_and_not_on_the_correct_wording() -> None:
    for bad in (
        "Fix every Critical and Important finding before the PR opens.",
        "Apply every Critical/Important finding as a direct Edit.",
        "triage all Critical+Important findings",
        "Fix every open Critical or Important\nfinding.",
    ):
        assert restated_filters(bad), f"detector missed: {bad!r}"
    for good in (
        "Apply every blocking finding as a direct Edit.",
        "Apply every finding that blocks the merge.",
        "A Critical or Important is Applied only when the defect is shown gone.",
        "every Critical/Important finding triaged Deferred-Known-Issue",
        "0 Critical or Important findings that block a merge",
        "a record from before the filter counted every Critical and Important, and the retro reads both alike",
        "Critical: data loss. Important: a wrong result a user would see.",
        "✓ 0 blocking findings after cap",
    ):
        assert not restated_filters(good), f"detector flagged the correct wording: {good!r}"


def test_no_shipped_file_restates_the_blocking_filter_differently() -> None:
    hits = {}
    for path in sorted(_PLUGIN_ROOT.rglob("*")):
        if path.suffix not in (".md", ".py") or not path.is_file():
            continue
        found = restated_filters(path.read_text(encoding="utf-8"))
        if found:
            hits[str(path.relative_to(_PLUGIN_ROOT))] = found
    assert not hits, (
        f"these files tell the reader to fix every Critical and Important finding; "
        f"the rule is `_shared/references/blocking-findings.md` (fix the blocking ones, "
        f"send the rest to TODO.md): {hits}"
    )
