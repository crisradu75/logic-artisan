"""Mutation batch for test_orchestrators_state_turn_liveness.py.

The guard reads prose, so it carries the ordinary risk of a prose-matching
check: passing by finding a word while the rule it vouches for has lost the
property that made it work. Each mutant removes ONE property and leaves the
surrounding text intact, which is what a real rewrite would do.

The last three mutants aim at the GUARD rather than a skill. Its structural properties —
the declared family, the seam exemption, the span cap — cannot be exercised from
the asset side, and every one of them was a live defect in an earlier revision:
a review proved that emptying `_FAMILY` or `_MARKERS` left tests passing while
reading nothing, that an unconstrained `None` silenced two of three seams, and
that markers scattered through one large block satisfied a plain "same block"
test. A batch that only mutates the assets would have caught none of those.

Run: python3 plugin-tests/mutate.py plugin-tests/mutants/consistency/test_orchestrators_state_turn_liveness.py
"""

from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
DEV = Path(__file__).resolve().parents[2]
SKILLS = PLUGIN / "skills"
GUARD = DEV / "tests" / "consistency" / "test_orchestrators_state_turn_liveness.py"

# Scoped to the ONE guard under test, never to `tests/consistency/` as a whole:
# a batch pointed at an area reports every mutant "killed" the moment anything
# else in that area is red, and proves nothing it claims to.
#
# That was not hypothetical here. `pytest plugin-tests/tests/consistency/` was
# 1-failed for exactly this reason until `fix/consistency-scope-import`:
# `test_overlays_are_reachable.py` imported the staleness guard from
# `.claude/plugins/cla/conformance-checks/tests`, a directory the dev-tree
# extraction deleted, and it resolved in a FULL run only because collecting
# `tests/conformance/` first put a module of that name in `sys.modules`. The
# guard is fixed and the area is green now; the file-scoping stays on its own
# merits.
TARGETS = [GUARD]

SHARED = SKILLS / "_shared" / "references" / "turn-liveness.md"

MUTANTS = [
    (
        "multi-pr's line loses the mechanical same-message form",
        SKILLS / "multi-pr" / "SKILL.md",
        "put status text and the next tool call in the same message",
        "put status text and the next tool call wherever reads best",
        TARGETS,
    ),
    (
        "multi-pr's line loses its pointer to the full rule",
        SKILLS / "multi-pr" / "SKILL.md",
        "GitHub issue and the chain continues. Full rule and the watchdog: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`.",
        "GitHub issue and the chain continues. Full rule and the watchdog: elsewhere.",
        TARGETS,
    ),
    (
        "multi-lite's line loses its pointer to the full rule",
        SKILLS / "multi-lite" / "SKILL.md",
        "Full rule and the watchdog: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`",
        "Full rule and the watchdog: elsewhere",
        TARGETS,
    ),
    (
        "multi-spec's line loses the mechanical same-message form",
        SKILLS / "multi-spec" / "SKILL.md",
        "put status text and the next tool call in the same message, above all",
        "put status text and the next tool call wherever reads best, above all",
        TARGETS,
    ),
    (
        "spec-to-pr, the rule's origin, loses the mechanical form",
        SKILLS / "spec-to-pr" / "SKILL.md",
        "**Status text and the next tool call go in the same message**",
        "**Status text and the next tool call go wherever reads best**",
        TARGETS,
    ),
    (
        "multi-pr's seam stops stating the mechanical form",
        SKILLS / "multi-pr" / "references" / "change-loop.md",
        "go in the same message (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`)",
        "follow promptly (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`)",
        TARGETS,
    ),
    (
        "multi-spec's seam loses its pointer",
        SKILLS / "multi-spec" / "references" / "authoring-brief.md",
        "(`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`)",
        "(see the skill)",
        TARGETS,
    ),
    (
        "the shared rule reverts to the asked-a-question discriminator",
        SHARED,
        "The test is whether a **pending event** will",
        "The test is whether a **question** will",
        TARGETS,
    ),
    (
        "the shared rule drops announcing-is-not-doing",
        SHARED,
        "the next step **is not a",
        "the next step is good",
        TARGETS,
    ),
    (
        "the shared rule lets a question go out for any reason",
        SHARED,
        "A question goes out only for a",
        "A question goes out whenever it helps, for a",
        TARGETS,
    ),
    (
        "the shared rule lets a message ask and then act",
        SHARED,
        "**ends at that question**, with no tool call after it",
        "may go on to its next tool call",
        TARGETS,
    ),
    (
        "the shared rule drifts to a third legitimate exit case",
        SHARED,
        "legitimate in exactly two cases",
        "legitimate in exactly three cases",
        TARGETS,
    ),
    (
        # The declared-family tripwire. Dropping a chain skill must fail via
        # `promising <= set(_FAMILY)` and the floor, not pass by checking one
        # fewer — that silent shrink is why the literal replaced a derived key.
        "a chain skill silently drops out of the declared family",
        GUARD,
        '"multi-lite": ("references/candidate-loop.md", "move to the next candidate"),',
        "# dropped",
        TARGETS,
    ),
    (
        # An unconstrained None was a silent opt-out from the seam requirement.
        "the seam exemption stops being pinned to spec-to-pr alone",
        GUARD,
        '_SEAMLESS = {"spec-to-pr"}',
        '_SEAMLESS = {"spec-to-pr", "multi-pr", "multi-lite", "multi-spec"}',
        TARGETS,
    ),
    (
        # Without the cap, markers scattered through a large unrelated block
        # satisfy "same block". A reviewer defeated the guard exactly this way.
        "the adjacency cap widens until any block satisfies it",
        GUARD,
        "_MAX_SPAN = 1200",
        "_MAX_SPAN = 100000",
        TARGETS,
    ),
]

# Two properties are NOT mutated, deliberately. Recorded here rather than left as
# a silent gap, because "the batch is all-green" would otherwise imply a coverage
# this batch does not have.
#
# **The `_MARKERS` floor.** Replacing `assert len(_MARKERS) == 3 and all(_MARKERS)`
# with `assert True` survives, and correctly. In an earlier revision empty markers
# made every check vacuously pass, which is why the floor exists — but the rewrite
# made `_span_of_best_block` compute `max()` over an empty sequence, so empty
# markers now RAISE rather than pass. The floor buys a legible message instead of
# a `ValueError`; it is no longer what stops the vacuity.
#
# **The line/paragraph granularity split.** Switching SKILL.md to
# `paragraphs=True` also survives, because `_blocks` is a strict superset of
# `_lines` and the span function takes the TIGHTEST span — so adding paragraph
# blocks can only lower it, never raise it. The split still matters (it rejects
# markers spread across two adjacent bullets that happen to fall inside the span
# cap), but that is unreachable by mutating source against a healthy tree.
#
# Both are the same class: a floor is unexercised while the thing it floors is
# healthy. They are covered structurally instead, by
# `test_the_guard_notices_when_its_own_state_is_gutted`,
# `test_the_adjacency_cap_is_load_bearing` and
# `test_line_granularity_rejects_markers_split_across_bullets` — which is the
# form `_shared/references/test-quality-gates.md` prefers anyway, since a tamper test
# keeps holding after a later refactor turns the check into a no-op.
