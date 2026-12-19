"""The sub-agent brief is split by concern, and each part still reaches the brief that needs it.

`subagent-brief.md` holds the five slots; the repository-state wording, the fix-brief form and the
return rules sit in three companion files. A pointer that only says where text lives lets an
orchestrator fill the slots it can see and send an agent out without the read-only block or the
foreground-gate wording, so the pointers that carry a protected rule are instructions, and these
checks pin them.
"""
from __future__ import annotations

from pathlib import Path

import pytest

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
    assert ("A diff reviewer gets its diff-review rule verbatim, any other dispatch that only reads gets "
            "the read-only block, and a dispatch that builds or fixes gets the editing block") in slot_3


def _after(text: str, marker: str) -> str:
    assert marker in text, f"{marker!r} is gone, so the slice after it would be the whole file"
    return text.split(marker, 1)[1]


def _before(text: str, marker: str) -> str:
    assert marker in text, f"{marker!r} is gone, so the slice before it would be the whole file"
    return text.split(marker, 1)[0]


def test_slot_5_tells_a_gated_brief_to_carry_the_return_wording() -> None:
    slot_5 = _between(_flat("subagent-brief.md"), "### 5. Done when", "## What the brief cannot do")
    assert (f"**A brief that names a gate or asks for evidence also carries the wording in "
            f"`{_ROOT}subagent-brief-returns.md`: read it before writing this slot.** The brief carries "
            f'that file\'s "A gate that outlives your turn" and "When the evidence cannot honestly be produced"') in slot_5


# requirement: change-workflow / A helper that builds or fixes edits only its own files
def test_a_fix_brief_carries_the_editing_block_and_the_return_wording() -> None:
    fix = _flat("subagent-brief-fix.md")
    intro = _before(fix, "## The fix-brief form (slot 2)")
    assert f"a fix brief also carries slot 3's editing block from `{_ROOT}subagent-brief-read-only.md`" in intro
    assert "never the read-only block" in intro
    assert f"the wording in `{_ROOT}subagent-brief-returns.md`" in intro
    contract = _after(fix, "## The fix-brief terminal contract (slot 5)")
    assert (f"It replaces that block only: the brief still carries slot 3's editing block from "
            f'`{_ROOT}subagent-brief-read-only.md`, and "A gate that outlives your turn" and '
            f'"When the evidence cannot honestly be produced" in `{_ROOT}subagent-brief-returns.md`.') in contract
    assert "read-only block from" not in fix


def _section(name: str, heading: str) -> str:
    """The text under one `## ` heading, up to the next."""
    text = (_REFS / name).read_text(encoding="utf-8")
    assert f"\n{heading}\n" in text, f"{heading!r} is gone"
    body = text.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]
    return _flat_text(body)


def _flat_text(text: str) -> str:
    lines = (ln.lstrip()[1:] if ln.lstrip().startswith(">") else ln for ln in text.splitlines())
    return " ".join(" ".join(lines).split())


# Clauses the two blocks share word for word: every repository-state ban but the edit ban.
_SHARED_BANS = (
    "Do NOT run `git checkout`, `switch`, `stash`, `branch`, or `worktree add`, or anything else that mutates repository state.",
    "the tree may hold uncommitted work",
    "a \"temporary\" revert destroys it while your report still reads as success.",
    "Do NOT run `git commit` or `git push` unless this brief asks you to: the orchestrator may have staged work of its own, and a commit sweeps it in.",
    "Do NOT kill, restart or clean up a process you did not start.",
    "copy the file to the session scratchpad, mutate the copy there, and say in your report that you did NOT verify against the live tree.",
)


# requirement: change-workflow / A helper that only reads changes nothing
def test_the_read_only_block_keeps_every_ban_including_edits() -> None:
    block = _section("subagent-brief-read-only.md", "## The read-only block")
    for clause in _SHARED_BANS + (
            "Do NOT run `git checkout -- <path>`, `git restore`, or `git reset`, or edit or revert a file directly",
            "Do NOT delete or regenerate a build, cache or dependency directory you did not create."):
        assert clause in block, clause
    assert "editing block" not in block.split("pastes this one:", 1)[1]


# requirement: change-workflow / A helper that builds or fixes edits only its own files
def test_the_editing_block_allows_only_its_scope_and_keeps_every_other_ban() -> None:
    block = _section("subagent-brief-read-only.md", "## The editing block")
    quoted = block.split("pastes this one:", 1)[1]
    for clause in _SHARED_BANS + (
            "Change only the files inside the scope this brief names as yours; its do-not-touch list names what you must not touch",
            "Do NOT revert, restore or reset any file, your own included, through git or by overwriting it from another copy: "
            "no `git checkout -- <path>`, no `git restore`, no `git reset`",
            "To undo an edit you made, edit that change back by hand.",
            "Do NOT run `git clean` or delete an untracked file you did not create",
            "Edit an in-scope file in place rather than rewriting it whole from an earlier read",
            "Do NOT delete, wipe or rebuild from scratch a build, cache or dependency directory you did not create, "
            "because another run may rely on it.",
            "The tests and builds your task runs may add to an untracked one.",
            "If a test or build would rewrite a tracked file outside your scope (a committed dist/, generated code), "
            "do not run it; return `blocked`."):
        assert clause in quoted, clause
    assert ("differs from the read-only block in two permissions only: the agent changes the files inside the "
            "scope the brief names as its own") in block
    assert "and the tests and builds its task runs may add to an untracked build or cache directory." in block
    # The editing block is narrower than "anything goes": it never lifts the edit ban beyond its scope,
    # and it names no slot number, since a brief written as a prompt template has none.
    assert "edit or revert a file directly" not in quoted
    assert "slot " not in quoted


# requirement: change-workflow / A helper that only reads changes nothing
def test_the_shared_brief_says_which_dispatch_gets_which_block() -> None:
    text = _flat("subagent-brief-read-only.md")
    table = _before(text, "## The diff-review rule")
    assert "| A diff reviewer: reads a saved diff file | the diff-review rule |" in table
    assert ("| Any other dispatch that only reads: a fact-gatherer, an analysis agent, a review agent that "
            "reads the tree, a verdict seconder | the read-only block |") in table
    assert ("| A dispatch that builds or fixes: an implement delegate, a fix delegate, an agent that authors "
            "a change's artifacts | the editing block |") in table
    assert "**When unsure whether a dispatch edits, send the read-only block**" in table
    # The incident both blocks rest on stays stated once, above them.
    assert "a review agent once ran `git checkout --` over three files carrying ~344 uncommitted insertions" in table
    grants = _section("subagent-brief-read-only.md", "## Grants")
    assert ("a read-only dispatch never receives an edit grant, because a dispatch that must edit is a "
            "builder and gets the editing block instead") in grants


_SKILLS = _REFS.parents[1]
_EDITING = f"the editing block from `{_ROOT}subagent-brief-read-only.md`"
_READ_ONLY_CITE = f"the read-only block from `{_ROOT}subagent-brief-read-only.md`"

# Each brief writer, the passage that briefs the dispatch, and the block it must cite.
_WRITERS = {
    "implement delegate": ("spec-to-pr/references/implement-delegate.md",
                           "## Delegating Implement to one coding agent", "Eight rules make the delegation safe",
                           "editing"),
    "Revise fix delegate": ("spec-to-pr/references/revise.md",
                            "**Brief it in the fix-brief form:**", "**Route each row of that list", "editing"),
    "multi-spec authoring": ("multi-spec/references/authoring-brief.md",
                             "## Prompt template", "## How to write it", "editing"),
    "escalate-up Propose authoring": ("_shared/references/model-routing.md",
                                      "- **Propose authoring**", "- **Review verdict seconding**", "editing"),
    "escalate-up verdict seconding": ("_shared/references/model-routing.md",
                                      "- **Review verdict seconding**", "Revise triage itself", "read-only"),
    "review-change Agent 1": ("review-change/references/dispatch.md",
                              "### Agent 1:", "### Agent 2:", "read-only"),
    "review-change Agent 2": ("review-change/references/dispatch.md",
                              "### Agent 2:", "### Agent 3:", "read-only"),
    "review-change Agent 3": ("review-change/references/dispatch.md",
                              "### Agent 3:", "\x00", "read-only"),
}


def writer_problems(name: str, passage: str, kind: str) -> list[str]:
    """What is wrong with one brief writer's passage; empty when it cites only its own block."""
    want, other = (_EDITING, _READ_ONLY_CITE) if kind == "editing" else (_READ_ONLY_CITE, _EDITING)
    found = []
    if want not in passage:
        found.append(f"{name} does not cite {want}")
    if other in passage:
        found.append(f"{name} also cites {other}")
    return found


def _passage(path: str, start: str, end: str) -> str:
    text = _flat_text((_SKILLS / path).read_text(encoding="utf-8"))
    start, end = " ".join(start.split()), " ".join(end.split())
    assert start in text, f"{path}: {start!r} is gone"
    rest = text.split(start, 1)[1]
    if end == "\x00":
        return rest
    assert end in rest, f"{path}: {end!r} is gone, so the passage would run to the end of the file"
    return rest.split(end, 1)[0]


# requirement: change-workflow / A helper that builds or fixes edits only its own files
# requirement: change-workflow / A helper that only reads changes nothing
@pytest.mark.parametrize("name", sorted(_WRITERS))
def test_each_brief_writer_cites_the_block_its_dispatch_needs(name: str) -> None:
    path, start, end, kind = _WRITERS[name]
    assert writer_problems(name, _passage(path, start, end), kind) == []


# requirement: change-workflow / A helper that builds or fixes edits only its own files
@pytest.mark.parametrize("name, phrase", [
    ("implement delegate", "The scope also always holds the change's `tasks.md`, for ticking its boxes only, "
                           "and the brief says so"),
    ("Revise fix delegate", "as its scope, the files its findings and candidate remedies name, the test files "
                            "their regression tests go in, and the change's `tasks.md` for ticking its boxes only"),
    ("escalate-up Propose authoring", "and `openspec/changes/<name>/` as its scope; settle `<name>` before dispatching"),
    ("multi-spec authoring", "**Your scope:** `openspec/changes/<name>/` only."),
])
def test_each_builder_brief_names_a_scope_that_covers_its_own_evidence(name: str, phrase: str) -> None:
    """The editing block confines a builder to its scope, so a scope that leaves out the file the
    builder must write for its `done` evidence (a ticked box, a regression test) forbids its task."""
    # The whole file: the implement delegate states its scope rule in the rules list below the citation.
    text = _flat_text((_SKILLS / _WRITERS[name][0]).read_text(encoding="utf-8"))
    assert phrase in text, f"{name}: {phrase!r}"


@pytest.mark.parametrize("label, passage, kind", [
    ("builder sent the read-only block", f"paste {_READ_ONLY_CITE}", "editing"),
    ("builder sent both blocks", f"paste {_EDITING} and {_READ_ONLY_CITE}", "editing"),
    ("reader sent the editing block", f"paste {_EDITING}", "read-only"),
    ("no block at all", "paste nothing", "read-only"),
])
def test_a_wrong_block_is_reported(label: str, passage: str, kind: str) -> None:
    assert writer_problems("w", passage, kind), label


def test_the_companion_files_hold_what_their_citers_inject() -> None:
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
                   "trimmed to ≤200 chars", "`not found: <what you searched, where>`")


def test_int_cap_keeps_the_not_found_form_of_evidence() -> None:
    line = next(ln for ln in (_REFS / "review-integrity.md").read_text(encoding="utf-8").splitlines()
                if ln.startswith("- **INT-CAP"))
    for part in _EVIDENCE_PARTS + ("or an explicit `not found: <what you searched, where>`",):
        assert part in line, part


def test_int_cap_and_the_grounding_contract_name_the_same_evidence() -> None:
    """INT-CAP states the evidence form the review-change checklist's Grounding contract defines; the
    two copies must not drift apart."""
    checklist = " ".join((_REFS.parents[1] / "review-change" / "references" / "checklist.md")
                         .read_text(encoding="utf-8").split())
    contract = _between(checklist, "### Grounding contract", "### Context brief")
    for part in _EVIDENCE_PARTS + ("or an explicit **NOT-FOUND** (`not found: <what you searched, where>`)",):
        assert part in contract, part
