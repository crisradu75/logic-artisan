"""The docs task and the doc list are stated at every site that reads them.

A change's tasks end with `docs and spec map: <files updated>, or none affected: <reason>`. The rule
lives in `openspec/config.yaml` and, in step with it, in the `cla-setup` seed script
(`test_cla_setup_rules_match_config.py` pins those two as identical). The doc list is the "Doc-sweep
paths" section of `cla.io/project-facts.md`. The review checklist, the Implement post-check, Revise's
docs-currency step, lite-pr's Plan and Review and the cla-setup description all point at that
heading and token. They are prose a model reads, so this pins what text can show: each site still
names the token or the heading, and this repo's own list is there and names real files. It does not
show that a review reports a stale doc; the requirement's prompt half is a `manual:` line.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
_SKILLS = _REPO / ".claude" / "plugins" / "cla" / "skills"
_SEED = _SKILLS / "cla-setup" / "scripts" / "seed_openspec_rules.py"
_CONFIG = _REPO / "openspec" / "config.yaml"
_FACTS = _REPO / "cla.io" / "project-facts.md"

TOKEN = "docs and spec map:"
# What the checking sites say about the line itself, so a site that only mentions the rule in passing fails.
LINE = f"task whose text starts with `{TOKEN}`"
EXCUSE = "none affected:"
HEADING = "Doc-sweep paths"

# (file, what it must still say). The Revise and lite-pr sites also name their own step.
_SITES = {
    "review-change checklist": (_SKILLS / "review-change" / "references" / "checklist.md", (LINE, EXCUSE, HEADING)),
    "review-change dispatch": (_SKILLS / "review-change" / "references" / "dispatch.md", (LINE, EXCUSE)),
    "spec-to-pr Implement post-check": (_SKILLS / "spec-to-pr" / "SKILL.md", (LINE, EXCUSE)),
    "spec-to-pr Revise": (_SKILLS / "spec-to-pr" / "references" / "revise.md", (TOKEN, EXCUSE, HEADING, "Docs currency")),
    "spec-to-pr sweeps": (_SKILLS / "_shared" / "references" / "review-sweeps.md", (HEADING,)),
    "lite-pr": (_SKILLS / "lite-pr" / "SKILL.md", (HEADING, EXCUSE, "Docs check")),
    "cla-setup": (_SKILLS / "cla-setup" / "references" / "facts-file.md", (f"**{HEADING}**",)),
}


def _missing(text: str, wanted: tuple[str, ...]) -> list[str]:
    """The strings of `wanted` that `text` lacks."""
    return [w for w in wanted if w not in text]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _tasks_rules(text: str) -> str:
    match = re.search(r"^  tasks:\n((?:    .*\n)+)", text, re.M)
    assert match, "no tasks: rules block found"
    return match.group(1)


# requirement: docs-currency / A change keeps the repo's docs current
def test_the_config_and_the_seed_script_both_carry_the_docs_task_rule():
    seed = _read(_SEED)
    start = seed.index('RULES = r"""')
    block = seed[start : seed.index('""".rstrip', start)]
    for name, rules in (("openspec/config.yaml", _tasks_rules(_read(_CONFIG))), ("seed script RULES", _tasks_rules(block))):
        assert TOKEN in rules, f"{name}: rules.tasks lost the docs task token {TOKEN!r}"
        assert EXCUSE in rules, f"{name}: rules.tasks lost {EXCUSE!r}"
        assert HEADING in rules, f"{name}: rules.tasks no longer points at {HEADING!r}"


# requirement: docs-currency / A change keeps the repo's docs current
@pytest.mark.parametrize("site", sorted(_SITES))
def test_each_site_still_names_what_it_reads(site: str):
    path, wanted = _SITES[site]
    missing = _missing(_read(path), wanted)
    assert missing == [], f"{site} ({path.relative_to(_REPO)}) no longer says {missing}"


# requirement: docs-currency / A change keeps the repo's docs current
def test_this_repos_doc_list_is_present_and_names_real_files():
    facts = _read(_FACTS)
    match = re.search(rf"^## {HEADING}\n(.*?)(?=^## |\Z)", facts, re.M | re.S)
    assert match, f"cla.io/project-facts.md has no '## {HEADING}' section"
    section = match.group(1)
    names = re.findall(r"`([^`]+)`", section)
    assert len(names) >= 3, f"the doc list names {names}"
    for name in names:
        assert (_REPO / name).is_file(), f"the doc list names {name}, which is not a file"


def _line(text: str, marker: str) -> str:
    """The one line of `text` that holds `marker`, or an empty string when none does."""
    return next((line for line in text.splitlines() if marker in line), "")


def _round_2_sites() -> dict[str, str]:
    """The text of each place that decides whether Revise or lite-pr runs a second review pass."""
    revise = _read(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    skill = _read(_SKILLS / "spec-to-pr" / "SKILL.md")
    stub = skill.split("### Revise", 1)[-1].split("### Archive", 1)[0]
    routing = _read(_SKILLS / "_shared" / "references" / "model-routing.md")
    sizing = routing.split("A second review pass", 1)[-1].split("economy-rules-file:review-sizing:end", 1)[0]
    return {
        "revise.md cap": _line(revise, "Cap: `--pr-rounds N`"),
        "revise.md resume rule": _line(revise, "On a resume, if you cannot tell whether the previous round"),
        "spec-to-pr SKILL.md flags row": _line(skill, "| `--pr-rounds N` |"),
        "revise.md docs currency": revise.split("## Docs currency", 1)[-1].split("## Round N", 1)[0],
        "revise.md trigger record": _line(revise, "**Record the round now:**"),
        "revise.md exit gate": _line(revise, "**Both 0**"),
        "spec-to-pr SKILL.md Revise": stub,
        "model-routing.md second pass": sizing,
        "lite-pr step 4": _line(_read(_SKILLS / "lite-pr" / "SKILL.md"), "**A second pass only for a protected-area fix.**"),
    }


# requirement: docs-currency / A change keeps the repo's docs current
@pytest.mark.parametrize("site", sorted(_round_2_sites()))
def test_every_second_pass_rule_keys_on_a_protected_area_fix(site: str):
    # A second pass follows a fix that touches a protected area, never a severity label.
    # A site that goes back to naming severity would send a low-stakes round to a second review.
    text = _round_2_sites()[site]
    assert "protected" in text, f"{site} no longer keys the second pass on a protected-area fix"
    assert "high-risk" not in text and "Critical, or an Important" not in text, f"{site} states the retired severity trigger"


# Where a site says what a doc edit does to the second pass, it names this condition.
_DOC_EDIT_SITES = {
    "revise.md docs currency": "only when the doc is itself a protected area",
}


# requirement: docs-currency / A change keeps the repo's docs current
@pytest.mark.parametrize("site", sorted(_DOC_EDIT_SITES))
def test_a_doc_edit_triggers_a_second_pass_only_when_the_doc_is_protected(site: str):
    text = " ".join(_round_2_sites()[site].split())
    assert _DOC_EDIT_SITES[site] in text, f"{site} no longer says when a doc edit triggers a second pass"


# requirement: docs-currency / A change keeps the repo's docs current
def test_lite_prs_docs_check_names_the_doc_list_heading():
    # The Plan line names the list too, so the whole-file site check would pass if this paragraph stopped naming it.
    check = _line(_read(_SKILLS / "lite-pr" / "SKILL.md"), "**Docs check, made by you")
    assert HEADING in check, f"lite-pr's Docs check paragraph no longer names {HEADING!r}"


# requirement: docs-currency / A change keeps the repo's docs current
def test_the_implement_docs_check_diffs_against_pr_base():
    # `<pr-base>` is the diff anchor for a stacked child; `<base-branch>` would count the parent's doc edits.
    # The recipe is stated once, in the "changed paths" bullet; the docs task and Test point to it.
    skill = _read(_SKILLS / "spec-to-pr" / "SKILL.md")
    line = _line(skill, "**The docs task, where the repo's")
    assert "**changed paths**" in line and "git diff --name-only <base-branch>" not in line
    recipe = _line(skill, "**The changed paths**")
    assert "git diff --name-only $(git merge-base origin/<pr-base> HEAD)" in recipe and "git status --porcelain" in recipe
    assert "never an empty list" in recipe


# requirement: docs-currency / A change keeps the repo's docs current
def test_no_spec_to_pr_diff_anchor_is_the_bare_base_branch():
    # Test runs before Ship commits, and Revise diffs a branch that may be stacked on a parent. Both read `<pr-base>`.
    skill = _read(_SKILLS / "spec-to-pr" / "SKILL.md")
    gates = _line(skill, "**Which gates to run.**")
    assert "Take the changed paths (Implement's post-check recipe)" in gates
    recipe = _line(skill, "**The changed paths**")
    assert "git diff --name-only $(git merge-base origin/<pr-base> HEAD)" in recipe and "git status --porcelain -uall" in recipe
    revise = _read(_SKILLS / "spec-to-pr" / "references" / "revise.md")
    assert "git diff --numstat origin/<pr-base>...HEAD" in revise
    # Every review-diff command in revise.md reads the remote base with a merge-base range; a local ref goes stale.
    review_diffs = re.findall(r"git diff[^`\n]*?<branch>", revise)
    assert review_diffs, "revise.md no longer shows the review diff command"
    assert all(d.startswith("git diff origin/<pr-base>...<branch>") for d in review_diffs), review_diffs
    assert "git diff origin/<pr-base>...HEAD" in _read(_SKILLS / "lite-pr" / "SKILL.md")
    for name, text in (("SKILL.md", skill), ("revise.md", revise)):
        found = re.findall(r"git diff[^`\n]*<base-branch>", text)
        assert found == [], f"{name} still anchors a diff on <base-branch>: {found}"


# requirement: docs-currency / A change keeps the repo's docs current
def test_no_shipped_diff_command_uses_the_undefined_base_placeholder():
    # `<base>` is defined nowhere, so an agent handed `git diff <base>...<branch>` has no branch to fill in.
    found = [
        f"{path.relative_to(_SKILLS)}: {m}"
        for path in sorted(_SKILLS.rglob("*.md"))
        for m in re.findall(r"git diff[^`\n]*<base>", _read(path))
    ]
    assert found == [], f"a diff command anchors on the undefined <base>: {found}"
    # The check can fire: a line with the placeholder is found.
    assert re.findall(r"git diff[^`\n]*<base>", "git diff <base>...<branch>")


# requirement: docs-currency / A change keeps the repo's docs current
def test_the_second_pass_site_check_is_not_vacuous():
    sites = _round_2_sites()
    assert all(sites.values()), f"a second-pass site was not found: {[k for k, v in sites.items() if not v]}"
    assert _line("one\ntwo marker here\nthree", "marker") == "two marker here"
    assert _line("nothing", "marker") == ""


# requirement: docs-currency / A change keeps the repo's docs current
def test_the_site_check_is_not_vacuous():
    # A site that dropped the token must be reported, and a site that keeps it must not be.
    assert _missing("no mention here", (TOKEN, HEADING)) == [TOKEN, HEADING]
    assert _missing(f"{TOKEN} and {HEADING}", (TOKEN, HEADING)) == []


# The docs-check steps the sites above name, and the file each names a step in. Each must be
# that step's own heading there: a `##` heading in revise.md, the bold lead of a paragraph in lite-pr's SKILL.md.
# Issue #434: the site test above checks only that the words appear somewhere, so a renamed heading left
# the docs sites pointing at nothing while the suite stayed green.
_NAMED_STEPS = {
    "Docs currency": (_SKILLS / "spec-to-pr" / "references" / "revise.md", "heading"),
    "Docs check": (_SKILLS / "lite-pr" / "SKILL.md", "bold lead"),
}


def _is_step_heading(text: str, name: str, form: str) -> bool:
    """Whether `text` has a line that opens with `name` as a `##` heading or as a paragraph's bold lead."""
    # The name ends at a space, `(`, `,`, `:` or the closing `**`, so `Docs currencies` or `Docs currency-x` is
    # another name, not this one.
    end = r"(?=[ \t(,:*]|$)"
    pattern = rf"^## {re.escape(name)}{end}" if form == "heading" else rf"^\*\*{re.escape(name)}{end}"
    return re.search(pattern, text, re.MULTILINE) is not None


# requirement: docs-currency / A change keeps the repo's docs current
def test_the_docs_check_steps_are_headings_in_their_files():
    for name, (path, form) in _NAMED_STEPS.items():
        assert _is_step_heading(_read(path), name, form), f"{path.name} has no {form} {name!r}"


# requirement: docs-currency / A change keeps the repo's docs current
def test_the_step_heading_check_is_not_vacuous():
    # A mention in running prose, or a heading at another level, is not the step's own heading.
    assert not _is_step_heading("Run the Docs currency step first.", "Docs currency", "heading")
    assert not _is_step_heading("### Docs currency", "Docs currency", "heading")
    assert not _is_step_heading("See the **Docs check** below.", "Docs check", "bold lead")
    # A longer or suffixed name is another step, and each form rejects the other.
    assert not _is_step_heading("## Docs currencies", "Docs currency", "heading")
    assert not _is_step_heading("## Docs currency-x", "Docs currency", "heading")
    assert not _is_step_heading("**Docs checks** here", "Docs check", "bold lead")
    assert not _is_step_heading("**Docs currency** here", "Docs currency", "heading")
    assert not _is_step_heading("## Docs check", "Docs check", "bold lead")
    assert _is_step_heading("x\n## Docs currency (round 1)\ny", "Docs currency", "heading")
    assert _is_step_heading("x\n**Docs check, made by you** y", "Docs check", "bold lead")
