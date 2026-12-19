"""INT-CAP and INT-SYC are defined once, in `_shared/references/review-integrity.md`.

They used to be defined twice, in the review-change checklist and in spec-to-pr's Revise, with
different wording: one closed a finding on quoted evidence, the other on a re-read. Callers named
different homes for them, so two readers applied two rules. The owner chose the checklist's wording
and one shared home; these tests keep a second definition from coming back.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_PLUGIN = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
_SKILLS = _PLUGIN / "skills"
_HOME = _SKILLS / "_shared" / "references" / "review-integrity.md"
_HOME_REL = "skills/_shared/references/review-integrity.md"

# A definition is a bold label naming the rule ("**INT-CAP (no capitulation).**", or the old
# Revise form "**Done needs defect-gone evidence (INT-CAP / INT-SYC).**"), or the rule's own
# defining sentence. Bold spans are paired left to right, so the text between one span's closing
# `**` and the next span's opening `**` is never read as a span.
_BOLD_SPAN = re.compile(r"\*\*(.+?)\*\*")
_RULE_NAME = re.compile(r"\bINT-(?:CAP|SYC)\b")
_DEFINING_PHRASES = (
    "A finding closes on quoted evidence the defect is gone",
    "is a hypothesis to verify against source",
    # Revise's old body, which could come back without its label.
    "re-read of the corrected hunk",
)


def definitions(text: str) -> list[str]:
    """Each place in `text` that defines INT-CAP or INT-SYC rather than citing it."""
    # Case-folded, so a definition re-capitalised at the start of a sentence still counts.
    flat = " ".join(text.split()).casefold()
    # Pair per paragraph, so a stray `**` (a glob, `**kwargs`) elsewhere cannot shift the pairing.
    paragraphs = (" ".join(p.split()) for p in re.split(r"\n\s*\n", text))
    labels = [span for p in paragraphs for span in _BOLD_SPAN.findall(p) if _RULE_NAME.search(span)]
    return labels + [p for p in _DEFINING_PHRASES if p.casefold() in flat]


def _shipped() -> dict[str, str]:
    return {p.relative_to(_PLUGIN).as_posix(): p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(_PLUGIN.rglob("*")) if p.is_file() and p.suffix in {".md", ".py", ".yaml", ".json"}}


def test_the_home_defines_both_rules_in_the_checklists_wording() -> None:
    flat = " ".join(_HOME.read_text(encoding="utf-8").split())
    assert "**INT-CAP (no capitulation).** A finding closes on quoted evidence the defect is gone" in flat
    assert ("never on an attempted edit, an edit at the line the finding named, a delegate's \"done\", a "
            "spent round budget") in flat
    assert "reads as reviewed and fixed; one that cannot be shown resolved stays open." in flat
    # Revise's copy named the need to ship as an excuse; the merged rule keeps it, with its reason.
    assert "a spent round budget or the change needing to ship, because a finding closed without that evidence reads as reviewed and fixed" in flat
    assert "**INT-SYC (no sycophancy).**" in flat
    assert "so a READY verdict rests on your own grounded verifications, never on the change's self-description." in flat
    # Revise's re-read of the corrected hunk, and "that's already handled" needing it, survive the merge,
    # as the method of getting INT-CAP's quoted evidence and never as a weaker bar of its own.
    assert ("**Under INT-CAP and INT-SYC, in spec-to-pr's Revise** (a code-review fix round)") in flat
    assert ("a finding is recorded Applied only on INT-CAP's quoted evidence, taken from a re-read of the "
            "corrected hunk that shows the defect gone, and \"that's already handled\" or \"the delegate "
            "fixed it\" needs the same quoted read") in flat


def test_no_shipped_file_but_the_home_defines_int_cap_or_int_syc() -> None:
    texts = _shipped()
    assert len(texts) > 50, "the scan found too few shipped files to mean anything"
    assert definitions(texts[_HOME_REL]), "the home no longer defines the rules"
    elsewhere = {rel: found for rel, text in texts.items() if rel != _HOME_REL and (found := definitions(text))}
    assert elsewhere == {}, f"a second definition of INT-CAP / INT-SYC: {elsewhere}; cite {_HOME_REL} instead"


@pytest.mark.parametrize("rel", [
    "review-change/references/checklist.md",
    "spec-to-pr/references/revise.md",
    "multi-spec/references/review-gate.md",
    "lite-pr/SKILL.md",
    "_shared/references/subagent-brief.md",
    "_shared/references/runtime-rules.md",
])
def test_every_user_points_at_the_home(rel: str) -> None:
    text = (_SKILLS / rel).read_text(encoding="utf-8")
    assert "INT-CAP" in text and "review-integrity.md" in text, f"{rel} names INT-CAP without its home"


def test_the_shared_readme_lists_the_home() -> None:
    assert "| `review-integrity.md` |" in (_SKILLS / "_shared" / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("text", [
    "- **INT-CAP (no capitulation).** A finding closes on evidence.",
    "**Done needs defect-gone evidence (INT-CAP / INT-SYC).** A Critical is Applied only when",
    "- **INT-SYC (no sycophancy).** Claims are hypotheses.",
    "What the author asserts is a hypothesis to verify against source with checks 1 and 0a–0l.",
    "A finding closes on quoted evidence the defect is\ngone, never on an edit.",
    "Every claim IS A HYPOTHESIS TO VERIFY AGAINST SOURCE before the verdict.",
    "**Done needs defect-gone evidence.** A Critical/Important is **Applied** only when a re-read of the "
    "corrected hunk shows the defect gone.",
])
def test_the_detector_catches_a_definition(text: str) -> None:
    assert definitions(text), text


@pytest.mark.parametrize("text", [
    "Apply INT-CAP and INT-SYC, defined once in `review-integrity.md`.",
    "the no-capitulation and no-sycophancy rules (`INT-CAP` / `INT-SYC`) in `review-integrity.md`",
    "**Done needs defect-gone evidence.** A finding is **Applied** only as INT-CAP and INT-SYC allow. "
    "**SIR-TEST:** a letter-only fix needs a test.",
])
def test_the_detector_passes_a_citation(text: str) -> None:
    assert not definitions(text), text
