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


def test_slot_5_tells_a_gated_brief_to_carry_the_return_wording() -> None:
    slot_5 = _between(_flat("subagent-brief.md"), "### 5. Done when", "## What the brief cannot do")
    assert (f"**A brief that names a gate or asks for evidence also carries the wording in "
            f"`{_ROOT}subagent-brief-returns.md`: read it before writing this slot,**") in slot_5


def test_a_fix_brief_still_carries_the_read_only_block_and_the_return_wording() -> None:
    fix = _flat("subagent-brief-fix.md")
    intro = fix.split("## The fix-brief form (slot 2)", 1)[0]
    assert f"a fix brief also carries slot 3's read-only block from `{_ROOT}subagent-brief-read-only.md`" in intro
    assert f"the wording in `{_ROOT}subagent-brief-returns.md`" in intro
    contract = fix.split("## The fix-brief terminal contract (slot 5)", 1)[1]
    assert ('It replaces that block only: the brief still carries "A gate that outlives your turn" and '
            '"When the evidence cannot honestly be produced" in `subagent-brief-returns.md`.') in contract


def test_the_companion_files_hold_what_their_citers_inject() -> None:
    read_only = _flat("subagent-brief-read-only.md")
    block = read_only.split("## The read-only block", 1)[1]
    assert "Do NOT run `git checkout`, `switch`, `stash`, `branch`, or `worktree add`" in block
    dispatch = (_REFS.parents[1] / "review-change" / "references" / "dispatch.md").read_text(encoding="utf-8")
    assert dispatch.count(f"the read-only block from `{_ROOT}subagent-brief-read-only.md`") == 3
    returns = _flat("subagent-brief-returns.md")
    assert "is `blocked`, never `done`**" in returns and "## Correcting a reply" in returns


def test_int_cap_keeps_the_not_found_form_of_evidence() -> None:
    line = next(ln for ln in (_REFS / "review-integrity.md").read_text(encoding="utf-8").splitlines()
                if ln.startswith("- **INT-CAP"))
    for part in ("the grep hit", "the symbol signature", "the key string", "the quoted source line",
                 "trimmed to ≤200 chars", "an explicit `not found: <what you searched, where>`"):
        assert part in line, part
