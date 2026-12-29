"""The one definition of a source-affecting path, and the two Test phases that read it.

`spec-to-pr` used to decide by a `src` folder or a suffix list while `lite-pr` also sent a docs
file the gate reads to the gate, so on the full path a Markdown-only change could skip a gate
that reads Markdown.
"""

from __future__ import annotations

from pathlib import Path

_SKILLS = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills"
_DEFINITION = _SKILLS / "_shared" / "references" / "source-affecting.md"
_POINTER = "${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/source-affecting.md"


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _test_phase(skill: str) -> str:
    text = (_SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    start = text.index("\n### Test\n")
    end = text.index("\n### ", start + 1)
    return " ".join(text[start:end].split())


# requirement: change-workflow / The test gate is skipped only for a change that is clearly docs
def test_both_test_phases_read_the_one_definition_and_keep_no_rule_of_their_own():
    for skill in ("lite-pr", "spec-to-pr"):
        phase = _test_phase(skill)
        assert _POINTER in phase, skill
        # No second rule to drift: no suffix list, no `src` test, no copy of the docs rule.
        for own_rule in ("`src` component", ".ts .tsx", "suffix the repo builds from", "clearly docs when the gate checks it"):
            assert own_rule not in phase, (skill, own_rule)


# requirement: change-workflow / The test gate is skipped only for a change that is clearly docs
def test_the_definition_sends_everything_but_unchecked_docs_to_the_gate():
    text = _flat(_DEFINITION)
    assert "A changed path is source-affecting unless it is clearly docs." in text
    assert "whatever its suffix" in text
    assert "A docs file, Markdown included, is not clearly docs when the gate checks it" in text
    assert "When no changed path is source-affecting, there is nothing to gate." in text


# requirement: change-workflow / The test gate is skipped only for a change that is clearly docs
def test_a_docs_file_the_build_or_product_loads_is_not_clearly_docs():
    """The full path's old rule tested any path with a `src` component; the shared rule keeps that."""
    text = _flat(_DEFINITION)
    assert "A docs file is also not clearly docs when the product itself loads it" in text
    assert "any path with a `src` component" in text
    assert "a file elsewhere that product code reads or a build step compiles into the product" in text
    # A README a package manifest names is still docs: the rule must not send every docs fix to the gate.
    assert "only packaged or published as documentation" in text and "is not loaded by the product" in text
    assert text.index("is not loaded by the product") < text.index("Otherwise that file is clearly docs.")
