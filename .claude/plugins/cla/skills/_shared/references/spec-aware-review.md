# The spec-aware ask for the code reviewer

Given to `code-reviewer` in spec-to-pr Revise round 1 only and in lite-pr Review's first pass only
(autopilot dispatches as lite-pr does). It checks the code against the specs, which the diff alone
cannot show.

**When.** The diff changes behaviour (any path that is not docs only) and at least one spec path
below applies. With none, leave the ask out; spec-to-pr then sets no `spec_mismatches`.

**Spec paths.** The change's spec deltas (`openspec/changes/<name>/specs/*/spec.md`, spec-to-pr
only), the live spec of each capability with a delta, and any other live spec
(`openspec/specs/<capability>/spec.md`) the diff edits or whose behaviour it touches. Name them as
absolute paths beside the diff file. Neither reviewer set knows this ask, so the prompt carries it
verbatim:

> Also read the spec files named here; you may use `Read`, `Grep` and `Glob` on the repository to find each marked test, still with no git command. Report as ordinary findings: (a) code that contradicts a requirement; (b) user-visible behaviour this change adds that no requirement or scenario describes; (c) a requirement this change adds or modifies whose marked test (the one under a `requirement:` or `scenario:` comment naming it) would still pass if the code broke it. Start each such summary with `spec (a)`, `spec (b)` or `spec (c)`, and cite the requirement as `<spec> / <heading>` and the code line; one without both is `suspected`. Also return `spec files read:` with the paths you read, or `spec files: none readable`.

**Weight.** Advisory: a `spec (…)` finding blocks only when it meets
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, like any other finding; the
rest go to `TODO.md`.

**The count** (spec-to-pr's `spec_mismatches`, in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`): the `spec (…)` findings not
refuted at Revise's 1b and not closed-by-disproof, blocking or not. Set it only when the reviewer
reviewed a diff and its `spec files read:` list is not empty; otherwise leave it out.
