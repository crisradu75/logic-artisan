"""autopilot never releases or deploys, and never hides one the scope named."""

from __future__ import annotations

from pathlib import Path

_SKILL = (Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills" / "autopilot"
          / "SKILL.md")


def _flat() -> str:
    return " ".join(_SKILL.read_text(encoding="utf-8").split())


# requirement: autopilot / The run never releases or deploys
def test_a_release_or_deploy_is_never_run_and_never_silent():
    text = _flat()
    assert ("This run never releases or deploys, even with an opening-gate approval, because nobody is "
            "watching when it would happen;") in text
    assert "A release or a deploy is never such an action." in text
    assert "is excluded from this run and will be listed at the end" in text
    assert "a run whose scope named one never reports plain \"done\" without naming it" in text
