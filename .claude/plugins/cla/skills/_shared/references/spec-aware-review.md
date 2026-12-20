# The spec-aware ask for the code reviewer

Read before briefing `code-reviewer` in spec-to-pr Revise round 1 and lite-pr Review's first pass
(autopilot dispatches as lite-pr does). It checks the code against the specs the change claims to
follow, which the diff alone cannot show.

**When.** The diff changes behaviour (any path that is not docs only) and the repo has
`openspec/specs/`. Otherwise leave it out.

**What to pass.** Beside the diff file, name the absolute paths of the change's spec deltas
(`openspec/changes/<name>/specs/*/spec.md`, spec-to-pr only) and of each live spec the diff edits or
whose behaviour it touches (`openspec/specs/<capability>/spec.md`). Paths, not text. The
`pr-review-toolkit:` reviewer that reviews a protected diff does not know this ask, so the prompt
carries it in full, whichever prefix:

> Also read the spec files named here, and report as ordinary findings: (a) code that contradicts a requirement; (b) user-visible behaviour this change adds that no requirement or scenario describes; (c) a requirement this change adds or modifies whose marked test (the one under a `requirement:` or `scenario:` comment naming it) would still pass if the code broke it. Start each such summary with `spec (a)`, `spec (b)` or `spec (c)`, and cite the requirement as `<spec> / <heading>` and the code line; one without both is `suspected`.

**Weight.** Advisory: a `spec (…)` finding blocks only when it meets
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, like any other finding; the
rest go to `TODO.md`. spec-to-pr counts them in its run record (`spec_mismatches` in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`).
