"""The output style's closing `[y/n]` line names its item and binds a bare "y" to it.

Issue #449 reports both failures: a question that pointed at "that PR" with several items in
flight, and a bare "y" taken as approval for an older open question. The rule is about how a reply
is written, so it lives in the style. The style is opt-in: it holds only where a user selected it.
"""

from __future__ import annotations

from pathlib import Path

_STYLE = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "output-styles" / "CLA.md"
_COPILOT = _STYLE.parents[1] / "com.github.copilot" / "COPILOT.md"


def _section() -> str:
    text = _STYLE.read_text(encoding="utf-8")
    start = text.index("## Closing recap")
    end = text.index("## Length and structure", start)
    return " ".join(text[start:end].split())


def test_the_next_step_line_names_its_item_and_what_yes_does() -> None:
    section = _section()
    assert 'names the item by its full title and says what "yes" does' in section
    assert "An item with no title is named by its number or path." in section
    assert '"it", "that PR" or "the statement"' in section


def test_a_bare_y_answers_only_the_last_question() -> None:
    section = _section()
    assert 'A bare "y" answers only a question asked in the last message.' in section
    assert "If that message asked no question or a different one, confirm which item the reply means." in section
    assert "That confirmation is the turn's `[y/n]` line." in section
    assert "Never pick an older open question the reply might mean, because the bare \"y\" could then approve the wrong item." in section
    assert 'The bare-"y" reply rule holds in a `/cla:*` skill run too.' in section
    assert "the one-line confirmation replaces the skill's report for that turn" in section


def test_a_y_n_appears_only_for_a_pending_decision() -> None:
    """The recap is a default. An autonomous run drops only the reflexive next-step question; a
    pending decision or an irreversible action awaiting the owner is still asked."""
    section = _section()
    assert "By default, finishing a piece of work" in section
    assert "A `[y/n]` appears only when a decision is actually pending." in section
    assert "(one the user started with no stops planned, such as a skill that runs others in sequence, or after \"don't ask\")" in section
    assert "drop the reflexive next-step question" in section
    assert ("A decision actually pending, or an irreversible action awaiting the owner, is still asked "
            "as a `[y/n]` even then.") in section
    assert "offered as a `[y/n]`" not in section
    assert "never at the end of an autonomous run" not in section
    copilot = " ".join(_COPILOT.read_text(encoding="utf-8").split())
    assert "a pending decision or an irreversible action awaiting the owner is still asked" in copilot


def test_the_styles_name_a_required_check_that_was_not_run() -> None:
    """Reporting only the checks that ran would let a skipped required check pass unmentioned."""
    style = " ".join(_STYLE.read_text(encoding="utf-8").split())
    assert "each verification step you ran and its result, and any required check you did not run, with why" in style
    assert "When cutting and keeping pull apart, keep wins" in style
    assert "Do not shorten a code comment you write to save words" in style
    copilot = " ".join(_COPILOT.read_text(encoding="utf-8").split())
    assert "Report each verification step you ran and its result, and name any required check you did not run, with why." in copilot
    # A skill's own report shape overrides the style, but not this.
    assert "ends with the report that skill specifies, and that report still names any required check not run." in style
    assert "that report still names any required check not run." in copilot
    assert "omits a required check that was not run" in style
