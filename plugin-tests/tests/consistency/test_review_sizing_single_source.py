"""The review-sizing table lives once, and the skills cite it.

`skills/_shared/references/model-routing.md` holds the one table that says which reviewers
a pull request gets, by risk. Every skill that reviews cites that section by name and carries
no row of its own, so the rows cannot drift. Round 2 runs only after a protected-area fix, and the PR body carries one `Risk:` line. The orchestration cost rules live once in
`orchestration-economy.md`, and all three chain skills cite it.
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_SKILLS = _ROOT / ".claude" / "plugins" / "cla" / "skills"
_ROUTING = _SKILLS / "_shared" / "references" / "model-routing.md"
_ECONOMY = _SKILLS / "_shared" / "references" / "orchestration-economy.md"
_ECONOMY_RULES_FILE = _SKILLS / "_shared" / "references" / "economy-rules-file.md"
_ORCHESTRATION_RULES_FILE = _SKILLS / "_shared" / "references" / "orchestration-rules-file.md"
_REVISE = _SKILLS / "spec-to-pr" / "references" / "revise.md"
_SHIP = _SKILLS / "_shared" / "references" / "ship.md"
_BLOCKING = _SKILLS / "_shared" / "references" / "blocking-findings.md"
_S2P = _SKILLS / "spec-to-pr" / "SKILL.md"
_LITE_PR = _SKILLS / "lite-pr" / "SKILL.md"
_HANDOFF = _SKILLS / "spec-to-pr" / "references" / "handoff.md"
_WORKFLOW_DIAGRAM = _SKILLS / "spec-to-pr" / "references" / "workflow-diagram.md"
_RUN_LOG_SCHEMA = _SKILLS / "_shared" / "references" / "run-log-schema.md"
_RETRO = _SKILLS / "spec-to-pr-retro" / "SKILL.md"
_DISCOVER_AND_GATE = _SKILLS / "multi-pr" / "references" / "discover-and-gate.md"
_REVIEW_GATE = _SKILLS / "multi-spec" / "references" / "review-gate.md"
_CHAINS = {
    "multi-lite": _SKILLS / "multi-lite" / "SKILL.md",
    "multi-pr": _SKILLS / "multi-pr" / "SKILL.md",
    "multi-spec": _SKILLS / "multi-spec" / "SKILL.md",
}
_SECTION = "Review sizing by risk"
_ECONOMY_POINTER = "skills/_shared/references/orchestration-economy.md"
_RISK_LINE = "Risk: <level> — <reason>; reviewers: <list>."
_MISSING_LINE_RULE = "A missing line means high"
_MISSING_LINE_SENTENCE = "If the line is missing, unreadable or names an unknown level, treat the diff as high risk."
# A sizing-table row: any table row that names a reviewer agent and a model.
_TABLE_ROW = re.compile(r"^\|[^\n]*(?:code-reviewer|comment-analyzer|silent-failure-hunter)[^\n]*\b(?:sonnet|opus)\b", re.I | re.M)
_OLD_ROUND_2 = re.compile(r"whenever round 1 committed fixes|runs after every fix commit|round 2 is routine", re.I)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _between(text: str, start: str, end: str) -> str:
    """The text from `start` to `end`; each must occur exactly once."""
    for marker in (start, end):
        assert text.count(marker) == 1, f"{marker!r} occurs {text.count(marker)} times"
    return text.split(start, 1)[1].split(end, 1)[0]


def _revise_stub() -> str:
    return _read(_S2P).split("### Revise — PR-review loop", 1)[1].split("\n### ", 1)[0]


def _flags_row() -> str:
    return next(line for line in _read(_S2P).splitlines() if line.startswith("| `--pr-rounds N`"))


def test_a_later_round_never_lowers_the_risk_level() -> None:
    """Round 2 reviews only the small fix diff. Re-judged from that diff, a high-risk PR would
    drop to one Sonnet reviewer, so every round-2 site pins round 1's final level instead."""
    round_n = _between(_read(_REVISE), "## Round N (N ≥ 2)", "**Ask this round its own question")
    assert "round 1's final level (never lower)" in round_n
    assert "Do not re-judge risk from the smaller fix diff." in round_n
    assert "never uses a lower level than round 1" in _read(_REVISE)
    section = _read(_ROUTING).split(f"## {_SECTION}", 1)[1].split("\n## ", 1)[0]
    assert "at round 1's final level, never lower" in " ".join(section.split())
    selection = _between(_read(_REVISE), "## Round 1 — agent selection + routing", "## Round 1 — parallel fan-out")
    assert "rewrite the PR body's `Risk:` clause to the raised level" in selection


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_round_2_runs_only_after_a_protected_area_fix() -> None:
    """The cap sentence, the Flags row, the Revise stub and the exit gate all name the one
    round-2 trigger: a fix that touches a protected area (principle 5,
    cla.io/decisions/cla-foundation-2026-11-17.md). The older triggers, any round-1 fix
    commit and a severity label, are gone."""
    revise = _read(_REVISE)
    cap = next(line for line in revise.splitlines() if line.startswith("Cap: `--pr-rounds N`"))
    assert "only after round 1 applied a protected-area fix" in cap
    gate = next(line for line in revise.splitlines() if "**Both 0**" in line)
    assert "unless this round applied a protected-area fix, and the cap allows another round" in gate
    assert "only after round 1 applied a fix that touches a protected area" in _flags_row()
    assert "only after round 1 applied a fix touching a protected area" in _revise_stub()
    scanned = {
        "revise.md": revise,
        "SKILL.md Flags row": _flags_row(),
        "SKILL.md Revise stub": _revise_stub(),
        "model-routing.md": _read(_ROUTING),
        "workflow-diagram.md": _read(_WORKFLOW_DIAGRAM),
        "multi-pr discover-and-gate.md": _read(_DISCOVER_AND_GATE),
        "spec-to-pr-retro SKILL.md": _read(_RETRO),
        "run-log-schema.md": _read(_RUN_LOG_SCHEMA),
    }
    for name, text in scanned.items():
        flat = " ".join(text.split())
        assert not _OLD_ROUND_2.search(flat), f"{name} still says round 2 follows any fix commit"
        assert "Important on a high-risk" not in flat, f"{name} still names the retired high-risk Important trigger"
    # Every other site that states the trigger names the protected-area fix.
    for name, text, arm in (
        ("multi-pr discover-and-gate.md", _read(_DISCOVER_AND_GATE), "after a protected-area fix"),
        ("spec-to-pr-retro SKILL.md", _read(_RETRO), "after a protected-area fix"),
        ("run-log-schema.md", _read(_RUN_LOG_SCHEMA), "follows a protected-area fix"),
        ("workflow-diagram.md", _read(_WORKFLOW_DIAGRAM), "after a protected-area fix"),
    ):
        assert arm in " ".join(text.split()), f"{name} states round 2's trigger without the protected-area fix"


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_round_2_reviews_at_round_1s_final_level_not_the_literal_line() -> None:
    """A missing Risk: line is treated as high but never written back, so a later round that
    read the literal line would review the fix diff with the wrong reviewers."""
    revise = _read(_REVISE)
    assert "at round 1's final level (never lower)" in revise
    assert "(its `Risk:` line)" not in revise


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_the_spec_states_the_round_2_trigger() -> None:
    spec = _read(_ROOT / "openspec" / "specs" / "change-workflow" / "spec.md")
    assert "a second review only after a fix that touches a protected area" in spec
    lite = _read(_ROOT / "openspec" / "specs" / "lite-change-workflow" / "spec.md")
    assert "one review round with a single fix round (two for a fix touching a protected area)" in lite, (
        "the lite-pr requirement no longer says when it spends a second fix round"
    )
    assert "- **WHEN** the first review round applies fixes and none of them touches a protected area" in spec
    assert "- **WHEN** the first review round applies a fix that touches a protected area, and `--pr-rounds` allows a second round" in spec


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_the_pr_body_carries_the_risk_line_on_one_line() -> None:
    """Ship's two body examples and the message-style table show the `Risk:` line.
    The body is one line, so each example holds the whole of it."""
    bodies = [line for line in _read(_SHIP).splitlines()
              if re.match(r"(Stacked on #<parent-PR-number>\. )?Closes openspec/changes/<change-name>/\. ", line)]
    assert len(bodies) == 2, f"ship.md holds {len(bodies)} PR body examples, expected plain and stacked"
    for body in bodies:
        assert _RISK_LINE in body, f"a PR body example lacks the Risk line: {body}"
    row = next(line for line in _read(_S2P).splitlines() if line.startswith("| PR body (Ship)"))
    assert _RISK_LINE in row
    assert _RISK_LINE in _read(_LITE_PR), "lite-pr does not tell the agent to write the full Risk line"


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_a_handoff_body_edit_keeps_the_risk_clause() -> None:
    """Handoff rewrites the PR body. Both forms of the rewrite must keep the `Risk:` clause."""
    lines = _read(_HANDOFF).splitlines()
    one_line = next(line for line in lines if "**Few short issues:**" in line)
    assert _RISK_LINE in one_line, "Handoff's one-line body template drops the Risk clause"
    file_form = next(line for line in lines if "the one-liner as refreshed above" in line)
    assert "keeping its refreshed `Risk:` and `Checks:` clauses" in file_form
    row = next(line for line in _read(_S2P).splitlines() if line.startswith("| PR body update (Handoff"))
    assert "`Risk:` clause kept" in row and "keeps it" in row


# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_a_missing_risk_line_means_high_risk() -> None:
    """The one rule for a missing, unreadable or unknown-level line lives in the sizing section;
    Revise and lite-pr cite it by name, so neither can fall back to the low-risk path."""
    section = _read(_ROUTING).split(f"## {_SECTION}", 1)[1].split("\n## ", 1)[0]
    assert _MISSING_LINE_SENTENCE in " ".join(section.split())
    selection = _between(_read(_REVISE), "## Round 1 — agent selection + routing", "## Round 1 — parallel fan-out")
    assert _MISSING_LINE_RULE in selection and "Handoff Issue" in selection
    assert _MISSING_LINE_RULE in _read(_LITE_PR)


def test_model_routing_holds_the_one_sizing_table() -> None:
    text = _read(_ROUTING)
    assert text.count(f"## {_SECTION}") == 1
    section = text.split(f"## {_SECTION}", 1)[1].split("\n## ", 1)[0]
    rows = _TABLE_ROW.findall(section)
    assert len(rows) == 3, f"the sizing section holds {len(rows)} reviewer rows, expected 3"
    assert "Unsure means high" in section
    assert (
        "only after round 1 applied a protected-area fix"
    ) in " ".join(section.split())

def test_prose_is_high_risk_only_when_it_touches_a_protected_rule() -> None:
    """Owner decision 2026-12-16: a prose diff is high risk only when it adds, removes, weakens or
    rewords a rule guarding a protected area, or changes a guard hook, a checker or an agent
    definition. Other skill prose takes the low-risk docs row, and the old "prose-dominant means
    high" rule is gone from the table and from the two skills that restated it."""
    section = _read(_ROUTING).split(f"## {_SECTION}", 1)[1].split("\n## ", 1)[0]
    flat = " ".join(section.split())
    assert "- agent definitions" in section
    assert "prose (a skill, prompt or instruction file) that adds, removes, weakens or rewords a rule guarding a protected area" in flat
    narrow = ('touches "anything shipped to other repos" only when breaking it makes what ships misbehave '
              "in a repo it was not written in, not merely because the changed text ships")
    assert narrow in flat
    assert "- guard hooks and checkers" in section
    assert ("adds, removes, weakens or rewords no rule guarding a protected area, changes no guard hook, "
            "checker or agent definition, and shows no other signal above") in flat
    assert "takes the low-risk docs row" in flat
    assert "changes to agent instructions" not in flat
    assert "On a high-risk diff that is **prose-dominant**" in flat
    # The definition keeps its two clarifiers, so a README diff never counts as prose-dominant.
    assert "than in all other files combined, counted by changed lines per file" in flat
    assert "while a README or docs-tree file outside `skills/` is not one" in flat
    # Round 2 and the protected-area definition read "shipped" the same narrow way.
    round_2 = flat.split("**A second review pass**", 1)[1]
    assert 'with "anything shipped to other repos" read as the prose signal above limits it' in round_2
    assert narrow in " ".join(_read(_BLOCKING).split())
    for name, path in {"model-routing.md": _ROUTING, "revise.md": _REVISE, "lite-pr/SKILL.md": _LITE_PR}.items():
        assert "prose-dominant diff is high risk" not in " ".join(_read(path).split()), (
            f"{name} still makes every prose-dominant diff high risk")


def test_other_skills_cite_the_table_and_carry_no_row() -> None:
    """Each reviewing skill names the section; none holds a risk-level row of its own."""
    citing = {
        "spec-to-pr/SKILL.md": _S2P,
        "spec-to-pr/references/revise.md": _REVISE,
        "_shared/references/ship.md": _SHIP,
        "lite-pr/SKILL.md": _LITE_PR,
        "multi-lite/SKILL.md": _CHAINS["multi-lite"],
        "multi-pr/SKILL.md": _CHAINS["multi-pr"],
    }
    for name, path in citing.items():
        text = _read(path)
        assert _SECTION in text, f"{name} does not cite the section {_SECTION!r}"
        assert not _TABLE_ROW.search(text), f"{name} carries a sizing-table row of its own"
    # A pre-code spec review has no diff and no Risk line, so multi-spec must not point at the
    # PR table; it keeps only the orchestration-economy citation.
    assert _SECTION not in _read(_REVIEW_GATE), "multi-spec's review gate cites the PR sizing table"
    # These carry no row either, whether or not they cite the section.
    for name, path in {
        "multi-spec/SKILL.md": _CHAINS["multi-spec"],
        "multi-spec/references/review-gate.md": _REVIEW_GATE,
        "multi-pr/references/discover-and-gate.md": _DISCOVER_AND_GATE,
        "_shared/references/economy-rules-file.md": _ECONOMY_RULES_FILE,
        "_shared/references/orchestration-rules-file.md": _ORCHESTRATION_RULES_FILE,
    }.items():
        assert not _TABLE_ROW.search(_read(path)), f"{name} carries a sizing-table row of its own"
    assert "plugin-dev:skill-reviewer" in _read(_LITE_PR), "lite-pr lost its skill-reviewer trigger"
    selection = _between(_read(_REVISE), "## Round 1 — agent selection + routing", "## Round 1 — parallel fan-out")
    assert _SECTION in selection, "revise.md round 1 does not dispatch per the sizing section"
    assert "Risk:" in selection, "revise.md round 1 does not read the PR-body Risk line"


def test_the_row_scanner_is_not_vacuous() -> None:
    assert _TABLE_ROW.search("| Low risk, code | `code-reviewer` | Sonnet |")
    assert _TABLE_ROW.search("| High risk | `code-reviewer` + `silent-failure-hunter` | Opus |")
    assert _TABLE_ROW.search("| anything | `code-reviewer` | Opus |")
    assert not _TABLE_ROW.search("| logic / behavior code | `code-reviewer` | per the review-sizing table |")
    assert not _TABLE_ROW.search("| new tests | + `pr-test-analyzer` | sonnet |")
    assert _OLD_ROUND_2.search("Round 2 runs whenever round 1 committed fixes")


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
def test_the_orchestration_rules_live_once_and_all_three_chains_cite_them() -> None:
    assert _ECONOMY.is_file() and _ECONOMY_RULES_FILE.is_file()
    economy = _read(_ECONOMY)
    assert "git status --porcelain --ignored --untracked-files=all" in economy
    assert "explicit `model:`" in economy
    # One debris snapshot around the last run on the final commit. An empty checks answer is
    # queried once more before it reads as "no CI", and an error never reads as green.
    assert "**Check for debris around the last test run on the final commit.**" in economy
    rule_12 = " ".join(economy[economy.index("12. **Check GitHub for PR state.**"):economy.index("13. **Plan for an agent")].split())
    assert "`repos/<owner>/<repo>/pulls/<n>`" in rule_12
    assert "`repos/<owner>/<repo>/commits/<sha>/check-runs` and `repos/<owner>/<repo>/commits/<sha>/status`" in rule_12
    assert "`pending` with a `total_count` of 0 means no statuses" in rule_12
    assert 'No checks in either may mean none have registered yet, just after a push: wait once and query again.' in rule_12
    assert "Still none means the repo runs no CI for this PR." in rule_12
    assert "Any other error means the state is unknown, so do not treat the PR as green." in rule_12
    assert "means it runs none" not in rule_12
    for name, path in _CHAINS.items():
        text = _read(path)
        assert _ECONOMY_POINTER in text, f"{name}/SKILL.md does not cite {_ECONOMY_POINTER}"
        assert "full suite once" not in text, f"{name}/SKILL.md copies a rule from {_ECONOMY.name}"


def test_the_final_test_run_is_sized_to_the_change() -> None:
    """Issue #448: rule 3 said "run the full suite once, on the final commit" with no condition.
    A repo cannot edit the economy rules file that setup writes, so it could not size the run.
    Rule 3 now sizes the run on the whole diff and keeps the orchestrator's own re-verification.
    A repo policy replaces the sizing, but it cannot shrink a skill's full-suite merge gate.
    Rule 10's post-merge run follows the same sizing."""
    economy = " ".join(_read(_ECONOMY).split())
    rule_3 = economy[economy.index("3. **Test narrowly"):economy.index("4. **One PR at a time")]
    assert "The orchestrator re-verifies that commit itself" in rule_3
    assert "Size the run on the whole diff" in rule_3
    assert "only when every changed file is docs, config or infra-as-code" in rule_3
    assert "only when neither the build nor the test suite loads them" in rule_3
    assert "Any other diff gets the full suite once. When unsure, treat the change as code." in rule_3
    assert "(`CLAUDE.md` or `AGENTS.md`) or in `cla.io/project-facts.md` replaces the two bullets" in rule_3
    assert "names the full suite or the full gate keeps it for that merge." in rule_3
    assert "including any skip the skill states. A repo policy may add to that gate but never shrink it." in rule_3
    rule_10 = economy[economy.index("10. **Run full test suites"):economy.index("11. **Plan the merge")]
    assert "Rule 3 sizes that run over every merged diff: the full suite if any merged diff falls outside the targeted case." in rule_10
    assert "runs the full suite once on the base branch" not in rule_10
    assert "Run the full suite once, on the final commit." not in economy


def test_the_economy_rules_keep_the_long_chat_handoff() -> None:
    """Rule 5 is the only place a chain is told to stop carrying a long context. A silent
    rewrite that drops the handoff file or the fresh session would pass every other test."""
    rule = " ".join(_read(_ECONOMY).split())
    assert "**Hand off a long chat.**" in rule
    assert "write a handoff file and continue in a fresh session" in rule
