# multi-spec — batch review gate (Phase 4)

Adapts `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/checklist.md` — this repo's single source of truth for change review — from its single-change shape to a whole-batch dispatch. Reuse its verification checks and verdict rubric, and the agent prompts and model routing in `dispatch.md` beside it, **verbatim**; only the scope (one change → N changes in one dispatch) and the report grouping (by change name) differ. Do not fork a second review methodology — if the checklist changes, this adaptation should be re-read, not independently maintained.

## Why one review for the whole batch, not N single-change reviews

1. **Cross-change staleness is the batch-specific defect class.** A rescoped change can leave a stale cross-reference in a sibling, invisible to a reviewer that sees one change directory at a time.
2. **Cost.** The verification work (checks `0a`–`0l`) batches naturally, and N single-change dispatches of three agents cost about N times one dispatch fed all N changes. <!-- enumerates-checks -->

## Step 1 — Skip this whole gate for a batch of exactly 1

If the plan (`references/plan-schema.md`) has only one change, there is no cross-change staleness class to catch — invoke the single-change `review-change` checklist directly on that one change instead of this adaptation. Its own size gate then decides inline or dispatch. Then go to Step 7 with that change's verdict, so it still gets its fixes applied and its review record written.

## Step 2 — Read artifacts and pre-gather facts, across every change

Read every change's `openspec/changes/<name>/{.openspec.yaml,proposal.md,design.md,tasks.md,specs/*/spec.md}` — design.md and `specs/` may be absent (design.md is written only on a stock trigger; a `skip_specs` change has no delta), and an absent one reads as "(absent)", not as an incomplete change. Batch the reads into as few messages as possible (all N changes' artifacts in one parallel batch, same "maximize parallelism in pre-gathering" rule the checklist itself states).

Run the same high-yield checks **per change** — note that `0a`–`0e` and `0j`–`0l` live in `checklist.md` itself; the repo-specific checks (`0f`–`0i`, and 1–9) come from `cla.io/overlays/review-change.md` when that file is present, which the checklist reads alongside itself. When it is present, read it here too, or the batch gate silently skips exactly the checks that catch the most repo-specific defects. Then add one check this adaptation introduces:

**B1 — Cross-change cross-reference check (the reason this gate is batched at all).** *(Labelled `B1`, outside the `0[a-z]` namespace entirely: `checklist.md` defines `0a`–`0l` and grows by the next free letter, and a shared label would read as a check already run.)* For every claim in one change's artifacts that references another change in this same batch (by name, by a shared data model, by "depends on X" prose), verify it against that OTHER change's actual authored artifacts, not just against the referencing change's own assumptions. This is the direct analogue of checks 0a-0b but pointed across change boundaries instead of at source code — a claim like "change B's new nullable columns are read by this change" must be checked against change B's actual `design.md`/`specs/`, not assumed correct because change B "should have" done that. <!-- enumerates-checks -->

Build ONE context brief covering all N changes (same table format as the checklist, with a `Change` column prepended so findings are attributable).

## Step 3 — Size gate, per change

Apply the checklist's Step 3 size gate to **each** change on its own counts. Then sum the claim count `e` across the batch: a batch of individually small changes can still make too many claims to review inline. Then:

- **Every change grades small and the batch's total `e` is under 25** → no dispatch. Review the batch inline: the per-change checks above, B1 across the batch, and the checklist's weight and proof checks, then go to Step 5.
- **Any change grades large, or the batch's total `e` is 25 or more** → Step 4, one dispatch over the whole batch, so B1 still sees every change at once.

Record each change's grade and the batch's total `e` in the batch report.

## Step 4 — Dispatch three agents, once, over the whole batch (when any change is large or the batch total `e` is 25 or more)

Same model routing as `review-change/references/dispatch.md` (the checklist's Step 4), per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`'s "Review-agent dispatch" table. This is a review of specs before any code exists, so there is no diff or `Risk:` line to size by:

- **Agent 1 (Design Reviewer) → `opus`**
- **Agents 2 & 3 (Task Reviewer, Spec & Codebase Reviewer) → `sonnet`**

Use the same three agent prompts verbatim from `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/dispatch.md`, with every `<shared:>` and `<inject:>` placeholder filled and that file's placeholder grep run before dispatch, plus these adaptations:

- **"Change:"** becomes a list of all N change names.
- **"Affected area:"** becomes the union of affected areas (workspace members, where the repo has them) across the batch.
- **Content fields** (Proposal/Design/Tasks/Delta specs content) carry the FULL text of every change's corresponding artifact, or "(no design.md)" / "(skip_specs)" where it is absent, clearly delimited by a `## Change: <name>` heading per change, so the agent can attribute findings to the right one.
- **Add check B1** (cross-change cross-reference verification) to each agent's existing check list, framed the same way `dispatch.md`'s agent prompts frame their own domain-specific checks.
- **Output format** — same line kinds as the checklist, including its `- [Open] …` kind for a row that carries no severity, but each line is prefixed with `[<change-name>]` so Phase 4's fix-application step can route each finding to the right change directory: `- [<change-name>] [Critical/Important/Suggestion] Issue description`, and `- [<change-name>] [Open] <what could not be settled>: <what it would take to settle it>`.

## Step 5 — Aggregate and report, grouped by change

Same deduplication and report shape as the checklist's Step 5, with one addition: group the `### Fix before implementing` / `### Fix during implementation` / `### Suggestions` / `### Open questions` sections by `[<change-name>]` prefix so Phase 4's fix step can work through them change-by-change. Compute the READY / FIX FIRST / RETHINK verdict **per change** (a batch can have one change RETHINK-worthy while the rest are READY — do not collapse to a single batch-wide verdict, since Phase 4's fix step needs to know which specific change(s) need edits).

## Step 6 — Verdict integrity

The "no capitulation, no sycophancy" rules (INT-CAP / INT-SYC, in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/review-integrity.md`) apply exactly as written, per change. A finding cannot exit this gate as "unaddressed" — apply it or explicitly note it's out of scope, same as the checklist demands.

## Step 7 — Apply fixes and commit (after the dispatch reports)

1. **Capture the rejected-alternatives snapshot — before applying anything.** For each change you are about to touch, read its `design.md` rejected-alternatives / explicitly-rejected-decisions content and hold it for the rest of the gate. Step 7.3's check is worthless without it, and Step 7.2's fixes routinely edit `design.md` itself. Never `git show HEAD:<path>` — a change authored in this same batch may not be committed yet. **No snapshot captured ⇒ Step 7.3's check has not run**: report that, and never record it clean.
2. Apply every finding that blocks the merge (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`) as a direct `Edit`/`Write` fix to the relevant change's artifacts (routed by its `[<change-name>]` prefix from Step 5), and check B1 failures count as blocking. Append every other finding to the repo-root `TODO.md`, one line each; they are noted, not applied (Step 6's "apply it or explicitly note it's out of scope" is met by that listing).
3. **Check each applied remedy against the alternatives that change already rejected**, by the rule in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/review-sweeps.md` ("Applying a round's fixes"), using Step 7.1's snapshot. A change with no `design.md` is out of scope for the check. **A finding never leaves this gate because its first remedy was wrong:** this gate has no loop to catch a withdrawn remedy, so re-specify and apply it here, or record the finding as an out-of-scope deferral with the withdrawal reason in the batch report. The report says once that every remedy was orchestrator-specified and that this check is weaker than an independent reader.
4. Re-validate each touched change: `openspec validate <name> --strict`.
5. Commit all fixes as **one** follow-up commit. If no finding needed a fix, say so in the batch report and skip the commit:
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py --expect-branch docs/propose-<batch-slug>
   git add -- openspec/changes/
   git commit -m "docs(openspec): apply review fixes to <batch-slug> proposals"
   git push
   ```
   `openspec/changes/` is safe to path-scope broadly here specifically because this is the ONE point in the run where every change in the batch — and nothing else — is expected to be dirty; if `git status --porcelain` outside `openspec/changes/` is non-empty, name those paths explicitly instead of widening the add.
6. Run the push post-check (`references/phases.md`) before proceeding to Phase 5.

**Resume note:** if a commit matching `docs(openspec): apply review fixes to <batch-slug> proposals` already exists on this branch, or the batch report says no fixes were needed, review is done — skip straight to Phase 5.
