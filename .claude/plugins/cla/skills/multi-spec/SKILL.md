---
name: multi-spec
description: "Turn a shape-decision decisions file into a batch of OpenSpec change proposals, committed one change at a time, reviewed once as a batch, then opened as one PR. Proposals only, no implementation. Triggers: /cla:multi-spec, 'turn these decisions into changes', 'batch-propose the shaped decisions'."
argument-hint: "[decisions-file-path | (empty = most recent under cla.io/decisions/)]"
---

# /cla:multi-spec — decisions file → batch of committed OpenSpec proposals

> **Copilot CLI support: unsupported.** This workflow requires Claude Code's agent delegation and
> session-resumption guarantees.

Automates a manual precedent: one shape-decision output authored out into N full OpenSpec change proposals, reviewed once as a batch, opened as one PR. **Proposals only** — implementation is `/cla:spec-to-pr` (per-change) or `/cla:multi-pr` (the whole produced sequence), invoked separately afterward.

**Resolving `${CLAUDE_PLUGIN_ROOT}`.** A `references/` file opened with `Read` carries this
placeholder literally, and Bash does not expand it: an unset variable runs the command against
`/skills/...`. Replace it first with this skill's `Base directory` minus `/skills/<name>`, or with
the absolute path of any plugin file you have read, cut at `.../plugins/cla`.
If neither works, say so and stop. Detail: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/plugin-root.md`.

## Skill-level rules (hoisted — read first)

- **`<base-branch>` means this repo's default branch, resolved, never assumed, because the plugin runs in repos whose default branch it cannot know.** The rule: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/base-branch-resolution.md`.

- **Commit and push each change right after validating it, never batching commits to the end; this limits a crash's loss to one change.** One `git commit` and `git push` per change, before starting the next.
- **Never end a turn with nothing in flight, or the batch stops silently:** put status text and the next tool call in the same message, above all between one change's push post-check and the next change's dispatch. Full rule and the watchdog: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`.
- **Stage named paths** (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`): per Phase, the plan JSON, one `openspec/changes/<name>/`, or the whole `openspec/changes/` only in Phase 4's fixes commit.
- **Verify `git_state.py --expect-branch docs/propose-<batch-slug>` before every commit multi-spec makes** (the plan-persist commit, each per-change commit, the review-fixes commit). Any non-zero exit halts and asks the user in plain text (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question"), never special-cased as "probably fine", because the commit could land on the wrong branch or mid-operation. Resolving an exit-2 in-progress op: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md`. Working on a worktree the session is not in: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`, "Working on a worktree you are not in".
- **Verify every push reached the remote** with the push post-check in `references/phases.md` after each push.
- **Per-change authoring dispatches to `Agent(subagent_type: "claude", model:)` on the model the `multi-spec` authoring row of `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md` names, one call per change, awaited sequentially, never in parallel,** because sequential is what lets each change be committed before the next starts. Route every other dispatched agent per the same file.
- **This is a proposals-only skill.** It never invokes `Skill(cla:spec-to-pr)`, `Skill(cla:lite-pr)` or `Skill(cla:multi-pr)`, because implementing is a different unattended run with different risks; the final report points at them instead. The batch review gate (Phase 4) always runs before the PR opens (Phase 5), so the PR carries reviewed proposals.
- **The per-change loop needs no `TaskCreate`:** it is sequential and already tracks its own progress.
- **Run thin.** Keep raw material out of context with the delegation, I/O, batching and terse-output rules of `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`. Cost rules for dispatch, tests and debris: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`; the same rules reach other agents through the file in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-rules-file.md`.

## Input resolution

Parse `$ARGUMENTS`:

- **A path is given** → use it directly; halt and report if it doesn't exist.
- **Empty, `cla.io/decisions/*.md` has ≥1 file** → default to the most-recently-modified file there. Announce `Mode: file (<path>, most recent)`.
- **Empty, `cla.io/decisions/` missing or empty** → infer the topic from the conversation, then run (or emulate) `Skill(cla:shape-decision)` on it and let it WRITE a real decisions file **with the user's explicit confirmation, per that skill's own "Persisting the decision" step.** Never proceed to Phase 1 from transient conversation state — the durability guarantee only holds if there is a committed decisions file to resume from. Announce `Mode: inferred-then-shaped (<path written>)`.

Read the resolved decisions file in full before Phase 1.

## Phase 1 — Discover the change plan

Derive an ordered change plan (each change's `name`, decisions covered, one-line scope, `depends_on`) from the file's own Sequencing section, or by grouping judgment when no such section exists — do not default to one change per decision. Full mechanics + the sub-Opus escalate-up rule: `references/phases.md`. **Then sort each change before anything is authored:** a change that touches a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, "What is protected") or behaviour shipped to other repos is a `spec` change and gets a proposal; every other change is a `lite` item and gets **none**. A path the owner states for a change wins. Only `spec` changes enter Phases 2 to 5; if there are none, write no plan, branch or PR and go straight to the report. Print the plan, each change's path and its one-line Stakes reason before authoring starts; Phase 2 writes and commits it.

## Phase 2 — Batch branch preflight, then persist the plan

All N proposals (the `spec` changes only) land in **one** PR on **one** dedicated branch, `docs/propose-<batch-slug>` (not one branch per change). Full branch-slug derivation, preflight, and plan-persist-commit recipe: `references/phases.md`. Its first push sets the upstream (`-u`), as the branch is new; later pushes are bare.

## Phase 3 — Author each change, sequentially, committing as you go

For each change in the plan, in dependency order: resume-check it, dispatch the authoring agent, post-check the evidence regardless of what it reports, then **commit and push, before starting the next change** (hoisted rule). Resume check, dispatch prompt, post-check and commit recipe: `references/authoring-brief.md`.

## Phase 4 — Batch review gate

Once every change is authored, validated, and committed, run **one** review over the **whole batch**. The checklist's size gate grades each change, and the batch's summed claim count (`e`) is graded too: if any change is large, or the batch makes 25 or more claims in total, dispatch the three agents once over the batch (model per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`); otherwise, review inline. **A batch of exactly one change** goes straight to the single-change `review-change` checklist instead — there's no cross-change staleness class to catch. Apply every finding that blocks the merge ("Step 7 — Apply fixes and commit" in `references/review-gate.md` says which), re-validate, and commit the fixes as one follow-up commit **before Phase 5 opens the PR**. Full dispatch mechanics, agent prompts, and the fix-application/commit recipe: `references/review-gate.md`.

## Phase 5 — Open the PR

Opening a PR is not a deployment action. `multi-spec` never merges the PR it opens, pushes to `<base-branch>` or publishes, because those are the owner's calls. PR-create recipe and the pre-create resume check: `references/phases.md`.

## Report

Emit a terminal report: batch slug, decisions file, PR URL, the change list (name + one-line scope + dependency order), the review verdict per change, each change's open questions and any budget problem (so the owner sees them before merging), and — the load-bearing next step — **name the follow-on path for each change, with a one-line reason from the Stakes section of `cla.io/project-facts.md`**: every proposal written is a `/cla:spec-to-pr <name>` item (or `/cla:multi-pr` for the whole produced sequence), and each `lite` item is listed with its one-line scope, its decision ids and its one-line Stakes reason as a `/cla:lite-pr` item, with no proposal. A path the owner states always wins. If no change needed a proposal, the report is all there is: no PR was opened. `multi-spec` stopping here is deliberate, not a truncated run.


## Resume behavior

Every phase resumes from committed repo state, never from conversation memory or a log, because a log can go stale or be lost in the very incident this skill guards against; the plan file saves re-deriving the plan, and a change counts as authored only once its change directory is tracked. Re-invoking `/cla:multi-spec` on the same decisions file picks up through each phase's resume rule:

- Phase 1/2 — `references/plan-schema.md`'s "Resume read path" for the plan file, and `references/phases.md` Phase 2 for the branch preflight.
- Phase 3 — `references/authoring-brief.md`'s resume check.
- Phase 4/5 — the resume notes in `references/review-gate.md` (Step 7) and `references/phases.md` (Phase 5).

## References

- `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/checklist.md` — the single-change review workflow `references/review-gate.md` adapts to batch scope.
- `cla.io/overlays/multi-spec.md`, if present — rules specific to this skill in this repo; what an overlay may and may not change: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.
