---
name: multi-pr
description: "Chain several OpenSpec changes to PRs: order them, run /cla:spec-to-pr on each in turn, require every blocking review finding fixed before moving on, merge a PR only when a later change needs it, then clean up the repo. For long unattended runs. Started only by typing /cla:multi-pr."
argument-hint: "[change-name-1 change-name-2 ... | (empty = auto-discover every open change)]"
# Merges pull requests, so it must never self-trigger on a description match —
# only an explicit `/cla:multi-pr` starts it. Safe to set: nothing invokes this
# skill programmatically (it is a top-level entry point that CALLS
# `Skill(cla:spec-to-pr)`, which stays model-invocable), and `/cla:multi-spec`
# explicitly forbids invoking it. Also keeps this long description out of the
# always-loaded skill listing until the command is actually typed.
disable-model-invocation: true
---

# /cla:multi-pr — chain multiple OpenSpec changes to landed PRs

> **Copilot CLI support: unsupported.** This workflow requires nested skill invocation and
> unattended orchestration.

Orchestrates `/cla:spec-to-pr` across a **sequence** of OpenSpec changes: order them, run the full `/cla:spec-to-pr` workflow on each, leave nothing half-resolved, merge every change a later one needs before starting that later one, and end with a clean repo. The skill for "I'll be away for a few hours — take every open change to done."

**Resolving `${CLAUDE_PLUGIN_ROOT}`.** A `references/` file opened with `Read` carries this
placeholder literally, and Bash does not expand it: an unset variable runs the command against
`/skills/...`. Replace it first with this skill's `Base directory` minus `/skills/<name>`, or with
the absolute path of any plugin file you have read, cut at `.../plugins/cla`.
If neither works, say so and stop. Detail: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/plugin-root.md`.

**This skill does not reimplement `/cla:spec-to-pr`.** Every per-change step (propose, review, implement, test, ship, revise, archive) is `Skill(cla:spec-to-pr, args="<change-name> --unattended ...")`, whose Revise sizes its reviewers per "Review sizing by risk" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`. `multi-pr` owns **sequencing**, **the upfront confirmation gate**, **the no-unresolved-issues escalation**, and **inter-change merging + final cleanup**.

## Skill-level rules (hoisted — read first)

- **`<base-branch>` means THIS repo's default branch, resolved — never assumed**, per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/base-branch-resolution.md`.
- **Get every blocking question answered before the chain starts** (Phase 1's gate), because a question three changes in stalls an unattended run. Then run start to finish with no "ready to continue?" pauses.
- **Never end a turn with nothing in flight, or the chain stops silently:** put status text and the next tool call in the same message. After the Phase 1b gate a question to the user is only an item of the closed list in `references/change-loop.md`, "Mid-chain blockers"; everything else becomes a labelled GitHub issue and the chain continues. Full rule and the watchdog: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`. The one exception to filing an issue: an open rejected remedy, which is held for the final report ("Record the head, then read the Handoff report" in `references/change-loop.md`).
- **"No unresolved blocking issue" is the default policy, stricter than `/cla:spec-to-pr`'s own** (which accepts a Deferred-Known-Issue as done), because no one returns mid-run to triage a leftover list. A deferred blocking finding (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`) is fixed unless the user's Phase 1 answer picks spec-to-pr's own triage; Suggestions are recorded in `TODO.md`, and fixed only under the **full-severity** policy.
- **Stage named paths** in every git command `multi-pr` itself runs, as `/cla:spec-to-pr` does (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`).
- **No force or history-rewriting git mid-chain** (`git branch -D`, `git push --force`, `git reset --hard`), because `ask-destructive-git.py` prompts on each and an unattended prompt stalls the chain until a human returns. Never set `ALLOW_DESTRUCTIVE_GIT=1` to get past it either, because it works only from the environment, so it holds for the whole session, and it disarms every destructive-git check (force-push, `reset --hard`, `branch -D`), not just the one in the way. Branches a plain `-d` refuses go into the final report as one `git branch -D …` line for the user (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md`, "Confirm no chain worktree is left").
- **Verify `git_state` before every commit `multi-pr` itself makes** (a fix in "No-unresolved-issues enforcement" of `references/change-loop.md`, a small follow-up PR): `python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py [--expect-branch <name>]`. A non-zero exit means the repo state is unknown, so halt and surface it, never special-cased. Resolving an exit-2 in-progress op: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md`. Working on a worktree the session is not in: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`, "Working on a worktree you are not in".
- **A structural failure in one change's run halts the chain; a content finding is fixed and the chain goes on.** Full split: `references/change-loop.md`, "Record the head, then read the Handoff report".
- **Merge only what the Phase 1 gate authorized, and only a change confirmed done that a later change needs merged; independents stay open.** Merging is hard to reverse and `/cla:spec-to-pr` never does it in a chain (never pass it `--merge`, because with `--unattended` that stops the run), so this is the one layer authorized to. **"Needs it merged" is two edges:** `depends_on`, and having moved **shared mutable environment state** (a migration on a shared database, seeded fixture data, a provisioning step), since that state has already moved for every later branch. Phase 1 records both under `## Sequence` (`references/discover-and-gate.md` §1b); read that, not `depends_on` alone. **Every merge passes the pre-merge checks in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`** (shared with `/cla:multi-lite`), so a head the change's review and full gate did not cover is never merged.
- **If another live session is working in the primary clone, pivot to a dedicated worktree,** because nothing blocks a contended commit and the contention shows up only as confusing git state. Follow `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`, "Bootstrap", and continue the chain from inside that worktree.
- **Run thin.** Delegate bulk raw-material handling so only conclusions return; read slices, not whole files; batch independent tool calls (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`). Cost rules for dispatch, tests and debris: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`; the same rules reach other agents through the file in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-rules-file.md`.

## Mode / argument parsing

Bind the invocation argument once: **`<arg>` = `$ARGUMENTS`**.
Every rule below reads `<arg>`.

- **`<arg>` empty** → auto-discover mode. Every open change under `openspec/changes/` (excluding `archive/`) is in scope.
- **`<arg>` names one or more changes** → explicit mode. Only the named changes are in scope, in the order given (skip the sequencing step's auto-ordering — the user already ordered them). Still run the Phase 1 gate; still validate each name before starting (fail fast on a typo rather than discovering it mid-chain): a real, not-yet-archived change directory passes, and any other name is rejected.

Announce the mode and the resolved change list as the first line of output, e.g. `Mode: auto-discover (3 changes found)` or `Mode: explicit (2 changes given)`.

## Phase 0: Bootstrap + working-tree precheck

Run the shared bootstrap exactly once before the chain starts, not once per change: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`, "Bootstrap" — the permissions check (the *only* halt-and-ask outside Phase 1), `git_state.py`, and a clean, current `<base-branch>`. A branch with local commits unrelated to any in-scope change (`git log <base-branch>..HEAD --oneline`) is outside this run: never merge, rebase or push it as part of the chain. Untracked in-scope change directories under `openspec/changes/` survive the checkout to `<base-branch>`; a `git status --porcelain` after it confirms they are still present.

Then, from the repo root, `git check-ignore -q --no-index cla.io/retro/multi-pr-run-notes-x.md`. Non-zero → stop: "run /cla:cla-setup first (run notes would be visible to git)". Any ignore source counts here: this run only needs git to ignore the notes on this machine, while `/cla:cla-setup` checks for the repo's own `.gitignore` line.

## Phase 1: Discover + sequence + pre-flight gate

**Read `references/discover-and-gate.md` first**: discovery and ordering, the two edges `depends_on` cannot express, the gate's questions, the autonomy modes and the chain-time estimate. Two rules hold even if it is not reloaded:

- **Ask everything upfront, in ONE plain-text message, then run continuous.** It lists the gate's questions together, each with its options, their effects and a recommended pick (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question").
- **A dependency cycle and a prerequisite the chain cannot supply are never guessed past, under any autonomy mode,** because guessing ships changes out of order or builds on code nobody wrote: each is its own question before Phase 2.

## Phase 2: Task tracking

Use `TaskCreate` once at the start to lay down the chain: one task per change (`"<name>: spec-to-pr + land"`) plus a final `"Final cleanup pass"` task. A multi-hour chain is the cross-session sub-work spec-to-pr's `TaskCreate` rule allows it for. Mark a change's task `in_progress` when its `/cla:spec-to-pr` invocation starts and `completed` only once it is merged, or, when nothing later needs it merged, once it is archived with its PR open.

The running notes hold one row per change under `## Changes`, `change | branch | pr_number | head_sha | status | merge_commit | notes`, filled in as the chain runs. **This chain's notes file is the one holding its `## Chain start` line** (`references/discover-and-gate.md`, "Record the chain-start commit once"). A resume on a later date reuses that file, whatever date it carries, and writes every row there; a change keeps one row. Every `chain_check.py` call passes that one file, never a glob: an older, unrelated chain can hold a row for the same change name, and its merged PR would read as this change's. `status` moves `running` → `pr-open` ("Record the head, then read the Handoff report" in `references/change-loop.md`) → `enforced` ("Validate the live spec set" passed) → `merged` ("Merge (only a change a later change needs merged)"), or ends as `open — <reason>` or `halted — <reason>`. A resume merges only from `enforced`. `notes` holds what `chain-merge.md` records beside a status (`gate skipped: …`, `base not updated`, `branch not deleted: …`, `branch kept: …`, `queued: …`), which the final report lists.

## Phase 3: Per-change loop

**Read `references/change-loop.md` first**: the per-change procedure, the merge step and resume. Three rules hold even if it is not reloaded:

- **Tier A (structural failure) halts the chain; Tier B (content findings) is fixed in place.** Ship never opening a PR, Archive not reaching the PR, an unresolved `git_state` fault and a `Stopped:` line other than `scope` or `investigation-first` in the report are Tier A (each `/cla:spec-to-pr` call passes `--unattended`; its "Interface" names the lines). So are a live spec set left failing `openspec validate --specs` ("Validate the live spec set" in `references/change-loop.md`, checked before the merge) and a needed merge that could not happen.
- **An obligation one change creates for a later one is RECORDED in the running notes (`## Carried obligations`, "Record the obligations this change creates" in `references/change-loop.md`) and CARRIED into the next `Skill(cla:spec-to-pr, …)` call as `--inherits` ("Inherited-obligation clause" in `references/change-loop.md`): a carry list not fed into the dependent's own Review is indistinguishable from never having written it.**
- **A later change's `path:line` cites are rechecked once before it runs** ("Recheck cites, after re-positioning HEAD, once per change" in `references/change-loop.md`, `scripts/check_cite_drift.py` against the `## Chain start` commit). Never run the recheck twice on one change: its fixes would move again.

## Phase 4: Final cleanup pass

**Read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md` first.** It re-runs the repo's full gate at the chain level, because a later merge can interact with an earlier one in ways no single change's Test phase sees. **Phase 4 makes no commit**, since "Plain-delete the merged leftover branches" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md` can leave a detached HEAD; a follow-up commit there needs a named branch first.

## Resume behavior

A fresh session always re-asks the Phase 1 gate, because the user's earlier gate answers, merge authorization included, covered only the earlier run. Re-invoking `/cla:multi-pr` after an interruption picks up where it stopped: `references/change-loop.md`, "Resume behavior".

## What this skill deliberately does not do

- Does not keep a chain-level ledger or build a `multi-pr-retro` analyzer. Chain-level learnings go through `/cla:codify-learnings` and the per-run running notes; per-change retrospectives stay `/cla:spec-to-pr-retro`'s job, over `spec-to-pr-runs.jsonl`.
- Does not treat the Phase 1 gate's merge authorization as standing: it covers this one run.

## References

- `references/discover-and-gate.md` (Phase 1), `references/change-loop.md` (Phase 3 and resume), `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md` (Phase 4).
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` — the merge mechanics shared with `multi-lite` (Phase 0, and "Merge (only a change a later change needs merged)" in `references/change-loop.md`); `${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py` runs its head and PR-state checks.
- `${CLAUDE_PLUGIN_ROOT}/skills/multi-pr/scripts/check_cite_drift.py` — the once-per-change cite recheck and its `--list` confirmation ("Recheck cites, after re-positioning HEAD, once per change" and "Confirm each handed-on cite is gone from the change" in `references/change-loop.md`).
- `cla.io/overlays/multi-pr.md`, if present — rules specific to this skill in this repo; what an overlay may change: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.
