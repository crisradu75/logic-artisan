"""A chain skill must say how a turn ENDS, not just that it must not pause.

The two rules look like one rule and are not. "Run start-to-finish with no
'ready to continue?' pauses" forbids *asking permission*. The failure that
actually stops a chain asks nothing: the orchestrator announces the next unit,
ends the turn believing it is continuing, and nothing ever re-invokes the
session. Source: GitHub issue #130 — a chain lost ~4.5 hours with 4 of 6 changes
unstarted. Neither skill's no-pause rule covered it, because nothing was asked.

The full rule is written once, in `_shared/references/turn-liveness.md`
(prompt diet 2026-12-16: it had been restated in every chain skill and seam).
This scope pins that the shared file keeps the three properties that make the
rule more than a restatement of the prohibition beside it, stated together:

- `_MECHANICAL` — a check needing no judgement (is there a tool call in this
  message?) rather than a judgement about whether prose reads as an ending. The
  judgement form is the one that lost in practice.
- `_DISCRIMINATOR` — whether a *pending event* will re-invoke the session, not
  whether a question was asked.
- `_NOT_A_MECHANISM` — that announcing the next step does not wake anything.

And that every chain orchestrator, and every seam between two units, keeps the
mechanical line and a pointer to the shared file in ONE block: the seam is where
the reference holding the loop has been closed, so the line has to be there.

Design decisions, each forced by a defect this guard shipped with:

**The family is a declared literal, not a derived match.** An earlier revision
keyed it on the phrase "ready to continue". That is derivable but wrong in the
direction that bites: it EXCLUDED `spec-to-pr`, where the rule originated, and
`multi-spec`, which loops over N changes with the same between-unit seam.

**Markers must be ADJACENT, not merely co-present.** `in the same message` is
ordinary procedural English and appears in step prose unrelated to this rule, so
a file-wide `in` test stayed green with the rule deleted. They must land in ONE
block — a single line (the `SKILL.md` bullets are single long lines) or one
blank-line paragraph (the seam lines and the shared file are hard-wrapped).

**Adjacency is bounded by `_MAX_SPAN`.** A reviewer once defeated the block test
by planting the markers into an unrelated 2326-character numbered step, which is
one paragraph. 1200 rejects markers scattered across a block twice that size.

Every looping test carries its own floor: a floor in a SEPARATE test function was
proven to leave the real test green while checking zero things.

Spec: `openspec/specs/change-chains/spec.md`, "An unattended chain keeps running".
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_PLUGIN_ROOT = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
_SKILLS = _PLUGIN_ROOT / "skills"
_SHARED = _SKILLS / "_shared" / "references" / "turn-liveness.md"

_MECHANICAL = "in the same message"
_DISCRIMINATOR = "pending event"
_NOT_A_MECHANISM = "is not a mechanism"
_MARKERS = (_MECHANICAL, _DISCRIMINATOR, _NOT_A_MECHANISM)

# What a skill or seam must keep in one block: the mechanical line and the pointer.
_POINTER = "_shared/references/turn-liveness.md"
_LOCAL = (_MECHANICAL, _POINTER)

# The exhaustive-set clause the shared file pins.
_EXHAUSTIVE = "exactly two cases"

# A question to the user is a legitimate turn end, so it must stay scarce: in an
# unattended run it stops the run until the user returns.
_QUESTION_GATE = "a question goes out only for a blocker the skill names as the user's"

# A message that asks ends there: a tool call after the question acts before the answer.
_ENDS_AT_QUESTION = "ends at that question"

_MAX_SPAN = 1200

# skill -> (seam reference file, the anchor naming that seam), or None when the
# skill has no per-unit loop in a reference file. Only `spec-to-pr` may be None:
# its phase boundaries are stated inline. That exemption is asserted, not assumed
# — an unconstrained None silently removed two of three seams from the check.
_FAMILY: dict[str, tuple[str, str] | None] = {
    "multi-pr": ("references/change-loop.md", "move to the next change"),
    "multi-lite": ("references/candidate-loop.md", "move to the next candidate"),
    "multi-spec": ("references/authoring-brief.md", "before starting the next change"),
    "spec-to-pr": None,
}
_SEAMLESS = {"spec-to-pr"}


def _lines(text: str) -> list[str]:
    """Every non-blank line, lowercased, whitespace collapsed."""
    return [" ".join(l.split()) for l in text.lower().splitlines() if l.strip()]


def _blocks(text: str) -> list[str]:
    """Lines plus blank-line paragraphs, lowercased, whitespace collapsed.

    Collapsing whitespace stops a marker straddling a hard wrap
    (`in the same\\nmessage`) reading as absent.
    """
    low = text.lower()
    return _lines(text) + [
        " ".join(p.split()) for p in low.split("\n\n") if p.strip()
    ]


def _span_of_best_block(text: str, markers: tuple[str, ...], *, paragraphs: bool) -> int | None:
    """Tightest span (first marker start to last marker end) over any one block
    carrying every marker, or None when no block does."""
    candidates = _blocks(text) if paragraphs else _lines(text)
    best = None
    for block in candidates:
        pos = [block.find(m) for m in markers]
        if any(p < 0 for p in pos):
            continue
        span = max(p + len(m) for p, m in zip(pos, markers)) - min(pos)
        if best is None or span < best:
            best = span
    return best


def _why_not(text: str, markers: tuple[str, ...] = _MARKERS, *, paragraphs: bool) -> str | None:
    """None when the markers are present and tight. Otherwise why not."""
    span = _span_of_best_block(text, markers, paragraphs=paragraphs)
    if span is None:
        low = text.lower()
        absent = [m for m in markers if m not in low]
        if absent:
            return f"markers absent from the file entirely: {absent}"
        return "all the markers appear, but never together in one block"
    if span > _MAX_SPAN:
        return (
            f"markers share a block but span {span} chars (> {_MAX_SPAN}) — they "
            "are scattered through a large block rather than stated together"
        )
    return None


def _skill_md(name: str) -> Path:
    return _SKILLS / name / "SKILL.md"


def test_the_declared_family_matches_the_tree():
    """Non-vacuity for the constants themselves, plus a drift tripwire."""
    assert len(_MARKERS) == 3 and all(_MARKERS), (
        f"_MARKERS must hold three non-empty phrases, got {_MARKERS!r} — an "
        "empty tuple makes every check in this file vacuously pass"
    )
    assert len(_LOCAL) == 2 and all(_LOCAL), f"_LOCAL must hold two phrases, got {_LOCAL!r}"
    assert _MAX_SPAN > 0 and _EXHAUSTIVE and _QUESTION_GATE and _ENDS_AT_QUESTION, (
        "the span cap and the three clauses must be set"
    )
    assert _SKILLS.is_dir(), f"{_SKILLS} is not a directory — the guard scans nothing"
    assert len(_FAMILY) >= 4, (
        f"_FAMILY declares {len(_FAMILY)} skills; the four chain orchestrators "
        "are the floor. Removing one silently shrinks every check below."
    )
    for name in _FAMILY:
        assert _skill_md(name).is_file(), (
            f"{name} is declared in _FAMILY but {_skill_md(name)} does not exist"
        )
    seamless = {n for n, v in _FAMILY.items() if v is None}
    assert seamless == _SEAMLESS, (
        f"only {sorted(_SEAMLESS)} may declare no seam; got {sorted(seamless)}. "
        "An unconstrained None is a silent opt-out."
    )
    # Any skill promising no inter-unit pauses is a chain orchestrator and belongs
    # in _FAMILY. This is the direction a derived key could never check.
    promising = {
        p.parent.name
        for p in _SKILLS.glob("*/SKILL.md")
        if "ready to continue" in p.read_text(encoding="utf-8").lower()
    }
    assert promising, "no SKILL.md mentions 'ready to continue' any more"
    assert promising <= set(_FAMILY), (
        f"{sorted(promising - set(_FAMILY))} mention no-pause behaviour but are "
        "not in _FAMILY, so nothing checks their turn-liveness rule"
    )


# requirement: change-chains / An unattended chain keeps running
def test_the_shared_file_states_the_whole_rule_once():
    text = _SHARED.read_text(encoding="utf-8")
    why = _why_not(text, paragraphs=True)
    assert why is None, (
        f"turn-liveness.md does not carry the whole rule in one paragraph — {why}. "
        "The rule is only load-bearing when the mechanical check, the pending-event "
        "discriminator, and 'announcing is not a mechanism' arrive together."
    )
    flat = " ".join(text.lower().split())
    assert _EXHAUSTIVE in flat, (
        f"turn-liveness.md does not say {_EXHAUSTIVE!r}; the legitimate turn ends "
        "must be a closed set, or a paragraph of prose becomes a third one"
    )
    assert _QUESTION_GATE in flat, (
        f"turn-liveness.md does not say {_QUESTION_GATE!r}. A question is a legitimate "
        "turn end, so without the limit any unit can end the turn on a question and "
        "an unattended run stops until the user returns."
    )
    assert _ENDS_AT_QUESTION in flat, (
        f"turn-liveness.md does not say a message that asks {_ENDS_AT_QUESTION!r}. "
        "Without it a message can ask and then run the tool call the question was "
        "about, acting before the user has answered."
    )


# requirement: change-chains / An unattended chain keeps running
def test_every_family_skill_keeps_the_line_and_the_pointer():
    seen = set()
    for name in _FAMILY:
        why = _why_not(_skill_md(name).read_text(encoding="utf-8"), _LOCAL, paragraphs=False)
        assert why is None, (
            f"{name}/SKILL.md does not keep the same-message line and the pointer to "
            f"turn-liveness.md in one bullet — {why}."
        )
        seen.add(name)
    # Floor INSIDE this test: emptying _FAMILY must not pass having read no file.
    assert seen == set(_FAMILY) and len(seen) >= 4, (
        f"checked {sorted(seen)}; expected all {len(_FAMILY)} declared skills"
    )


def test_every_family_seam_keeps_the_line_and_the_pointer():
    """The gap opens BETWEEN units, where the reference file carrying the loop
    has been read and closed. The hoisted line is not enough on its own."""
    seen = set()
    for name, seam in _FAMILY.items():
        if seam is None:
            continue
        rel, anchor = seam
        path = _SKILLS / name / Path(rel)
        assert path.is_file(), f"{path} is missing — re-point _FAMILY"
        text = path.read_text(encoding="utf-8")
        assert anchor in text.lower(), (
            f"{rel} no longer contains {anchor!r}, the seam this check anchors to"
        )
        why = _why_not(text, _LOCAL, paragraphs=True)
        assert why is None, (
            f"{name}'s seam ({rel}) does not keep the same-message line and the "
            f"pointer to turn-liveness.md together — {why}."
        )
        seen.add(name)
    assert seen == set(_FAMILY) - _SEAMLESS and len(seen) >= 3, (
        f"checked seams for {sorted(seen)}; expected "
        f"{sorted(set(_FAMILY) - _SEAMLESS)}"
    )


# --------------------------------------------------------------------------- #
# The guard's own non-vacuity, checked structurally rather than by mutation:
# its floors defend against a state the tree is not in, so a mutation over the
# real files cannot reach them (`_shared/references/test-quality-gates.md`).
# --------------------------------------------------------------------------- #

_CONTENT_CHECKS = (
    test_the_declared_family_matches_the_tree,
    test_the_shared_file_states_the_whole_rule_once,
    test_every_family_skill_keeps_the_line_and_the_pointer,
    test_every_family_seam_keeps_the_line_and_the_pointer,
)


def _surviving(checks) -> int:
    """How many checks still pass. An exception counts as a failure."""
    alive = 0
    for check in checks:
        try:
            check()
        except Exception:
            continue
        alive += 1
    return alive


def test_the_checks_all_pass_on_the_real_tree():
    """Baseline. Without this the tamper cases below are satisfiable by a guard
    that fails on everything, including the truth."""
    assert _surviving(_CONTENT_CHECKS) == len(_CONTENT_CHECKS)


@pytest.mark.parametrize(
    "name,attribute,value",
    [
        ("the declared family is emptied", "_FAMILY", {}),
        ("the marker set is emptied", "_MARKERS", ()),
        ("the local pair is emptied", "_LOCAL", ()),
        (
            "seams are silenced with None",
            "_FAMILY",
            {
                "multi-pr": None,
                "multi-lite": None,
                "multi-spec": (
                    "references/authoring-brief.md",
                    "before starting the next change",
                ),
                "spec-to-pr": None,
            },
        ),
    ],
)
def test_the_guard_notices_when_its_own_state_is_gutted(
    name, attribute, value, monkeypatch
):
    module = sys.modules[__name__]
    monkeypatch.setattr(module, attribute, value)
    assert _surviving(_CONTENT_CHECKS) < len(_CONTENT_CHECKS), (
        f"every check still passed with {name} — the guard is vacuous under "
        "this tampering"
    )


def test_the_adjacency_cap_is_load_bearing(monkeypatch):
    """The cap, exercised the only way it can be: keep the real cap and feed it
    three markers spread across one large block."""
    module = sys.modules[__name__]
    scattered = (
        "in the same message "
        + ("filler " * 260)
        + "pending event "
        + ("filler " * 60)
        + "is not a mechanism"
    )
    assert len(scattered) > _MAX_SPAN, "the fixture must exceed the cap to test it"
    monkeypatch.setattr(module, "_blocks", lambda text: [scattered])

    why = _why_not("irrelevant, _blocks is stubbed", paragraphs=True)
    assert why is not None and "span" in why, (
        "three markers scattered across a block wider than the cap were accepted "
        f"as adjacent; _why_not returned {why!r}"
    )


def test_line_granularity_rejects_markers_split_across_bullets():
    """Why SKILL.md is checked at LINE level and the seams at paragraph level:
    a bullet list is one paragraph, so paragraph granularity would accept a
    pointer that has drifted into a neighbouring bullet."""
    split = (
        "- **Never end a turn with nothing in flight.** status text and the "
        "next tool call go in the same message.\n"
        "- **An unrelated rule.** see `_shared/references/turn-liveness.md` for "
        "something else.\n"
    )
    assert _why_not(split, _LOCAL, paragraphs=False) is not None, (
        "the line and the pointer split across two adjacent bullets were accepted "
        "at line granularity"
    )
    assert _why_not(split, _LOCAL, paragraphs=True) is None, (
        "the fixture no longer demonstrates the difference between the two "
        "granularities; rewrite it so the contrast still holds"
    )
