---
name: spec-to-pr
description: "The full path, for a change that touches a protected area or behaviour shipped to other repos (otherwise lite-pr is the default): drive one OpenSpec change end-to-end, from idea, change name or /opsx:explore result, to an opened, archived PR with review fixes applied. No merge unless asked with --merge, no deploy. Triggers: /cla:spec-to-pr, 'take this OpenSpec change to a PR', 'spec-to-pr the X feature'."
argument-hint: "[change-name | description | (empty)]"
---

# /cla:spec-to-pr — full-workflow orchestrator

> **Copilot CLI support: unsupported.** This workflow requires Claude Code's agent delegation and
> nested skill invocation.

Drives one OpenSpec change from a description, a change name or an `/opsx:explore` result to an opened, archived PR with its review fixes applied. Order: Precheck → Propose → Review → Implement → Test → Ship → Revise → Archive → Handoff (`references/workflow-diagram.md`).

**Each phase that names a reference reads it first; its stub here carries only the rules that gate correctness.** Why a rule exists is in `references/design-tradeoffs.md` and this repo's `cla.io/lessons-learned/`. Read those only when revising the skill; a run does not need them.

**Resolving `${CLAUDE_PLUGIN_ROOT}`.** A `references/` file opened with `Read` carries this
placeholder literally, and Bash does not expand it: an unset variable runs the command against
`/skills/...`. Replace it first with this skill's `Base directory` minus `/skills/<name>`, or with
the absolute path of any plugin file you have read, cut at `.../plugins/cla`.
If neither works, say so and stop. Detail: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/plugin-root.md`.

## Placeholders

- **`<arg>`** = `$ARGUMENTS` with the flags in "Flags" (each with its value) taken off its start and its end, bound once: the run of flags before the change name or description and the run after it. A flag at the very start or end of the text counts as a flag, even when the description was meant to end with that word (`add a --dry-run` turns on a dry run). A flag name inside a description (`add a --dry-run option`) stays part of the description and turns nothing on, and the Mode line names it (see "Mode detection"). Every rule refers to `<arg>`, not the raw token, which would be pasted in at each mention.
- **`<base-branch>`** — THIS repo's default branch, resolved once at the start of the run, never assumed: `git symbolic-ref --quiet refs/remotes/origin/HEAD` (the segment after the last `/`); if that is unset, whichever of `main` / `master` exists. Substitute it before running any command that names it.
- **`<branch>`** — the feature branch this run creates and looks up, from `branch_name(<change-name>, <repo root>)` in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/_git_common.py`: the change name after a prefix, which is the `CLA_BRANCH_PREFIX` env var, else `cla.io/overlays/branch-prefix.local.md`, else `feature/`. `probe_state._resolve_branch` falls back to the one local branch whose final segment is the change name, says which it adopted, and refuses to guess when several match (`references/branch-and-pr-base.md`). Never spell `feature/<change-name>`. A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.
- **`<pr-base>`** — the branch this change is cut from and its PR opened against. Default `<base-branch>`, identical to it everywhere when no flag is passed. **`--pr-base <branch>`** (a stacked PR, built on a still-open parent) overrides it; then **read `references/branch-and-pr-base.md` before any phase**: it holds the rule for reading `<pr-base>` wherever a phase would use `<base-branch>`, and the stacked-child resume recount. Two points stay here. The `--base` of Ship's `ship_check.py preflight` call is always the literal default branch, and the parent goes in its `--pr-base`. Opening the PR always names `<pr-base>` as its base, and Handoff never prints a bare merge command for a stacked child.

**`<inherits>`** — obligations this change INHERITS from a change that shipped ahead of it in a chain: a stored field, column, response key or required behaviour an earlier change added *for this one to consume*, whose justification therefore lives nowhere in this change's own artifacts. Default: empty, and then nothing below changes. **`--inherits '<token> — <the failure if it is dropped>; <token> — <failure>'`** sets it, one `;`-separated entry per obligation. A chaining caller passes it, built from what the prerequisite ACTUALLY became (the fields its own Review and fix rounds added), not from the batch as proposed. `<token>` is the literal string Review greps for, spelled as it appears in code. `;` separates entries, so it **may not appear in the failure half** — rewrite the sentence rather than escape it, or one entry silently becomes two. The flag creates one rule: **Review answers for every entry, by name, ahead of anything else it reports.** The procedure, the report section and the verdict effect live in the checklist's "Step 2b: Inherited obligations"; this file only passes the entries in. **The flag is not resumable-past** — see "Resume / dry-run".

## Skill-level rules (hoisted — read first)

These rules apply across every phase.

- **Skip `TaskCreate` for phases and for walking `tasks.md`:** the checkboxes are the task list, so ignore the harness's `TaskCreate` nudges during this skill. Use it only for parallel, externally gated or cross-session sub-work.
- **Stage named paths only** (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md` says why): Ship — the change dir plus each source path the change touched; Archive — the change dir, its dated archive dir and one `openspec/specs/<cap>/` per capability the change modifies, never `openspec/`, then a two-sided `git diff --name-only --cached` scope check; Handoff — `TODO.md` and `cla.io/retro/spec-to-pr-runs.jsonl`.
- **Verify `git_state` before every commit-creating Bash call.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py [--expect-branch <name>]` at startup AND before each commit in Ship, Revise, Archive and Handoff. Working on a worktree the session is not in: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`, "Working on a worktree you are not in". **Exit codes:** 0 = proceed. **Any non-zero exit means the repo state is unknown, so halt and ask the user in plain text** (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question"), or under `--unattended` halt with `Stopped: git state — exit <n>`; exit 1 is fail-closed (`.git` unresolved, a malformed worktree marker, `git rev-parse` failed), not "probably fine". 2 = in-progress op (cherry-pick / merge / rebase / revert / bisect); 3 = wrong branch. `git status --porcelain` alone does not replace it, because an external cherry-pick on another branch is invisible to it.
- **Conflict resolution: show before applying.** In a rebase, `--theirs` is the commits being rebased. Name which side is which from the operation's table, never from intuition, read the markers, then resolve (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md`).
- **Route every dispatched agent per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`**: every `Agent(...)` passes an explicit `model:`, and Revise round 1 dispatches its reviewers in parallel, one message with one `Agent` call per reviewer; a `Workflow` fan-out only when the user has opted into workflows. On a **sub-Opus session**, escalate two inline moments to an `opus` `Agent`: Propose authoring (description / explore-result modes) and a Review verdict of RETHINK or of FIX FIRST with a Critical finding. Inline work is not routable.
- **No `Skill()` hops** to `pr-review-toolkit:review-pr` or `openspec-archive-change`, nor to a skill that commits and opens the PR for you: dispatch the agents, run git/gh, and run `openspec archive --yes` yourself. Implement's `Skill(openspec-apply-change)` is the exception.
- **Run thin** (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`): delegate bulk diffs, wide file sets and verbose output to a sub-agent so only conclusions return; read slices, `head`/`tail` long output, batch independent tool calls.
- **While your own Implement or fix delegate is live, run no repository-state command and no test suite in that checkout** — no `checkout`/`switch`/`commit`/`push`/`branch`/`stash`, no verify run, no killing build processes. A `git checkout` mid-suite manufactures failures that read as a real regression, and a delegate reporting interference is reporting you.
- **Bash:** no compound commands (`cd && cmd`), no heredoc subshells, no inline PR body, no long `git add` lists; use `-F body=@<file>`, single-line `-m`, absolute paths (`bash-discipline.md`).
- **Continue on everything except the halts named in "Autonomy gate".** A failed sub-step becomes a `warn` phase and a Handoff Issue, not a halt: the report is the safety net.
- **GitHub goes through `gh api`,** as `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md` gives each step, because a cloud session refuses the other commands. A lookup that failed is "could not check", never "no pull request", because acting on that would open a second one.
- **Development only: do not run `gh pr merge`, a merge through `gh api` (a `PUT` to `pulls/<n>/merge`, `pulls/<n>/merge-async` or `pulls/<n>/ccr/auto_merge`, or a GraphQL merge), `git push origin <base-branch>`, `npm publish`, `pip upload`, `docker push` or `gh release create`, because merging and publishing are the user's call, outside this skill** (the one exception is `--merge`: after Handoff's last push, the merge call `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/single-merge.md` gives, and no other; where this plugin's `pre-push` git hook is installed, it also refuses a direct push to the default branch). `openspec archive` is in scope: Archive commits it to the same PR, so it merges with the change.

## Flags

| Flag | Effect |
|---|---|
| `--review-rounds N` | Review — the change's **artifacts**, before Implement. Default 1. |
| `--test-rounds N` | Test fix rounds. Default 3. |
| `--pr-rounds N` | Revise — the **code** on the open PR, after Ship. Default 2; round 2 runs only after round 1 applied a fix that touches a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`); `1` opts out; `0` skips Revise. A re-entry for still-open findings also runs. |
| `--skip-review` | Skips Revise, as does the user saying "no review". |
| `--gate-on-push`, `--interactive` | Pause before push and PR open ("Autonomy gate"). |
| `--pr-base <branch>`, `--inherits '<entries>'` | See "Placeholders". |
| `--test-cmd "<cmd>"` | Test runs this literal command instead of discovery. |
| `--narrow`, `--check-permissions` | See "Bootstrap permissions". |
| `--no-tree-check` | Skips the working-tree precheck. |
| `--unattended` | Nobody is there to answer: no question is asked and the run never waits ("Interface"). Without it the run is attended. |
| `--merge` | After Handoff's last push, and only when every phase ended clean: run the full gate on the final commit, squash-merge the PR once the user confirms the merge prompt, and delete its branch on GitHub (Handoff, last bullet). A skipped Revise or a `--pr-base` child is left open. Without it the run ends with an open PR. |
| `--dry-run` | See "Resume / dry-run". |

**The two review flags read backwards from their names, so state the phase, not the flag.** `--review-rounds 0` skips reviewing the change *before* it is built; `--pr-rounds 0` skips reviewing the code *after*. A cap exhausted with findings unresolved marks the phase `warn`, carries them to the Handoff Issues section and continues to the next phase.

## Interface

What a calling skill passes and reads. A caller relies on this section only, never on the phases
below; this skill names no caller's internals either.

- **Arguments:** a change name, a description, or nothing ("Mode detection"), with any flag in
  "Flags" before or after it, never inside a description (`<arg>` in "Placeholders").
- **Mode:** attended unless `--unattended` is passed. With it, every point where this skill would
  ask settles as below, and the run never waits for an answer:
  - **Ends the run there**, with a line `Stopped: <point> — <reason>` at the top of the report,
    followed by the sections of the phases that ran; a caller matches any report line that starts
    with `Stopped:`. The points: an empty argument that settles on no change
    (`change`), a resume check that exits non-zero (`resume check`), a missing permission (`permissions`), a
    non-zero `git_state.py` exit (`git state`), the working-tree precheck ask (`working tree`), an
    investigation-first change (`investigation-first`), either of Archive's two halts (`archive`,
    naming the `✗ spec/<cap>` line or the stray path), and `--gate-on-push` or `--interactive`
    given with `--unattended` (`flags`, before Propose). `--merge` with it stops the same way,
    before any phase, because nobody is there to answer the merge prompt and a chain does its own merging.
  - **The scope-split ask:** a change that can still be built as written runs at full scope, and
    each finding the ask would have raised becomes one `Scope finding: <finding>` line in the
    report's Issues; a change that cannot be built as written ends before Implement with
    `Stopped: scope — <why>`.
  - A user interrupt still halts.
- **Report fields** (the Handoff report, `references/handoff.md` §1; keep their spelling, since a
  caller matches it): the PR URL and branch; the Test row's `full gate: green|red on <sha>` or
  `full gate: skipped (<reason>)`; the "Deferred Known Issues" and "Rejected remedies, still open"
  sections; one `HONOURED / VIOLATED / NOT ADDRESSED` line per `--inherits` entry; `revise fan-out
  shortfall` for a reviewer that did not report; with `--merge`, the closing `Merge:` line; and,
  unattended only, the `Stopped:` and
  `Scope finding:` lines.

## Mode detection

Announce the mode in the **first line** of output before any other action. When `<arg>` keeps a flag-shaped token as description text (a `--` word inside the description, such as `--gate-on-push` mid-sentence), that line also names each one: `Kept as text, not flags: <tokens>`, so a flag the user meant does not go silently unused. This is an announcement only, attended or under `--unattended`: the run neither asks nor stops for it.

**Right after that line, read the clock once and keep what it prints as `started`** for Handoff's run record; if it is lost later, the record leaves it out, because a value from memory is a guess: `python3 -c "from datetime import datetime, timezone; print(datetime.now(timezone.utc).isoformat(timespec='seconds'))"`.

- **explore-result** — `<arg>` is empty: infer the description from the conversation (typically a just-finished `/opsx:explore`). `Mode: explore-result`.
- **existing-change** — `<arg>` names a directory `openspec/changes/{name}/` with a `proposal.md`: skip Propose and resume from the next not-done phase. `Mode: existing-change ({name})`.
- **description** — any other non-empty value, a free-form description for `openspec-propose`. `Mode: description`.

Directory existence wins a tie. Empty `<arg>` with no usable conversation context but exactly one complete change directory under `openspec/changes/` (tracked or untracked) → existing-change for it; zero or several → ask, or under `--unattended` end with `Stopped: change — <the change names found, or none>`.

**Investigation-first changes** — a first task group that produces facts the rest depends on (e.g. reverse-engineering an unknown format) — are not run autonomously: in existing-change mode, ask in plain text with the three paths in `references/scope-asks.md`, or under `--unattended` end with `Stopped: investigation-first — <the first task group>`.

## Bootstrap permissions

Before any workflow step, compare `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/required-permissions.json` (`permissions.allow`) with the repo's `.claude/settings.local.json`. All present → proceed silently. Any missing → under `--unattended`, print them and end with `Stopped: permissions — <the count missing>`; otherwise print them and ask **once**: "Add these N pattern(s) to `.claude/settings.local.json`? [Y/n]". On approval, `Edit` them into `permissions.allow` — **additive only**, never removing or rewriting another key; create the file as `{"permissions": {"allow": [...]}}` if absent. On decline, **halt** and print the missing patterns as a copy-paste block.

**Then check the setup stamp, warn only:** `python3 "${CLAUDE_PLUGIN_ROOT}/skills/cla-setup/scripts/setup_stamp.py" check --root "$(git rev-parse --show-toplevel)"`. First, no stdout line or an exit other than 0, 1 or 2 (a crash can exit 1 with only a traceback) → print and carry `setup stamp not checked: <the last stderr line>`. Never say it is current, because the stamp was not compared. Otherwise: exit 0 → say nothing. Exit 1 → print its line (it ends "run /cla:cla-setup": the repo's setup copies are missing or older than this plugin) and carry it to the Handoff Issues section. Exit 2 → print and carry its line, which starts `setup stamp not checked:`. Whatever the exit, the run goes on.

`--check-permissions` runs only the permissions comparison and exits. `--narrow` compares against `references/required-permissions-narrow.json` instead; when switching to it, remove the wildcard-default entries in the same edit and say which, or the broader patterns stay in force and the tightening does nothing.

## Working-tree precheck

**Read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/precheck.md` first.** It runs after permissions, before Propose, so a run does not sweep another scope's uncommitted work into its first commit. `git_state.py` exit 2 (an in-progress op `git status` cannot see) or any out-of-scope dirty path is a plain-text question with three paths, never a silent decision; do not proceed until answered. Under `--unattended` ask nothing and end with `Stopped: working tree — <the op or the out-of-scope paths>`, because each of the three answers changes work the user owns. `--no-tree-check` skips it.

## Commit + PR message style — minimal

| Artifact | Shape |
|---|---|
| Ship commit | `feat: <change-name>` |
| Revise commit | `fix: review round <N>` |
| Archive commit | `chore: archive <change-name>` |
| Handoff, optional | `docs: TODO.md` |
| Handoff, run log | `chore: spec-to-pr run log` (feature branch only) |
| PR body (Ship) | one line — `Closes openspec/changes/<name>/. Checks: <the checks that ran>. Risk: <level> — <reason>; reviewers: <list>.` |
| PR body update (Handoff) | after any Revise fix round the `Risk:` and `Checks:` clauses of the one-line body are refreshed; when issues or a Test-phase `confirmed cause:` line exist it is also updated: one line with the `Risk:` clause kept, or one short Markdown file that keeps it |

Subjects only; no commit bodies, Test-plan checklists or restated proposals. **One exception:** a commit asserting a measurement carries one `Measured-by: <command> — <claim>` trailer per claim in its last paragraph (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/ship.md` §2b). No per-phase logs: the only run log is Handoff's record, and resume reads repo state.

## Concurrent runs

A single run needs no setup. To run two or more flows at once in one repo, each session needs its own `git worktree`: **read `references/concurrent-runs.md`**. Branch each off `origin/<base-branch>` explicitly (`origin/<pr-base>` for a stacked child), never off the primary clone's local ref, which goes stale when any sibling change merges.

## Workflow phases

### Propose

- description / explore-result → `Skill(openspec-propose, args="<description>")` (sub-Opus: an `opus` Agent authors), then the post-check. Put this design rule in the description or the agent's brief: a change that touches a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`) lists its rejected alternatives in `design.md`, one line each; `none considered` is a valid entry. Review's rejected-alternatives snapshot reads that list.
- existing-change → the post-check only.

**Post-check:** `openspec validate <name> --strict`. Exit 0 → `ok`; non-zero → `warn`, stderr to the Handoff Issues section.

**Apply `openspec/config.yaml` `rules:` in every phase that reads specs or writes a change's artifacts.** A MODIFIED block still carries its full live requirement.

### Review

Cap: `--review-rounds N` (default `1`).

**Read `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/checklist.md` and execute it inline against `<change-name>`.** It is the single source of truth for review behaviour: change selection, the 8 high-yield checks (`0a`–`0e`, `0j`–`0l`; a repo overlay may add `0f`–`0i`), the size gate (a large change also reads `dispatch.md` beside it, and checks 0a–0h default to a `fact-gatherer` dispatch whose ✗ rows you still adjudicate), and the report and verdict rubric. Not via `Skill(cla:review-change)`, a hop that adds turns; keep review logic there, not here.

**Doc-staleness sweeps — read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/review-sweeps.md` and run them in the same pass** whenever the proposal retires a symbol, concept or mechanism. Re-search every zero-count symbol yourself; every hit is an Important finding.

**Inherited obligations — hand `<inherits>` (set by `--inherits`) to the checklist; do not restate its rules here.** When `<inherits>` is non-empty, split it on `;` and pass the entries into the checklist's **Step 2b**, which owns settling them, the `### Inherited obligations` report section and the verdict carve-out. Two duties stay here: pass the entries in, and **run Step 2b even when the probe skips Review** ("Resume / dry-run").

For each round:
1. Run the review and parse its verdict (`READY` / `FIX FIRST` / `RETHINK`). On a sub-Opus session, a `RETHINK` verdict, or a `FIX FIRST` verdict with at least one Critical finding, is seconded by one `opus` `Agent` fed the same context brief; a FIX FIRST with only Important or Suggestion findings is not.
2. `READY` → `ok`, exit the loop.
3. `FIX FIRST` / `RETHINK` → before the first fix, read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/review-sweeps.md` "Applying a round's fixes" and capture the `design.md` rejected-alternatives snapshot. Apply every blocking finding (checklist "Blocking and non-blocking": the rest go to TODO.md) to `openspec/changes/<name>/` and re-check each landed. A remedy that reintroduces a rejected alternative is a Critical on the fix; no snapshot captured → Review `warn`. Then `openspec validate <name> --strict`.
4. Decrement the budget. Exhausted → `warn`, residue to Handoff. RETHINK with Critical > 0 after re-validation → `warn` even with budget left; the next round is the user's call.

### Implement

**There is no `openspec apply` CLI subcommand**; apply is a Claude Code skill.

1. **Pre-check.** When `tasks.md` promotes a `.py` module to a package beside a same-stem file, read `references/implement-delegate.md` "Python packaging gotcha" first.
2. **Trust-but-verify the probe.** `probe_state.py`'s `implement` reads artifact presence (`isComplete`, or every artifact in a non-empty `applyRequires` `done`), never task boxes. Before skipping Implement on a resume, run `grep -c '^- \[ \]' openspec/changes/<name>/tasks.md`; above 0 → implement regardless of the probe.
3. **Implement.** Tests written here follow `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/test-quality.md` (and `test-quality-gates.md` beside it only for a gate, or when proving one by planting a failure). Default: `Skill(openspec-apply-change, args="<change-name>")`, which walks `tasks.md`, edits and ticks each box. Use direct `Edit`/`Write` instead when you already hold the artifacts and source, or the work needs side knowledge the skill lacks. **Big change** (> ~15 subtasks or > ~8 files), **or a high-risk change** (a signal in "Review sizing by risk") **when the session runs below the model "The implementer's model" in `model-routing.md` gives it**: a coding `Agent` on that model (above 40 subtasks in two or more `## N.` groups, one per group in order; a resume restarts at the first group with an unticked task) — **read `references/implement-delegate.md` first**. Otherwise implement inline at the session model. The brief enumerates every task, and its scope covers every path they name; `done` counts only with the test-summary line and the ticked-task count; a return with no status token is `blocked`; on any miss, settle the tree (`git status --porcelain`, `git log --oneline -1`, a running gate) before re-dispatching or taking over; every contract firing is a Handoff Issue. **When the build departs from a requirement on purpose,** edit the change's delta spec in the same commit and re-run `openspec validate <change-name> --strict`, so the spec stays true to what shipped.
4. **Post-check:** the artifacts are ready (step 2's rule) AND every `- [ ]` is `- [x]` → ✓; otherwise ⚠ with the unfinished tasks for Handoff. A tick does not read the claim under it, so also **read `references/implement-checks.md`** and run its checks: a ticked task that names a test is grepped for it, `check_spec_proof.py` runs, and a measurement task records its value and is re-measured on a sample.
   - **The docs task, where the repo's `openspec/config.yaml` `rules.tasks` carries the docs rule** (it names `docs and spec map:`): `tasks.md` has a task whose text starts with `docs and spec map:`, it is ticked, and each file it names before any `none affected:` is among the **changed paths**. A miss is a Handoff Issue, and the doc is edited before Test.
   - **The changed paths** (this recipe; Test reuses it): run `git fetch origin`, then `git diff --name-only $(git merge-base origin/<pr-base> HEAD)` for tracked files, so a base that has moved on since branching adds nothing, plus `git status --porcelain -uall` for new ones (the path from each line, the new name of a rename), because Ship has not committed yet and edits may be uncommitted. Use `<pr-base>`, not `<base-branch>`: on a stacked child the latter counts the parent's edits as this change's. A `merge-base` that prints nothing is a Handoff Issue, never an empty list.

### Test

Cap: `--test-rounds N` (default `3`).

**The gates are this repo's lint, build/typecheck and test commands**, read from `cla.io/project-facts.md` ("Dev / build / test commands", "Workspace shape"; run `/cla:cla-setup` when it is missing or stale). `cla.io/overlays/spec-to-pr.md`, if present, adds rules specific to this skill in this repo (what an overlay may change: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`). If `cla.io/project-facts.md` lacks a fact this skill needs and this skill's overlay exists, the overlay may still hold the fact from an older setup: tell the user "run /cla:cla-setup to move it". Run at the workspace root they already fan out across every app and package. `--test-cmd` replaces discovery with a literal command.

**Which gates to run.** Take the changed paths (Implement's post-check recipe). **`smoke`** is the lint command (cheap, fails fast); **`full`** is build/typecheck (the primary gate), then tests. Run whichever exist.

**No gates to run means one of two things, and they are not interchangeable.** No changed path is source-affecting → `skip`. Source-affecting is as `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/source-affecting.md` defines it (read it before deciding a skip): any path not clearly docs, whatever its suffix, and a Markdown or other docs file the gate checks or the product loads. **Source changes but no commands named → `warn`, never `skip`**, saying plainly that `project-facts.md` is stale (run `/cla:cla-setup`) or the repo has no gate.

Each round, smoke first: a smoke failure → diagnose and fix, decrement, re-run from smoke next round (a smoke pass never skips `full`, unless the paragraph below applies). Smoke clean → every `full` command, build first (not under **`Full gate: final-commit-only`**, below). All exit 0 → `ok`. A `full` failure → diagnose and fix, decrement. Budget exhausted → `warn` with the failing checks and the first error.

**`Full gate: final-commit-only`.** When `cla.io/project-facts.md` has the line `- Full gate: final-commit-only`, a repo wants its full gate run once, on the final commit (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/orchestration-economy.md`, rule 3). Revise and Archive change code and specs after this phase, so a full run here would be voided. Each round then runs smoke and the touched tests only: the test files the change added or edited, plus those that import or read a changed path (find them with the repo's "Test-file locations" fact), not the whole suite: the one full run comes later. None found → smoke only. Those green → `ok`. The one full gate runs in Handoff, per its gate rules. The line absent → everything above is unchanged.

**Diagnose means stating a cause before editing:** one sentence specific enough that the fix follows from it (not the symptom restated), read from the actual failure output, plus what the re-run should show, said before running it.

**Two rounds on the SAME stated cause with the gate still red → escalate to `/cla:diagnose` via `Skill(cla:diagnose, args="--unattended --no-commit <the latest failure output>")`, before the budget exhausts, and add one to the run's `escalated_to_diagnose` count now, so Handoff reads it rather than recalling it.** Both flags always, attended run or not ("Interface" in its `SKILL.md`): this phase runs on without pausing, and Ship has not cut the feature branch yet, so a `diagnose` commit would land on the wrong branch. Ship commits its fix under the usual subject-only message, so each `confirmed cause:` line goes in the Test row of the Handoff report and in the PR body instead, word for word (`references/handoff.md`): write each one down when `diagnose` returns, beside the count, so Handoff reads it rather than recalling it. A confirmed cause resumes the loop with the remaining budget; any other finding its Interface lists ("no buildable loop", "no correct seam", "every hypothesis falsified", "loop reproduces a different failure", `debug tags left: <paths>`) is a `warn` carrying that finding.

**No symptom fixes.** Loosening an assertion, widening a type or wrapping the failing call turns the gate green without touching the defect, and this phase warns and continues, so a suppression ships. If the only account of a fix is that it makes the check pass, record the round `warn` with the real failure. A test edit forced here follows `test-quality.md`.

**Read `references/test-notes.md` before editing for an infra-dependent gate failure** (the failing file changes between identical runs, or stderr names the infra tool's own error). It also covers the optional browser smoke, which needs a dev server and so is not a hard gate.

**External-API fixtures (a judgment call, not a scripted gate):** a change that adds or extends a call to an external HTTP API, whose tests use only stub mocks with an assumed response shape and no fixture captured against the real response, is an Important finding in Review or Revise. A threshold or optional-field marking set without a captured real input is likewise an Important finding (`_shared/references/economy-rules-file.md`, Quality floor).

### Autonomy gate

**Run Propose to Handoff without confirmation, including before push: only the exceptions below authorize a pause.** A "ready to push?" or "continue to Revise?" question, or a summary between phases, costs the user minutes. A phase boundary gets at most one brief sentence (`**Revise:** dispatching 3 review agents.`); Handoff's report is the only finality-shaped block, so no `## Done` or `## Summary` header before it.

**Status text and the next tool call go in the same message**; a message that ends with neither a tool call nor a question this skill names as the user's has not finished the phase, so start the next one. Full rule: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`.

The exceptions:
- **Bootstrap permission decline** — halts before any phase.
- **A non-zero `git_state.py` exit** — halts and asks in plain text (the `git_state` rule above), not a silent decision.
- **Working-tree precheck ask** — exit 2 or an out-of-scope dirty path: one plain-text question with three paths before Propose ("Working-tree precheck").
- **Archive's two halts** — `openspec validate --specs` prints `✗ spec/<cap>` (the live spec set is broken), or a staged path falls outside the archive's set: halt before the archive commit and ask in plain text (`references/archive.md`); under `--unattended`, `Stopped: archive` ("Interface").
- **`--gate-on-push` / `--interactive`** — pause immediately before push and PR open. Decline → halt cleanly, Ship and Revise `skip` ("user declined gate", shown ✗ aborted, so no merge line), then the terminal report.
- **Mid-flow scope-split ask** — Review finds the artifacts materially stale or the scope separable into several PRs: one plain-text question with 3–4 paths (tight / medium / full scope / halt) before Implement. Content-based: a large, coherent change needs no ask. Under `--unattended`, a `Scope finding:` line or `Stopped: scope` ("Interface"). Detail: `references/scope-asks.md`.
- **`--merge`** — the merge prompt after Handoff, which is the user's to answer.
- A user interrupt ("stop", "wait", Ctrl-C) halts.

**Under `--unattended` none of these asks is put to anyone, because nobody is there to answer and a
question would stall the caller:** each one ends the run with its `Stopped:` line or settles as
"Interface" says. The halt itself is kept: an unattended run never goes past a point where an
attended one would stop.

**Revise is part of the flow.** "Merge and clean" is about cleanup after Archive, not a skip; only `--skip-review`, "no review" or `--pr-rounds 0` skips it. It dispatches every agent row the diff matches — no budget-based reduction.

### Ship — commit, push, open PR (inline)

**Read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/ship.md` first** — branch preflight, the hygiene scans, the `Measured-by:` trailers, staging and the PR. Gate rules: `git_state.py --expect-branch <branch>` before staging (exit 2/3 → halt and surface); a branch that already exists, or a remote that cannot answer, → `warn`, and Ship, Revise and Archive become `skip`; the PR body is one line with no Markdown header; no open PR to show for it → ⚠ and Revise `skip`.

### Revise — PR-review loop

Cap: `--pr-rounds N` (default `2`): round 2 runs only after round 1 applied a fix touching a protected area, scoped to that fix diff. **Read `references/revise.md` first** — agent selection, the round-1 parallel fan-out, round 2's sibling-instance question, triage, fix delegation, the mutation gate, the commit and the exit gate. Gate rules: dispatch every row the diff matches, sized by the risk line in the PR body per "Review sizing by risk" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`; every blocking finding (after the Stakes filter in `references/revise.md` 1b) is triaged, and counts as Applied only when the defect is shown gone; **the loop exits clean only when untriaged and open are both zero** — a remedy-rejected finding citing the remedy is triaged and still open; `git_state.py --expect-branch <branch>` before each `fix: review round <N>` commit. A non-zero `git push` exit → Revise `warn`, and Handoff says prominently that round-N fixes are local-only. Before round 1, when it will run, the base-drift step in `references/revise.md` merges in overlapping base changes; a skipped Revise makes Handoff say base drift was not checked. Round 1 also runs the docs-currency check (`references/revise.md` "Docs currency"); a stale doc is an Important finding in that round's triage. Round 1's `code-reviewer` gets the spec-aware ask, and each fix commit re-runs the spec proof check; both only report.

### Archive

**Read `references/archive.md` first**; its first section runs before the archive. Gate rules: `openspec archive <change-name> --yes` directly; stage as "Stage named paths only" above says; `openspec validate --specs` before committing (`✗ spec/<cap>` halts and asks, or under `--unattended` ends with `Stopped: archive`); commit the staged set without re-staging; confirm the archive commit reached the PR, else Archive `⚠`, said prominently in Handoff.

### Handoff

**Read `references/handoff.md` first** — the report, the PR-body mirror, `TODO.md`, the run record and its commit. Gate rules:

- **Under `Full gate: final-commit-only`, run the one full gate first,** after Archive's push post-check and before the report, on every run whichever skill or prompt invoked it, whenever a source-affecting path changed. The Test row names the commit it ran on and whether it passed. A red result changes Test from `ok` to `warn` with the failing check and the first error: no fix loop, and the report says the PR carries a red full gate, so the user decides.
- **The merge line follows `references/handoff.md` §4:** no merge command while any phase is ✗ or "Rejected remedies, still open" is non-empty, because either means the PR is not ready to land: a live defect, or a step that never ran (a declined push gate is ✗ aborted).
- With `<inherits>` non-empty, print one verdict line per supplied entry, `HONOURED` ones included, ahead of the phase table — on a resumed run too.
- Build the run record from the example in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`, with `started` (from "Mode detection"), `tokens`, `flags` (every flag invoked), `escalated_to_diagnose`, `spec_mismatches` as Revise set it, and Revise's `findings_by_round` as built when each round closed, and pipe it to `${CLAUDE_PLUGIN_ROOT}/lib/log_run.py`. On a refusal, rebuild it from the example, fixing every field named, and retry **once**; a second refusal or any other failure goes in Issues; a bookkeeping failure does not `warn` the run.
- Then print what `python3 ${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr-retro/scripts/spec_to_pr_aggregate.py --nudge` prints, verbatim. It never blocks.
- Commit the record on `<branch>` only, as the run's last commit; skipped when Ship was `skip` or `CLAUDE_RETRO_DIR` is outside the repo. A record not appended or not committed is said in the report.
- **With `--merge`, and only then,** follow `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/single-merge.md` after that commit is pushed (`references/handoff.md` §7). It refuses unless every phase is ✓ and the full gate passes on the PR's final head, and the merge prompt stays the user's.

## Resume / dry-run

- **Implicit resume:** re-invoked on the same change, run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/scripts/probe_state.py <change-name>` and skip to the first not-done phase in its JSON (`{propose, implement, branch, pr, fix_rounds_applied, archived, base_branch, tools_missing?, environment_errors?}`). **Any non-zero exit stops the run:** print the reason it gave on stderr and start no phase, because exit 2 means the repository or GitHub could not be checked, and reading that as "no pull request" redoes finished work or opens a second one. Under `--unattended` the line is `Stopped: resume check — <the reason>`. Each phase is idempotent. Check `base_branch` before trusting a `false`/`0` in `branch`/`fix_rounds_applied`: a wrongly resolved base makes both read as legitimate negatives. `environment_errors` (unusable working directory, a timed-out child) is not `tools_missing` (not on PATH); neither is about GitHub, which has no field of its own.
- **A non-empty `<inherits>` survives the probe — always run the checklist's Step 2b, whatever the probe says.** The JSON has **no `review` field**, so a change resumed with `implement` true skips Review and every inherited obligation goes unanswered. So run **Step 2b alone** — one `grep -rl` per token, one verdict line each — *before* the first phase the probe selects, and apply any non-`HONOURED` entry to the artifacts as a Critical before continuing. It needs no dispatch, size gate or context brief, which is why it is unconditional. Print the verdict lines even when all are `HONOURED`; Handoff mirrors them.
- **A resume that reaches Handoff under `Full gate: final-commit-only`** with no run-log commit on the branch (`git log --format=%s origin/<pr-base>..HEAD` shows no `chore: spec-to-pr run log`) runs the full gate first, or Handoff's Test row says it did not run and why.
- **`--dry-run`:** every probe and check runs; every write (commit, push, PR open, merge, apply, file edit) is suppressed.

## References

Read first by their phase: `revise.md`, `archive.md`, `handoff.md` and the shared `precheck.md` and `ship.md`, and with `--merge` the shared `single-merge.md`. Read when their trigger fires: `branch-and-pr-base.md`, `scope-asks.md`, `implement-checks.md`, `implement-delegate.md`, `test-notes.md`, `concurrent-runs.md`, `required-permissions-narrow.json`, and the shared `review-sweeps.md`, `subagent-brief.md`, `subagent-brief-read-only.md`, `subagent-brief-fix.md`, `subagent-brief-returns.md`, `blocking-findings.md`, `test-quality.md` and `orchestration-economy.md`. Orientation: `workflow-diagram.md`. Only when revising the skill: `design-tradeoffs.md`. The shared ones sit under `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/`.
