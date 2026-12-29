# discover-and-gate — Phase 1 full mechanics (discover, sequence, pre-flight gate, chain-time estimate)

Phase 1's procedure: discover and order the changes, find the edges `depends_on` cannot express, ask the pre-flight gate, and estimate the chain's time.

## 1a. Discover and propose an order

List every non-archived directory under `openspec/changes/` that has at least one of `proposal.md`/`design.md`/`tasks.md` — a directory with none of the three isn't a real change yet:

```
ls openspec/changes
```

Then read each change's own `proposal.md`/`design.md`/`tasks.md` for what it says it depends on, and order the set so every change follows its prerequisites. A task-0 "Prerequisites" group, where present, lists them outright. Otherwise read for meaning, not signal words: the statement may sit in `design.md`'s "Context", name the prerequisite with no signal word, or mention another change only to contrast with it.

- A **dependency cycle** (A needs B needs A) is not yours to break: it goes into the Phase 1 gate as its own question, naming the changes on the cycle, not every change it blocks.
- A prerequisite outside the discovered set is not assumed merged. Look for an open PR of its branch ("Find a branch's pull request" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`; and, on a resume, the running notes). Could not check → a gate question too, naming why, because it may be open. An open unmerged PR for an archived change is invisible to discovery, and **the chain never merges a PR it did not open, because it has not reviewed or gated it**, so such a prerequisite is a gate question. Only a genuinely merged prerequisite is noted and not blocked on.
- **A `/cla:multi-spec` plan file's `depends_on` is a hint, never the dependency graph or the sole ordering source,** because it covers only its own batch (`multi-spec/references/plan-schema.md`).
- In explicit mode, use the given order, but check it against each change's stated dependencies and flag a contradiction to the user rather than reordering or proceeding silently.
- **Unmerged-dependency check: run it once before Phase 2; otherwise a missing cited section surfaces mid-run.** Grep the in-scope proposals for their load-bearing doc references (a `docs/plan/*.md` heading, a roadmap section, a "change #N" framing) and confirm each cited section exists on `<base-branch>` (`git show <base-branch>:<path> | grep <heading>`). A missing one usually means a docs commit stranded on a local branch: surface it now, in one line.

  **Do the same for every change a proposal names as a prerequisite.** Ask where its code lives: archived on `<base-branch>`, in scope for this run, or on an open PR (`gh pr diff <its number> --name-only` shows whether that PR carries code at all). Resolve an archive directory with the rule `spec-to-pr/scripts/probe_state.py`'s `_archived` implements, rather than restating it. A prerequisite whose code exists nowhere, and that no in-scope change writes first, is a **Phase 1 gate question**, not a note.

### Capability overlap — compute it before the gate

Two dependency-independent changes can still write the same capability spec. Every change in a `/cla:multi-spec` batch is authored against **one baseline** (live specs change only at archive time), and a `## MODIFIED Requirements` block replaces its requirement **wholesale**, so the later of two changes modifying one requirement silently reverts the earlier one's delta. Nothing in either change's artifacts shows it. Compute the matrix once:

```
ls openspec/changes/<name>/specs/          # per in-scope change → its capabilities
```

**A non-zero exit is a failed check, not an empty result,** because from the wrong cwd every call errors and would read as "no overlap". Report the denominator: *N in-scope changes scanned, M with a `specs/` directory, K distinct capabilities, J touched by more than one.*

**Every change carrying a `## MODIFIED Requirements` block is re-validated against the live spec as it is now:** `openspec validate <change> --strict`. Anything that reached the live spec after the delta was written (an archived change, a `/cla:lite-pr`, a hand edit) can make the block stale, and validate reports it. spec-to-pr's Review and its pre-archive check both run this validate, so nothing needs carrying forward.

## 1b. The pre-flight gate — ask everything now

**Ask everything in one plain-text message**, each question with its options, their effects and a recommended pick (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question"; the opening gate is the one place several questions go together). Some questions are *conditional*: they are asked only when the situation calls for a decision, not by default.

**The policy questions** (the explicit-autonomy override and bounded-window autonomy, below, apply the recommended default of each instead of asking):

1. **Merges.** The chain merges each PR before starting the next change that **needs it merged**: one that depends on its code, *or* one that follows a change which moved shared environment state (below), since a later change's Implement needs that code on `<base-branch>`, not on an open PR. Every other PR stays open for the user. State which changes will merge, each with its edge, and that every merge passes `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`'s pre-merge checks; ask: **merge as stated** (Recommended), or **stop** (the chain does not start). When no change needs merging, say so and drop this question.

   **The shared-state edge.** A change that moves **shared mutable environment state**
   later changes run against (a database migration, seeded shared fixture data, a
   provisioning step) **merges before the next one starts, whether or not anything
   depends on its code**, because the state has already moved for every later branch
   and only merging its source makes the tree consistent again. It is a fact about
   each change, determined in §1a from artifacts, not asked of the user. With no diff
   yet, read four sources:

   1. Files its `tasks.md` or proposal Impact section will ADD under a migrations
      directory, a seed/fixture script or a provisioning manifest.
   2. `tasks.md` steps that RUN a migrate/seed/provision command.
   3. Whether the development environment is shared across branches at all
      (`cla.io/project-facts.md`, "Infrastructure"); a per-branch one has no such edge,
      said once for the batch.
   4. Whether the repo has a guard comparing environment state against the working
      tree, which turns the edge into a failure (same section).

   **A NO carries its derivation, never the bare word** ("no migration entry in
   tasks.md, no migrate/seed step, dev environment per-branch"), because a bare "no" is
   an unshown exemption. Record each change's answer under `## Sequence` in the running
   notes (change, `depends_on`, moves-shared-state with its derivation) when "Record the chain-start commit once" (§1c)
   creates that file. **It is established under the explicit-autonomy override and the
   bounded-window mode too**, because it is a fact, not a preference a default could
   answer; the override's first output carries it.

   **When merging is unavailable.** A host runtime may refuse a merge command outright, apart from this plugin's `ask-destructive-git` hook (which `ALLOW_PR_MERGE=1` satisfies), even with a `gh` allowlist entry, and GitHub may refuse the merge itself with HTTP 403, as in a cloud session that may not merge. The first refusal is the answer for the run (`chain-merge.md`, "If the merge call fails"): a Tier A halt before any later change. If the user knows merges are blocked and some change needs merging, say at this gate that the chain cannot run as planned.
2. **No-unresolved-issues policy.** Recommended default, **blocking findings**: every blocking Revise finding (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`) is fixed before a change counts as done, a Deferred-Known-Issue triggers a fix round ("No-unresolved-issues enforcement" in `change-loop.md`), and Suggestion-level and non-blocking findings are **recorded in `TODO.md`, not fixed** (fixing each costs a review round for optional polish). Alternatives: (a) **full-severity**, Suggestions fixed too, for an exhaustive unattended finish; (b) `/cla:spec-to-pr`'s own triage (Deferred-Known-Issues allowed).
3. **`/cla:spec-to-pr` caps.** Confirm `--review-rounds`/`--pr-rounds`/`--test-rounds` for every invocation. **Default to `/cla:spec-to-pr`'s own (1/2/3), large changes included,** or a measured default `cla.io/overlays/multi-pr.md` records: a large change gets its review depth from the size gate's dispatch and Revise's risk sizing ("Review sizing by risk" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`), not from more rounds. `--pr-rounds 2` already runs round 2 after a protected-area fix; offer 3 (round 2's fixes reviewed too) without imposing it.
4. **Infra-unavailability policy** — only if a discovered change's tasks touch this repo's local-infra hard gate (`cla.io/project-facts.md`, "Dev / build / test commands"). Ask whether an unavailable local stack should **hard-block the chain** (Recommended, because silently skipping a coverage gate is worse than pausing) or **skip that gate for the affected change and note it**.

**The decision questions, in the same message, only when each is a decision.** A prerequisite the chain cannot supply (its code exists nowhere, or only on an open PR this chain did not open): name it and the in-scope changes that depend on it, and ask whether to **drop the blocked changes** and run the rest, or **stop the chain** and land the prerequisite first. A dependency cycle: ask how to sequence the changes on it, as its own question. With neither, show the proposed order as context only.

**Collect the run's own permissions in the same gate,** so that nothing in the run prompts after it. `required-permissions.json` covers only the plugin's generic needs: derive what this chain will run and is not yet allowed (the merge command's exact shape from `chain-merge.md` when a change needs merging, any infra start command below, utilities the delegate briefs use) and ask for those allow rules. **This applies under both autonomy modes too**, because they pre-answer policy, not the harness's permission prompts: one minimal plain-text question before Phase 2, skipped only when nothing is missing.

Do not proceed past this gate until every applicable question is answered; a reply that leaves one unanswered gets it asked again, and no default is taken silently.

**Explicit-autonomy override.** An invocation that states an autonomy directive ("operate autonomously", "don't ask, just run") pre-answers Phase 1b with each question's **recommended default** (merge as stated, blocking findings with Suggestions recorded, caps `1/2/3`, infra hard-block). State the applied defaults as the first output before Phase 2, so the user can override them. Its limits on merging: `chain-merge.md`, "The autonomy override and merging". **It does not extend to the prerequisite or cycle question**, because neither has a safe default: unbuildable code and an out-of-order chain both go undetected for hours unattended.

**Bounded-window autonomy.** The user answers the gate live, then says they will leave ("answer what you need now, then run to done"). Run the gate normally while they are there; from their departure, act as the explicit-autonomy override would, asking nothing outside the closed blocker list (`references/change-loop.md`, "Mid-chain blockers"), each of which is still surfaced, not guessed past. Say so at the boundary ("proceeding autonomously from here; stopping only on a closed-list blocker").

**Infra self-remediation, before asking or hard-blocking.** Start the local container engine yourself, then poll this repo's local-stack status command (`cla.io/project-facts.md`, "Infrastructure") every ~15–20 s for up to ~2–5 minutes. Ask, or enforce the hard-block, only if the stack is still unreachable.

## 1c. Upfront chain-time estimate

After the gate and before Phase 2's `TaskCreate`, report one wall-clock estimate for the whole chain; "Report progress" in `change-loop.md` compares each change against it.

1. **Predict each change's bucket** — `small`, `large-extend` or `large-new-capability` — from the reads 1a already did: `review-change/references/checklist.md`'s size-gate thresholds call small vs. large, and a proposal introducing a new capability, route, table or UI surface is `new-capability`. Say it is a prediction; Review may reclassify.
2. **Average prior per-change times by bucket** from this machine's `cla.io/retro/multi-pr-run-notes-*.md`, naming a bucket with zero or one sample as low confidence.
3. **Report the total as a range with its basis** (e.g. "~4–5h across 4 changes: 2 large-extend @ ~85min avg (4 priors), …"). Under ~3 prior records in all, call it a rough guess.
4. **Record each change's point estimate** in the per-run running-notes file (`cla.io/retro/multi-pr-run-notes-<date>.md`, where "Capture a real end timestamp" in `change-loop.md` writes actuals).
   - **Record the chain-start commit once, in the same file:** a line under `## Chain start` reading `<sha> — <change>, <change>, …`, where `<sha>` is `git rev-parse origin/<base-branch>` after the Bootstrap's pull and the names are every change in the confirmed order. Every later change's cites were written against it, and the cite recheck ("Recheck cites, after re-positioning HEAD, once per change" in `change-loop.md`) reads it. **First grep every `cla.io/retro/multi-pr-run-notes-*.md` for a `## Chain start` line naming every change in this run.** A change name can return in a later, unrelated chain, so one shared name is not enough. Found → this is a resume: reuse that `<sha>` and write no new line; when several lines qualify, use the one in the most recent notes file. The file holding that line is this run's notes file from then on, whatever date it carries: write every row there, not in a new dated file. A fresh commit would already hold the earlier merges, so every cite would read `ok`.
