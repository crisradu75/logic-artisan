# Skill-authoring doctrine

Part of the [CLA developer guide](../DEVELOPER-GUIDE.md), section 11 ("Adding a skill"). Guidance
for whoever writes or restructures a skill in this repo. It used to ship as
`skills/_shared/references/skill-authoring.md`, but no skill read it at runtime, so it moved here on
2026-12-16 (`cla.io/decisions/prompt-diet-2026-12-16.md`, item `shared-references-diet`).
`spec-to-pr` is the largest worked example: its `references/{revise,archive,handoff}.md` and
`_shared/references/ship.md` show the split in practice.

## The transformation, in order

1. **Baseline.** `python3 plugin-tests/scripts/measure_load.py --skill <skill>` — record before.
2. **Classify every section** as INLINE-invariant (stays) or MECHANICS (moves) — see the boundary below.
3. **Move mechanics** into on-demand `references/*.md` (per-phase or per-topic; reuse existing reference files, don't duplicate). Each moved section leaves a **short inline stub** = the load-bearing one-liner(s) + a mandatory **"read `references/<name>.md` first"** pointer.
4. **Route repo-specific material out of the plugin** — a fact (a real file name, a command) to the repo's `cla.io/project-facts.md`, a rule that applies to one skill to `cla.io/overlays/<skill>.md`, a dated incident to `cla.io/lessons-learned/` — leaving the generic procedure in the reference. A repo token never lands in a shipped generic reference, because it means nothing in the repo that installs the plugin.
5. **Update the `## References` list** for any new file.
6. **Post-size + validate** (see "Validation" below).

## Keep-inline vs move boundary (conservative)

**Correctness-gating invariants stay inline as one-liners; only mechanics, rationale, templates and examples move.** Each stub is **self-sufficient for its own invariant** — it carries the rule itself, not just a "read the reference" pointer, so a skipped read loses the procedure, never the gate. **Beyond those one-liners a stub need not restate its reference**: a mandatory reference is read in full anyway, so a second copy only doubles the words and the places to keep in step. Rationale goes to a reference read only when revising the skill (`spec-to-pr/references/design-tradeoffs.md`).

**Stays inline:**
- The hoisted skill-level rules block.
- Mode/argument detection, the autonomy/halt contract (+ its exceptions), the per-loop caps (a flags table can carry them).
- The standalone correctness rules (e.g. Bash-style discipline, Continue-on-everything, Development-only boundary) — they may become hoisted bullets, but do not consolidate into a runtime-rules-style reference.
- Per phase: the load-bearing one-liner invariants + the mandatory-read pointer.

**Moves to `references/*.md`:** step-by-step procedures, exact bash/command recipes, snippets, templates, the full option text of a question to the user, rationale/tradeoff prose, and worked examples.

## The repeat-offender checklist (what tends to get dropped)

These invariants commonly live in *phase-step prose* rather than the hoisted block, so a restructure silently drops them from the inline stub. Check each is still inline after the move:

- **`git_state`-before-every-commit** — the most frequent: a restructure dropped it from the stub and only review caught it. If the skill runs its own commits, it is a hoisted one-liner, not left only in the moved recipe.
- **Path-scoped staging** (a pointer to `_shared/references/bash-discipline.md`).
- The skill's **merge / quarantine / halt authorization** (e.g. multi-pr's whole-chain-halt vs multi-lite's downstream-only quarantine — these differ per skill; keep the skill's own semantics, not a sibling's).
- Any **safety-confirmation gate** (e.g. codify-learnings' interactive-apply confirmation; spec-to-pr's destructive-git ask).
- Push-verification, exit-gate, and no-unresolved-finding rules.

## Validation (before shipping)

- **`measure_load.py` after** — note before/after. A size target is aspirational, not a gate: correctness prose staying inline wins over hitting a number, and moving an invariant out to shrink the file is the way a word count gets gamed. The behaviour-preservation read below is the guard.
- **Conformance guard** — `python3 plugin-tests/scripts/check_no_project_tokens.py` exits 0: no repo token, no hardcoded absolute developer path and no issue or PR number of this repo in a shipped file.
- **Pointer resolution** — every mandatory-read pointer resolves to a real file; a cross-skill pointer (e.g. `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`) uses the full path.
- **A behaviour-preservation read** — diff removed-vs-retained lines and confirm no correctness-gating invariant left inline context and each stub is self-sufficient.

## When a sentence of prose earns a test

Prefer not to add a test that only pins a sentence of skill prose. It proves the sentence survives,
not that an agent follows it, and every later rewording has to edit the test too. The exception is a
sentence that is a rule guarding a protected area, where losing it unnoticed is the harm: the areas
are defined in `.claude/plugins/cla/skills/_shared/references/blocking-findings.md`. A test that
checks something the sentence depends on (a path that resolves, a command that exists, two files
that must agree) is not this case.

## Completion criteria — every step says how the agent knows it is done

A step an agent cannot self-check is a step it will report complete while half-done. Progressive
disclosure decides *where* an instruction lives; this decides whether the instruction is finishable.
For each numbered step or phase, the reader can answer "am I done?" from the step itself — with a
check, not a feeling:

- ❌ "Review the affected files." → done is unobservable; any amount qualifies.
- ✅ "Review every file the Impact section names; each one gets a verdict line in the report." → done is countable against a list.
- ❌ "Make sure the tests still pass." → which tests, and what proves it?
- ✅ "`pytest` over the repo's test scope exits 0." → one command, one bit.

Two shapes satisfy this cheaply: name the artifact the step must produce (a row, a commit, a file),
or name the command whose exit code settles it. This is the grounding contract (a claim resolves to
verbatim evidence or an explicit NOT-FOUND) applied to *work* rather than to *claims*.

## Prove it adjacent — a claim about the repo carries the command that settles it

When prose in this plugin asserts a fact about the repo's own state — a count, a "measured", a
"zero", an "always"/"never", a "nothing else does X" — put the command that proves it on the next
line:

```
# 99 files scanned, 36 using the placeholder (python -c "…_scanned_files()…")
```

1. **The claims that are wrong are the ones nobody could re-run.** Every false assertion caught in
   this repo's reviews was falsifiable by a single command the author never ran — "widening the
   roots fails on the fixtures" (it yields zero violations), "deleting the skill changes the floors"
   (it changes them by zero).
2. **A number without its command rots silently.** `lib/log_run.py` carried "132 records" against an
   actual 0 for months.
3. **One comment can falsify itself.** A note claiming "no repo token appears in these files" that
   itself contained the token shipped here. Re-running the adjacent command after the edit catches it.

The counter-rule: **if the claim needs no command, it needs no comment.** "This list is hand-typed
on purpose" is a design statement, not a measurement, and adding a fake command to it is worse than
nothing.
