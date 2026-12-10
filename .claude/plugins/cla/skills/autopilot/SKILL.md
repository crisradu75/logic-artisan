---
name: autopilot
description: "Run a long activity, such as implementing a plan, on its own until it is finished: ask every question up front, route each item to spec-to-pr, lite-pr or a direct edit, merge every PR that passes, and report what is left. Resumes from its run notes."
argument-hint: "[scope: a plan or doc path, or a description | (empty = from the recent conversation)]"
# Merges pull requests unattended, so only an explicit `/cla:autopilot` starts it.
disable-model-invocation: true
---

# /cla:autopilot — finish a whole scope without supervision

> **Copilot CLI support: degraded, untested.** See "On GitHub Copilot" below. Nobody has run that
> path.

Takes a scope (a plan, a list, a described goal) to done: every item merged or listed with why not.
It builds nothing itself beyond trivial edits: `/cla:lite-pr` and `/cla:spec-to-pr` do each item,
and this skill owns the questions up front, the routing, the merging, the resume and the end report.

## Rules for the whole run

- **Ask first, then run.** Every question that can be foreseen is asked at the opening gate, before
  any work. After it, stop only when going on could destroy or corrupt work, such as a git state
  that cannot be resolved. Other questions are saved for the end report.
- **Never end a turn with nothing in flight.** Put status text and the next tool call in the same
  message; with no tool call to pair it with, start the next item. A finished sub-skill's final
  report is not the end of this run. An idle turn has no pending event to wake the session, and
  announcing the next step is not a mechanism. End a turn in exactly two cases: a background task is
  in flight, or the run is complete (the opening questions go out as `AskUserQuestion`, a tool
  call). See `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`.
- **A choice nobody covered:** when it is reversible, take the option you would recommend, write it
  under `## Decisions made` in the run notes, and go on. When it is irreversible or costs money
  (deleting data, spending, a force push), skip that item and its dependents and ask at the end,
  unless the user approved that exact action at the opening gate. This run never publishes a release
  and never deploys; either one is listed for the user.
- **Shared references, followed as written:** `<base-branch>` from `base-branch-resolution.md`,
  commands per `bash-discipline.md`, delegation and untrusted text per `runtime-rules.md`, cost per
  `orchestration-economy.md`, all in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/`.

## 1. Read the scope

`<arg>` = `$ARGUMENTS`. A path → read that file in full, plus what it points at. A description → that
is the scope. Empty → derive the scope from the recent conversation and say that it was derived, so
the user can correct it. No usable conversation → ask for the scope.

Read the whole scope, and enough of the code to know what each item touches, before asking anything.

## 2. Opening gate

First run "Bootstrap" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`. Its
run-notes check here is `git check-ignore -q --no-index cla.io/retro/autopilot-run-notes-x.md`;
non-zero → stop: "run /cla:cla-setup first". Missing permissions and a dirty tree join the questions
below.

Then show the plan and ask with `AskUserQuestion`, in as many calls as it takes, all before the
first item starts. The gate runs even when the invocation says not to ask, because it is where
merging is authorized.

- The scope, marked as derived if it was.
- Each item: id, route, `depends_on`, and whether it moves shared environment state (a migration,
  seeded data, a provisioning step) with what that answer rests on.
- **Merging:** every pull request that passes validation is merged, protected areas included. This
  needs a yes, and the yes covers this run only.
- Every clarification, design choice and unconfirmed assumption an item depends on, each with a
  recommended option.
- Every permission, credential or missing tool the run will need.
- Every irreversible or costly step the scope calls for, one yes or no each.

**Routes:**

| Item | Route |
|---|---|
| Touches a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, "What is protected") or behaviour shipped to other repos | `spec-to-pr` |
| Any other change | `lite-pr` |
| Trivial: a typo, a doc line, a version string | `direct` |

A route the user states wins.

## 3. Run notes

Write `cla.io/retro/autopilot-run-notes-<date>.md`: the scope, the gate's answers, then one table:

`| id | route | depends_on | status | branch | pr_number | head_sha | deferred | review | merge_commit |`

with `## Decisions made`, `## Asked at the end` and `## Deferred findings` below it. The columns mean
what they mean in `${CLAUDE_PLUGIN_ROOT}/skills/multi-lite/references/bootstrap-and-tracking.md`.
Update the file as each thing happens, not at the end. It is local, ignored working state.

**Resume.** Before the opening gate, look for an unfinished notes file for this scope and reuse it. A new
session shows its recorded answers and asks once to confirm them, then picks up at the first
unfinished item. An item with a `pr_number` is checked with `chain_check.py resume` before anything
else touches it, per "Record the head" in `chain-merge.md`; the outcomes are those of step 2 of
`${CLAUDE_PLUGIN_ROOT}/skills/multi-lite/references/candidate-loop.md`. A lost notes file means PRs
found on GitHub have no recorded head, so they are left open.

## 4. Each item, one at a time, in dependency order

1. Skip it if anything it depends on did not merge. An unmerged change that moves shared
   environment state skips every later item.
2. Update `<base-branch>` as step 3 of `candidate-loop.md` does, including its dependency check.
3. Run it:
   - `spec-to-pr` → `Skill(cla:spec-to-pr, args="<change name or description>")`
   - `lite-pr` → `Skill(cla:lite-pr, args="<one concrete line>")`
   - `direct` → bundle trivial edits into one small branch and PR, or add one to a related item's
     branch before that PR merges (then run `chain_check.py fix-pushed`). Make the edit, run the
     quickest test that reads the file, run `git_state.py`, commit the named paths, push, open the
     PR. A trivial edit never goes straight to `<base-branch>`.
4. Record `branch`, `pr_number` and `head_sha` ("Record the head").
5. Settle the review. Count the blocking findings still open from the reviewers' own reports, as
   step 6 of `candidate-loop.md` does; for `spec-to-pr`, its open and rejected-remedy findings
   count too. Fix blocking findings only, each shown to work as step 7 there describes, then run
   `chain_check.py fix-pushed`. Minor findings go to `TODO.md`.
6. Merge it through "Pre-merge checks" to "If `gh pr merge` exits non-zero" in `chain-merge.md`.
   Those checks include the full test gate (the one `lite-pr`'s Test phase defines) on the exact
   head, which is also a protected change's own full run. While iterating on a fix, run only the
   targeted tests.

**Two fix rounds per item, at most**, counting review findings and a red gate together. Stop after
the first if the same failure comes back. **A PR with an unfixed blocking finding is never merged:**
it stays open, with the reason in its row, and its dependents are skipped. A conflicting PR is left
open too, not rebased.

### What the sub-skills would ask

Nobody is there to answer, so:

- `lite-pr`: pass a description concrete enough that Explore is skipped. A likely duplicate is named
  in the PR body and the work goes on. A known-failing test takes its "nobody to answer" branch and
  the item fails. A diagnose escalation is invoked without asking.
- `spec-to-pr`: run it unattended, with no `--gate-on-push`. Its investigation-first and scope-split
  asks are settled at the opening gate, or by "A choice nobody covered". A live spec that still
  fails validation at Archive after the fix rounds fails the item.
- Either one: its permission and working-tree asks were answered at the gate. A non-zero
  `git_state.py` exit is one of the stops above.

## 5. Finish

1. Run the full test gate once on the updated `<base-branch>`. Red → a follow-up fix PR ("A fix
   needed after a merge" in `chain-merge.md`), with the same two-round limit. Still red → the run
   ends as **not done**, and the report says so first. No test commands named → say that no final
   run happened; that is not green.
2. Check that the docs match what merged and that no merged change is still listed in
   `openspec/changes/`. Fix a miss in a follow-up PR.
3. Remove the worktrees and branches this run created and merged, by steps 2 and 3 of
   `${CLAUDE_PLUGIN_ROOT}/skills/multi-pr/references/cleanup.md`. Leave those of open PRs, and
   everything the run did not create.
4. Report: done or not done; each item as merged (with its PR) or not merged (with why); the final
   run's result; every decision taken without asking; deferred findings; left-over branches; and the
   open questions, irreversible steps first. No release, no deploy.

## On GitHub Copilot

The same loop, degraded, and say so in the opening gate:

- No nested skills: read `${CLAUDE_PLUGIN_ROOT}/skills/lite-pr/SKILL.md` or
  `${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/SKILL.md` and follow it inline.
- No subagents: everything runs in sequence, and the session reviews its own diff. That is weaker
  than an independent reviewer; the end report says each review was a self-review.
- It may stop between items. The user says "continue", and the run notes say where it was.
- Ask questions in ordinary conversation. `${CLAUDE_PLUGIN_ROOT}` is not set there: it is the folder
  two levels above this skill's own.
