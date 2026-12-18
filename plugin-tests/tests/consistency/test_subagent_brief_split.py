"""The sub-agent brief is split by concern, and each part still reaches the brief that needs it.

`subagent-brief.md` holds the five slots; the repository-state wording, the fix-brief form and the
return rules sit in three companion files. A pointer that only says where text lives lets an
orchestrator fill the slots it can see and send an agent out without the read-only block or the
foreground-gate wording, so the pointers that carry a protected rule are instructions, and these
checks pin them.
"""
from __future__ import annotations

from pathlib import Path

_REFS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "skills" / "_shared" / "references"
_ROOT = "${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/"


def _flat(name: str) -> str:
    """Whitespace-collapsed text with blockquote markers dropped, so a quoted block reads as prose."""
    lines = (ln.lstrip()[1:] if ln.lstrip().startswith(">") else ln
             for ln in (_REFS / name).read_text(encoding="utf-8").splitlines())
    return " ".join(" ".join(lines).split())


def _between(text: str, start: str, end: str) -> str:
    a = text.index(start)
    return text[a : text.index(end, a)]


def test_slot_3_tells_every_brief_to_carry_the_repository_state_wording() -> None:
    slot_3 = _between(_flat("subagent-brief.md"), "### 3. Do not touch", "### 4. Report")
    assert (f"**Every brief also carries the wording that keeps an agent from changing repository state: "
            f"read `{_ROOT}subagent-brief-read-only.md` before writing this slot.**") in slot_3
    assert "A diff reviewer gets its diff-review rule verbatim and every other dispatch its read-only block" in slot_3


def _after(text: str, marker: str) -> str:
    assert marker in text, f"{marker!r} is gone, so the slice after it would be the whole file"
    return text.split(marker, 1)[1]


def _before(text: str, marker: str) -> str:
    assert marker in text, f"{marker!r} is gone, so the slice before it would be the whole file"
    return text.split(marker, 1)[0]


def test_slot_5_tells_a_gated_brief_to_carry_the_return_wording() -> None:
    slot_5 = _between(_flat("subagent-brief.md"), "### 5. Done when", "## What the brief cannot do")
    assert (f"**A brief that names a gate or asks for evidence also carries the wording in "
            f"`{_ROOT}subagent-brief-returns.md`: read it before writing this slot,** its "
            f'"A gate that outlives your turn" and "When the evidence cannot honestly be produced"') in slot_5


def test_a_fix_brief_still_carries_the_read_only_block_and_the_return_wording() -> None:
    fix = _flat("subagent-brief-fix.md")
    intro = _before(fix, "## The fix-brief form (slot 2)")
    assert f"a fix brief also carries slot 3's read-only block from `{_ROOT}subagent-brief-read-only.md`" in intro
    assert f"the wording in `{_ROOT}subagent-brief-returns.md`" in intro
    contract = _after(fix, "## The fix-brief terminal contract (slot 5)")
    assert ("It replaces that block only: the brief still carries slot 3's read-only block from "
            '`subagent-brief-read-only.md`, and "A gate that outlives your turn" and '
            '"When the evidence cannot honestly be produced" in `subagent-brief-returns.md`.') in contract


def test_the_companion_files_hold_what_their_citers_inject() -> None:
    block = _after(_flat("subagent-brief-read-only.md"), "## The read-only block")
    for clause in ("Do NOT run `git checkout`, `switch`, `stash`, `branch`, or `worktree add`",
                   "Do NOT run `git checkout -- <path>`, `git restore`, or `git reset`, or edit or revert a file directly",
                   "Do NOT run `git commit` or `git push` unless this brief asks you to"):
        assert clause in block, clause
    dispatch = (_REFS.parents[1] / "review-change" / "references" / "dispatch.md").read_text(encoding="utf-8")
    assert dispatch.count(f"the read-only block from `{_ROOT}subagent-brief-read-only.md`") == 3
    returns = _flat("subagent-brief-returns.md")
    gate = _between(returns, "## A gate that outlives your turn", "## When the evidence cannot honestly be produced")
    assert "Run the gates this brief names in the **foreground** and report their real output." in gate
    assert "is `blocked`, never `done`**" in gate
    evidence = _between(returns, "## When the evidence cannot honestly be produced", "## Correcting a reply")
    assert "If producing the evidence this task needs would mean **authoring** the data" in evidence
    assert "Do NOT author it." in evidence


_EVIDENCE_PARTS = ("the grep hit", "the symbol signature", "the key string", "the quoted source line",
                   "≤200 chars", "`not found: <what you searched, where>`")


def test_int_cap_keeps_the_not_found_form_of_evidence() -> None:
    line = next(ln for ln in (_REFS / "review-integrity.md").read_text(encoding="utf-8").splitlines()
                if ln.startswith("- **INT-CAP"))
    for part in _EVIDENCE_PARTS:
        assert part in line, part


def test_int_cap_and_the_grounding_contract_name_the_same_evidence() -> None:
    """INT-CAP states the evidence form the review-change checklist's Grounding contract defines; the
    two copies must not drift apart."""
    checklist = " ".join((_REFS.parents[1] / "review-change" / "references" / "checklist.md")
                         .read_text(encoding="utf-8").split())
    contract = _between(checklist, "### Grounding contract", "### Context brief")
    for part in _EVIDENCE_PARTS:
        assert part in contract, part
