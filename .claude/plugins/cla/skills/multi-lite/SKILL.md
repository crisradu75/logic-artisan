---
name: multi-lite
description: "Chain several /cla:lite-pr runs extracted from a decisions doc: one plan confirmation up front, then each candidate in dependency order, merged per the confirmed policy, and a failed one quarantined with its dependents. For long unattended runs. Started only by typing /cla:multi-lite."
argument-hint: "[decision-shaped-doc-path | (empty = most recent under cla.io/decisions/)]"
# Opens and merges pull requests unattended, so it must never self-trigger on a
# description match — only an explicit `/cla:multi-lite` starts it. Safe to set:
# this is a top-level entry point that CALLS `Skill(cla:lite-pr)` (which stays
# model-invocable); nothing invokes multi-lite itself. Also keeps this long
# description out of the always-loaded skill listing until the command is typed.
disable-model-invocation: true
---

# /cla:multi-lite — chain multiple lite-pr runs from one decision-shaped doc

> **Copilot CLI support: unsupported.** This workflow requires nested skill invocation and
> unattended orchestration.

Orchestrates `/cla:lite-pr` across a **sequence** of lite candidates (changes that touch no protected area or behaviour shipped to other repos) extracted from one decision-shaped markdown doc: extract them, order them, confirm that plan once, run `/cla:lite-pr` on each, and keep going unattended, serializing only real dependencies and quarantining a failure without abandoning the independents. It is the `lite-pr` analogue of `/cla:multi-pr`, which chains `/cla:spec-to-pr`. A change that touches a protected area belongs on `spec-to-pr`; `multi-lite` flags it out of scope.

**Resolving `${CLAUDE_PLUGIN_ROOT}`.** A `references/` file opened with `Read` carries this
placeholder literally, and Bash does not expand it: an unset variable runs the command against
`/skills/...`. Replace it first with this skill's `Base directory` minus `/skills/<name>`, or with
the absolute path of any plugin file you have read, cut at `.../plugins/cla`.
If neither works, say so and stop. Detail: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/plugin-root.md`.

**Each candidate's Explore/Plan/Implement/Test/Ship/Review is `/cla:lite-pr`'s job**, invoked as `Skill(cla:lite-pr, args="--unattended <one-line description>")`; its Review sizes the reviewers per "Review sizing by risk" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`. `multi-lite` owns four things on top: **candidate extraction**, **sequencing + the upfront confirmation gate**, **policy-driven merging**, and **failure quarantine + the final report**. Extraction and ordering are reasoning over prose, done inline with no script.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Skill-level rules (hoisted — read first)

- **`<base-branch>` means this repo's default branch, resolved, never assumed, because the plugin runs in repos whose default branch it cannot know.** The rule: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/base-branch-resolution.md`.

- **This is a long unattended run, so confirm the plan before the chain starts, never mid-chain.** Extract, sequence and confirm the candidate list in Phase 1; then run start to finish with no pause between candidates. Every `/cla:lite-pr` run gets `--unattended`, so its asks settle as its "Interface" says: its duplicate wait becomes a note in the pull request body, and its known-failing-test ask becomes a halt. Its `git_state.py` halt in Ship halts the whole run, because the primary clone's git state is every later candidate's base (`references/candidate-loop.md`, "Classify the outcome").
- **Never end a turn with nothing in flight, or the chain stops silently:** put status text and the next tool call in the same message. A failed candidate is quarantined and the chain continues. Full rule and the watchdog: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`.
- **Run from the primary clone on `<base-branch>`.** The chain syncs between candidates with `git checkout <base-branch>` then `git pull` (two separate commands), which a worktree start would break. The reactive worktree pivot for a contended primary clone is in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`, "Bootstrap"; after a pivot, base each candidate off `origin/<base-branch>` rather than checking out `<base-branch>`.
- **Stage named paths** in every git command `multi-lite` itself runs (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`).
- **Verify `git_state` before every commit `multi-lite` itself makes, and verify each push landed.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py [--expect-branch <name>]` before the enforcement-round commit ("Enforce `/cla:lite-pr`'s deferred review findings" in `references/candidate-loop.md`); a non-zero exit halts and surfaces, because a commit on an unchecked git state could land on the wrong branch. After a push, run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" pushed --branch <branch>`; any exit but 0 is `push not verified`. Each `/cla:lite-pr` run checks its own. Working on a worktree the session is not in: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`, "Working on a worktree you are not in".
- **Merging is hard to reverse and acts on shared state**, and `/cla:lite-pr` never does it in a chain: its `--merge` flag is for a run someone is watching, so never pass it here, because it would stop the run (`Stopped: flags`). `multi-lite` merges only under the merge policy confirmed at the Phase 1 gate, an authorization scoped to this one run, not a standing permission. Two policies exist, and every file in this skill uses exactly these names:
  - **`merge-each-clean`** (the recommended default at the gate) — merge every candidate that passes the clean check of "Merge per the confirmed policy" in `references/candidate-loop.md`, dependency or not, as soon as it passes. Each later candidate then branches off a base that already holds every earlier merge, so its own Test phase runs on the combined tree, and the run ends with open PRs only for candidates that could not be merged, each carrying its reason.
  - **`merge-dependencies-only`** — merge only a candidate a later candidate needs merged; every other PR is left open for the user. A candidate needs merging when a later one `depends_on` it, **or** when it moves shared environment state (a migration, seeded fixture data, a provisioning step), since that state has already moved for every later branch. Phase 1a routes out every item the doc says moves shared state, and shows its derivation for each admitted candidate. An implementation can still add a migration or seed nobody predicted, so "Should this candidate merge?" in `references/candidate-loop.md` also checks each PR's changed files for one and merges it as a merge-before-next edge.
  - **The explicit-autonomy override applies only a policy the invocation names.** Naming none means `merge-dependencies-only`, because an override that silently widened merging would turn a pre-confirmed plan into an authorization nobody gave.
  - **Every merge, under either policy, passes the pre-merge checks in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` first** (shared with `/cla:multi-pr`). They include the full Test gate on the exact head being merged, because `/cla:lite-pr` commits its review fixes after its own Test phase, except for a PR whose diff against the freshly fetched base changes no source, which skips the gate (the path list of "The full Test gate is green on `head_sha`" in `chain-merge.md`). A gate with no test commands to run blocks the merge; it is never a pass. A merge counts only once GitHub reports it `MERGED` and the local base contains it. A merge the host or GitHub refuses (HTTP 403) stops all further merging for the run.
- **A failure quarantines its own dependency subtree, not the whole chain** (unlike `/cla:multi-pr`'s whole-chain halt), so one failure does not stop the independents. A candidate fails by `/cla:lite-pr`'s Test-phase halt (it never opened a PR), by a run that ends with no PR and no `Stopped:` line (`no pull request opened`), by its `git_state.py` halt in Ship (which also halts the whole run, below), by an unresolved **blocking review finding** (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`) that survives the enforcement round, or by a **merge that could not happen** for a candidate that must merge before a later one (a pre-merge check failed, or the merge was refused). An unmerged candidate that moves shared environment state quarantines every later candidate; only a corrupt or unresolvable git state halts the whole run. The mechanics are in "Ensure the right base", "Classify the outcome", "Enforce `/cla:lite-pr`'s deferred review findings" and "Merge per the confirmed policy" in `references/candidate-loop.md`.
- **`multi-lite` runs no review pass of its own; it enforces `/cla:lite-pr`'s.** `/cla:lite-pr` opens the PR even when it defers blocking findings. "Enforce `/cla:lite-pr`'s deferred review findings" in `references/candidate-loop.md` runs **one additional enforcement round on exactly the findings it deferred** (not a re-run of `lite-pr`'s spent fix rounds, and not a loop). **Never merge a candidate carrying an unresolved blocking finding**, because the merge would ship a defect the review named; that candidate is quarantined or left open with a flag ("Enforce `/cla:lite-pr`'s deferred review findings" in `references/candidate-loop.md`).
- **The run-notes ledger (`cla.io/retro/multi-lite-run-notes-<date>.md`) is the identity source for every resume and merge.** Branch, PR and head are recorded the moment `/cla:lite-pr` opens a PR, then the deferred findings and the `review` outcome ("Capture the real identifiers" and "Enforce `/cla:lite-pr`'s deferred review findings" in `references/candidate-loop.md`). **Resume never infers clean:** a candidate with no recorded findings resumes as `unresolved`. **Resume never merges a moved head either:** commits pushed after `head_sha` were not tested or reviewed by this run, so that PR is left open. The ledger is local, gitignored working state that nothing commits. Without it (another machine, or the file deleted) resume falls back to GitHub state, and a PR found there has no `head_sha`, so it is left open as `head unverifiable (ledger lost)`, never merged. Mechanics: `references/candidate-loop.md`, "Resume check".
- **Run thin.** Keep raw material out of context with the delegation, I/O, batching and terse-output rules of `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`. Cost rules for dispatch, tests and debris: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`; the same rules reach other agents through the file in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-rules-file.md`.

## Input resolution

Parse `$ARGUMENTS`:

- **A path is given** → use it directly; halt and report if it doesn't exist.
- **Empty, `cla.io/decisions/*.md` has ≥1 file** → default to the most-recently-modified one there (mtime is a convenience default, not exact). Announce `Mode: file (<path>, most recent)`.
- **Empty, `cla.io/decisions/` missing or empty** → infer the topic from conversation context and ask once whether to shape it first (`Skill(cla:shape-decision)`) or point at an existing doc — don't guess a candidate list from transient conversation state.

**Input contract.** Any markdown doc with a numbered-decision / candidate-list shape and `/cla:lite-pr`-flavored "next step" cues is valid — not just `/cla:shape-decision` output; a `/cla:feedback`-style consolidated doc shaped the same way works too. Read the resolved doc in full before Phase 1.

## Phase 0 — Bootstrap + working-tree precheck

**Read `references/bootstrap-and-tracking.md` first.** Run the shared bootstrap in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` (permissions, `git_state.py`, a clean, current `<base-branch>`) and this skill's run-notes ignore check, and resolve any non-zero exit before Phase 1: a dirty or mid-operation tree poisons every later candidate.

## Phase 1 — Extract candidates, sequence, and confirm (the one gate)

**Read `references/candidate-extraction.md` first.** (1a) Pull every lite candidate out of the doc as `{id, one-line description, depends_on}`, routing every other item to an out-of-scope list; (1b) order by `depends_on`, document order as tiebreak, one PR per candidate; (1c) confirm the plan and the merge policy (`merge-each-clean` recommended, or `merge-dependencies-only`) once, in one plain-text message, before any `/cla:lite-pr` runs. This is the run's only planned stop, pre-confirmed only under an explicit-autonomy override; a whole-run halt on git state ("Ensure the right base" and "Classify the outcome" in `references/candidate-loop.md`) is the other.

## Phase 2 — Task tracking + the run-notes ledger

**Read `references/bootstrap-and-tracking.md`** for the `TaskCreate` setup and the run-notes file.

## Phase 3 — Per-candidate loop

**Read `references/candidate-loop.md` first** for the 8 steps per candidate, run in order for every candidate that is not quarantined. Resuming after an interruption is its "Resume check" (`references/candidate-loop.md`).

## Phase 4 — Final report

**Read `references/phase4-and-log.md` first** for the report's sections, and emit it once every candidate has been run, merged or left open per the confirmed policy, quarantined, or skipped.

## References

- `${CLAUDE_PLUGIN_ROOT}/skills/lite-pr/SKILL.md` — the single-candidate workflow this skill chains; its Test-phase halt and Review scope define what "failed" means in Phase 3.
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` — the merge mechanics shared with `multi-pr`: bootstrap, the autonomy override's limits on merging, recording the head, the pre-merge checks, the merge command and its confirmation, deleting the merged branch, a refused merge, and a fix after a merge.
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py` — the head, PR-state and dependency checks of "Resume check", "Ensure the right base", "Enforce `/cla:lite-pr`'s deferred review findings" and "Merge per the confirmed policy" in `references/candidate-loop.md`, run as `chain-merge.md` says.
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md` — the full turn-liveness rule behind the turn-liveness bullet above.
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/required-permissions.json` — the pattern set the Phase 0 permissions check compares against.
