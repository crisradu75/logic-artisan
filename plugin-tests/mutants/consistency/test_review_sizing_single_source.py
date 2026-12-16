"""Mutation batch for test_review_sizing_single_source.py.

Each mutant puts back one thing the risk-sized-review change removed or moved: the `Risk:`
line dropped from the PR body, the old round-2 trigger, a sizing-table row copied into a
skill, a chain skill dropped from the orchestration reference, or the table losing a row.

Run: python3 plugin-tests/mutate.py plugin-tests/mutants/consistency/test_review_sizing_single_source.py
"""

from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
DEV = Path(__file__).resolve().parents[2]
SKILLS = PLUGIN / "skills"
ROUTING = SKILLS / "_shared" / "references" / "model-routing.md"
ECONOMY = SKILLS / "_shared" / "references" / "orchestration-economy.md"
REVISE = SKILLS / "spec-to-pr" / "references" / "revise.md"
SHIP = SKILLS / "_shared" / "references" / "ship.md"
S2P = SKILLS / "spec-to-pr" / "SKILL.md"
LITE_PR = SKILLS / "lite-pr" / "SKILL.md"
MULTI_LITE = SKILLS / "multi-lite" / "SKILL.md"
MULTI_PR = SKILLS / "multi-pr" / "SKILL.md"
MULTI_SPEC = SKILLS / "multi-spec" / "SKILL.md"
REVIEW_GATE = SKILLS / "multi-spec" / "references" / "review-gate.md"
DISCOVER_AND_GATE = SKILLS / "multi-pr" / "references" / "discover-and-gate.md"
HANDOFF = SKILLS / "spec-to-pr" / "references" / "handoff.md"
GUARD = DEV / "tests" / "consistency" / "test_review_sizing_single_source.py"

TARGETS = [GUARD]

MUTANTS = [
    (
        "ship.md's plain PR-create example drops the Risk line",
        SHIP,
        '--body "Closes openspec/changes/<change-name>/. Checks: build + lint passed. Risk: <level> — <reason>; reviewers: <list>."',
        '--body "Closes openspec/changes/<change-name>/. Checks: build + lint passed."',
        TARGETS,
    ),
    (
        "ship.md's stacked PR-create example drops the Risk line",
        SHIP,
        '<parent-PR-number>. Closes openspec/changes/<change-name>/. Checks: build + lint passed. Risk: <level> — <reason>; reviewers: <list>."',
        '<parent-PR-number>. Closes openspec/changes/<change-name>/. Checks: build + lint passed."',
        TARGETS,
    ),
    (
        "the message-style table drops the Risk line",
        S2P,
        " Checks: <the checks that ran>. Risk: <level> — <reason>; reviewers: <list>.` |",
        " Checks: <the checks that ran>.` |",
        TARGETS,
    ),
    (
        "revise.md brings back round 2 after any fix commit",
        REVISE,
        "Round 2 runs only after round 1 applied a protected-area fix (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`), and the cap allows it.",
        "Round 2 runs whenever round 1 committed fixes, and the cap allows it.",
        TARGETS,
    ),
    (
        "the exit gate runs another round after any committed fix",
        REVISE,
        "unless this round applied a protected-area fix, and the cap allows another round",
        "unless this round committed fixes and the cap allows another round",
        TARGETS,
    ),
    (
        "the Flags row brings back round 2 after any fix commit",
        S2P,
        "round 2 runs only after round 1 applied a fix that touches a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`); `1` opts out",
        "round 2 runs whenever round 1 committed fixes; `1` opts out",
        TARGETS,
    ),
    (
        "the Revise stub brings back round 2 after any fix commit",
        S2P,
        "round 2 runs only after round 1 applied a fix touching a protected area, scoped to that fix diff.",
        "round 2 runs whenever round 1 committed fixes, scoped to that fix diff.",
        TARGETS,
    ),
    # Removed: "revise.md drops round 2 after a high-risk Important fix", "the exit gate drops
    # round 2 after a high-risk Important fix" and "the sizing section drops round 2 after a
    # high-risk Important fix". The Critical-or-high-risk-Important trigger they planted
    # against is gone; round 2's one trigger is now a protected-area fix, which the "...brings
    # back round 2 after any fix commit" mutants above plant against. The prose beside it (the
    # re-entry arm, the resume fail-safe sentence, the guard-hook item in the protected-area
    # list) was tried as a stand-in and SURVIVED: no test pins those sentences, so they are
    # not planted here.
    # Removed: "the exit gate runs round 2 after a low-risk Important fix". The low-risk
    # versus high-risk Important split it planted against is gone: round 2's one trigger is
    # now a protected-area fix. The nearest bug, the exit gate running a round after any
    # committed fix, is the mutant "the exit gate runs another round after any committed fix".
    (
        "the economy rules drop the long-chat handoff",
        ECONOMY,
        "write a handoff file and",
        "keep going in the same session and",
        TARGETS,
    ),
    # Removed: "revise.md's cap sentence judges risk by the literal Risk line again". The cap
    # sentence no longer names a risk level at all (it names only the protected-area trigger),
    # so there is nothing in it to revert. The level pin lives in Round N, which
    # "revise.md judges risk by the literal Risk line again" and "round N re-judges risk ..." cover.
    (
        "revise.md judges risk by the literal Risk line again",
        REVISE,
        "at round 1's final level (never lower). Do not",
        "at the literal level (its `Risk:` line). Do not",
        TARGETS,
    ),
    (
        "multi-pr's caps question brings back round 2 after any fix commit",
        DISCOVER_AND_GATE,
        "runs round 2 after a protected-area fix; offer 3",
        "runs round 2 after any committed fix; offer 3",
        TARGETS,
    ),
    (
        "lite-pr copies a sizing-table row instead of citing the table",
        LITE_PR,
        "**Dispatch the review agents directly",
        "| Low risk, code | `code-reviewer` | Sonnet |\n**Dispatch the review agents directly",
        TARGETS,
    ),
    (
        "multi-pr copies a sizing-table row instead of citing the table",
        MULTI_PR,
        "**This skill does not reimplement `/cla:spec-to-pr`.**",
        "| High risk | `code-reviewer` | Opus |\n**This skill does not reimplement `/cla:spec-to-pr`.**",
        TARGETS,
    ),
    (
        "spec-to-pr's SKILL.md copies a sizing-table row",
        S2P,
        "### Revise — PR-review loop",
        "| High risk | `code-reviewer` | Opus |\n### Revise — PR-review loop",
        TARGETS,
    ),
    (
        "multi-pr's discover-and-gate copies a sizing-table row",
        DISCOVER_AND_GATE,
        "3. **`/cla:spec-to-pr` caps.**",
        "| High risk | `code-reviewer` | Opus |\n3. **`/cla:spec-to-pr` caps.**",
        TARGETS,
    ),
    (
        "multi-spec's review gate copies a sizing-table row",
        REVIEW_GATE,
        "## Step 4 — Dispatch three agents, once, over the whole batch (when any change is large or the batch total `e` is 25 or more)",
        "| High risk | `code-reviewer` | Opus |\n## Step 4 — Dispatch three agents, once, over the whole batch (when any change is large or the batch total `e` is 25 or more)",
        TARGETS,
    ),
    (
        "multi-spec's review gate points a pre-code spec review at the PR table again",
        REVIEW_GATE,
        "so there is no diff or `Risk:` line to size by:",
        'so reviewer sizing follows "Review sizing by risk" in the same file:',
        TARGETS,
    ),
    (
        "lite-pr stops telling the agent to write the Risk line",
        LITE_PR,
        "put one line in the PR body: `Risk: <level> — <reason>; reviewers: <list>.`",
        "put one line in the PR body.",
        TARGETS,
    ),
    (
        "the sizing section drops the missing-line-means-high rule",
        ROUTING,
        "diff as high risk. Say so in your report.",
        "diff as low risk. Say so in your report.",
        TARGETS,
    ),
    (
        "revise.md stops citing the missing-line-means-high rule",
        REVISE,
        "treat the diff as high risk (\"A missing line means high\" in that section). In that case record a Handoff Issue, which `handoff.md` always lists. ",
        "",
        TARGETS,
    ),
    (
        "lite-pr stops citing the missing-line-means-high rule",
        LITE_PR,
        "treat the diff as high risk. Say so in your report, as \"A missing line means high\" in that section says. ",
        "",
        TARGETS,
    ),
    (
        "the sizing section brings back round 2 after any fix commit",
        ROUTING,
        "fix diff with the same reviewers, at round 1's final level",
        "fix diff. Round 2 runs whenever round 1 committed fixes, with the same reviewers, at round 1's final level",
        TARGETS,
    ),
    (
        "Handoff's one-line body template drops the Risk clause",
        HANDOFF,
        "Checks: <the checks that ran>. Risk: <level> — <reason>; reviewers: <list>. Known issues:",
        "Checks: <the checks that ran>. Known issues:",
        TARGETS,
    ),
    (
        "Handoff's body-file form drops the Risk clause",
        HANDOFF,
        "the one-liner as refreshed above, keeping its refreshed `Risk:` and `Checks:` clauses, plus",
        "the one-liner as refreshed above, plus",
        TARGETS,
    ),
    (
        "the sizing section makes every prose-dominant diff high risk again",
        ROUTING,
        "**Unsure means high.**",
        "**Unsure means high.** A prose-dominant diff is high risk.",
        TARGETS,
    ),
    (
        "the sizing section stops sending other prose to the low-risk row",
        ROUTING,
        "takes the low-risk docs",
        "takes the high-risk",
        TARGETS,
    ),
    (
        "the sizing section drops the agent-definitions signal",
        ROUTING,
        "- agent definitions\n",
        "",
        TARGETS,
    ),
    (
        "the skill reviewer joins every prose-dominant diff, not only a high-risk one",
        ROUTING,
        "On a high-risk diff that is **prose-dominant**",
        "On a diff that is **prose-dominant**",
        TARGETS,
    ),
    (
        "spec-to-pr's Revise reference stops citing the table",
        REVISE,
        "Dispatch the reviewers and models that \"Review sizing by risk\" in `model-routing.md` gives for that level.",
        "Dispatch the reviewers.",
        TARGETS,
    ),
    (
        "the sizing table loses its high-risk row",
        ROUTING,
        "| High risk | `code-reviewer` + `silent-failure-hunter` | Opus |",
        "",
        TARGETS,
    ),
    (
        "the sizing section stops saying unsure means high",
        ROUTING,
        "**Unsure means high.**",
        "**Unsure is judged case by case.**",
        TARGETS,
    ),
    (
        "multi-pr stops citing the orchestration reference",
        MULTI_PR,
        " Cost rules for dispatch, tests and debris: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`",
        "",
        TARGETS,
    ),
    (
        "multi-lite stops citing the orchestration reference",
        MULTI_LITE,
        " Cost rules for dispatch, tests and debris: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`",
        "",
        TARGETS,
    ),
    (
        "multi-spec stops citing the orchestration reference",
        MULTI_SPEC,
        " Cost rules for dispatch, tests and debris: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`",
        "",
        TARGETS,
    ),
    (
        "multi-spec copies a rule from the orchestration reference",
        MULTI_SPEC,
        "Standing discipline across every phase below",
        "Run the full suite once. Standing discipline across every phase below",
        TARGETS,
    ),
    (
        "the orchestration reference drops the debris check",
        ECONOMY,
        "git status --porcelain --ignored --untracked-files=all",
        "git status",
        TARGETS,
    ),
    (
        "round N re-judges risk from the smaller fix diff",
        REVISE,
        "gives for round 1's final level. A later round never uses a lower level than round 1.",
        "gives for the fix diff's own risk.",
        TARGETS,
    ),
    (
        "round 1 stops rewriting the Risk clause when it raises the level",
        REVISE,
        "raise the level to high. If you raised it, rewrite the PR body's `Risk:` clause to the raised level",
        "raise the level to high.",
        TARGETS,
    ),
    (
        "the sizing section lets round 2 drop below round 1's level",
        ROUTING,
        "at round 1's final level, never lower",
        "for the fix diff's own risk",
        TARGETS,
    ),
]
