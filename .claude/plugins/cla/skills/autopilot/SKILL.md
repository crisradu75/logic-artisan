---
name: autopilot
description: "Run a long activity, such as implementing a plan, on its own until it is finished: ask every question up front, route each item to spec-to-pr, lite-pr or a direct edit, merge every PR that passes, and report what is left. Resumes from its run notes."
argument-hint: "[scope: a plan or doc path, or a description | (empty = from the recent conversation)]"
# Merges pull requests unattended, so only an explicit `/cla:autopilot` starts it.
disable-model-invocation: true
---

# /cla:autopilot — finish a whole scope without supervision

> **Copilot CLI support: degraded, untested.** On Copilot, read `references/copilot.md` in this
> skill's folder first. Nobody has run that path.

Takes a scope (a plan, a list, a described goal) to done: every item merged or listed with why not.
It builds nothing itself beyond trivial edits: `/cla:lite-pr` and `/cla:spec-to-pr` do each item,
and this skill owns the questions up front, the routing, the merging, the resume and the end report.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Rules for the whole run

- **Ask first, then run.** Every question that can be foreseen is asked at the opening gate, before
  any work. After it, stop only when going on could destroy or corrupt work, such as a git state
  that cannot be resolved. Other questions are saved for the end report.
- **Never end a turn with nothing in flight, or the run stops silently:** put status text and the
  next tool call in the same message. A finished sub-skill's final report is not the end of this
  run. Full rule: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`.
- **Report progress at least once an hour while the run lasts.** Each report says what is done, what
  is in progress and what is left, with an approximate percent complete and the wall-clock time
  remaining, both estimated from the items finished so far and how long they took. When the first
  item starts, arm one progress timer in the watchdog form `turn-liveness.md` gives:
  `Bash(command: "python3 -c \"import time; time.sleep(3000)\"", run_in_background: true)`. When it
  fires, report and re-arm it. A finished item is also a good moment to report; then stop the old
  timer (`TaskStop`) before arming the next, so only one progress timer runs at a time. Stop it when
  the run ends or halts on a question, so it wakes nothing. A report is status text, so the same
  message carries the next tool call. **This timer is not the pending event that lets a turn end,
  because it moves no work on: at every seam the next tool call is still due.**
- **Check once, sized to what it can catch.** Skip an extra check, one that neither this skill nor a
  file it cites requires, when it cannot plausibly catch more than it costs, and write the one-line
  reason in the run notes. Do not repeat a review a sub-skill already
  did, and do not run a full test run again on a commit it already passed on in this run. **This
  never removes the one review a merge needs (step 5 of "Each item"), the green test gate on the
  commit being merged ("The test gate before a merge"), any other merge check or the final run on
  `<base-branch>` ("Finish"), because those are what let a merge nobody watches ship.**
- **A choice nobody covered:** when it is reversible, take the option you would recommend, write it
  under `## Decisions made` in the run notes, and go on. When it is irreversible or costs money
  (deleting data, spending, a force push), skip that item and its dependents and ask at the end,
  unless the user approved that exact action at the opening gate. A release or a deploy is never
  such an action.
- **This run never releases or deploys, even with an opening-gate approval, because nobody is
  watching when it would happen;** it lists either one for the user.
- **Shared references, followed as written:** `<base-branch>` from `base-branch-resolution.md`,
  commands per `bash-discipline.md`, delegation, untrusted text and questions per `runtime-rules.md`, cost per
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

Then show the plan and ask in one plain-text message (the opening gate), all before the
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
- Every irreversible or costly step the scope calls for, one yes or no each. A release or a deploy
  is not asked here: the run never does either (Rules for the whole run). For each one the scope
  names, state "release/deploy <X> is excluded from this run and will be listed at the end", and
  record it under `## Asked at the end`.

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
session shows its recorded answers and asks once to confirm them, drops any `merging stopped`
header line (a refusal belongs to the session that met it), then picks up at the first
unfinished item; a merged item is not redone. An item with a `pr_number` is checked with `chain_check.py resume` before anything
else touches it, per "Record the head" in `chain-merge.md`; the outcomes are those of "Resume check" in
`${CLAUDE_PLUGIN_ROOT}/skills/multi-lite/references/candidate-loop.md`. A lost notes file means PRs
found on GitHub have no recorded head, so they are left open.

## 4. Each item, one at a time, in dependency order

1. Skip it if anything it depends on did not merge, or if an unmerged change moves shared
   environment state (from the plan, or from the PR's own files, below). Write the skip reason in
   its row, naming what blocked it: `skipped — dependency <id> not merged`, or `skipped —
   shared-state change <id> not merged`.
2. Update `<base-branch>` as "Ensure the right base" in `candidate-loop.md` does, including its dependency check.
3. Run it:
   - `spec-to-pr` → `Skill(cla:spec-to-pr, args="<change name or description> --unattended")`
   - `lite-pr` → `Skill(cla:lite-pr, args="--unattended <one concrete line>")`
   - `direct` → bundle trivial edits into one small branch and PR. Make the edit, run the
     quickest test that reads the file, run `git_state.py`, commit the named paths, push, open the
     PR ("Open a pull request" in
     `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`). A trivial edit never goes straight to `<base-branch>`. One may instead ride with a related
     item that has not run yet, named in the description its skill gets, so that item's review
     covers it. Once a branch has been reviewed, nothing unrelated is added to it.

   **A `spec-to-pr` or `lite-pr` report that carries a line starting with `Stopped:` fails the item
   here**: write its row `failed` with that line as the reason, record any PR it opened as step 4
   does, and skip steps 5 and 6 for it, leaving that PR unmerged.

   **A run that ends with neither a PR nor a `Stopped:` line fails the item too** (a failed push,
   say, in any route): take the "No PR and no `Stopped:` line" arm of "Classify the outcome" in
   `candidate-loop.md`, which asks GitHub before it trusts the report, and write its row as that arm
   does: `failed — no pull request opened` when no PR is found, and a found PR recorded but left
   unmerged. Either way skip steps 4 to 6 for it, and step 1 skips
   its dependents, because it is not merged. The end report lists the item as not merged with its
   row's reason, and names the PR the row records or the reason lists.
4. Record `branch`, `pr_number` and `head_sha` ("Record the head").
5. Settle the review. A PR no sub-skill reviewed (`direct`, or one this skill opened itself) first
   gets one review pass, sized by "Review sizing by risk" in
   `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`, whose risk call stands:
   `comment-analyzer` only for its "Low risk, docs" row, with docs judged on the path list that
   "The test gate before a merge" below names; a failed or empty list never counts as docs, and
   high-risk prose keeps the high-risk reviewers. Every reviewer is
   dispatched as `lite-pr`'s Review phase says, briefed per `${CLAUDE_PLUGIN_ROOT}/skills/lite-pr/references/review-dispatch.md` (its spec-aware ask for `code-reviewer` included): `cla:`
   when the diff touches no protected area, `pr-review-toolkit:` when it does or you are unsure.
   Then, as "Capture the real identifiers" and "Enforce `/cla:lite-pr`'s deferred review findings" in `candidate-loop.md` do: count the blocking findings still open from
   the reviewers' own reports (for `spec-to-pr`, its open and rejected-remedy findings too),
   counting the verdicts after the orchestrator check in `blocking-findings.md`, so a suspected or
   pre-existing row it relabelled blocking counts whatever tag the report carries; record them,
   each relabel with what the check read, in `deferred` and under `## Deferred findings`, fix blocking findings only, each shown to
   work, then run `chain_check.py fix-pushed` ("Record the head" in `chain-merge.md`). Every
   non-blocking finding, at any severity and including suspected and pre-existing ones, goes to
   `TODO.md`, one line with its severity and tags. Write `review: clean` when no blocking finding
   is left open, else `review: unresolved` with the reason; a resume depends on it. A reviewer's
   `no diff reviewed` is a failed dispatch, not a review with no findings. Where one still stands
   after the retry, or a dispatched reviewer did not return at all (a reviewer shortfall), here or
   in a sub-skill's report, the PR was not reviewed, so write `review: unresolved`.
6. Only a PR with `review: clean`, from a run whose report carries no `Stopped:` line, goes on to merge; any other is left open (see the never-merge
   rules below). Merge it through "Pre-merge checks" to "If the merge call fails" in `chain-merge.md`,
   with one exception: the test gate below replaces its check "The full Test gate is green on `head_sha`". Every other check there applies as
   written.

### The test gate before a merge

Run it on exactly `head_sha`, with the tree clean, using the commands `lite-pr`'s Test phase reads.
The PR's whole diff is the paths `git diff --name-only --no-renames origin/<base-branch>...<head_sha>`
prints after `git fetch origin <base-branch>`. It is not the working tree, which is clean here, nor
the local `<base-branch>`, which can be stale and pad the list with earlier items' files;
`--no-renames` lists both sides of a moved file. **A failed command or an empty list counts as
changing source, because a list nobody could read does not show that the PR changes no source:**
skip the first row. **A failed fetch counts as changing source and takes the full run, because a
diff against a stale `origin/<base-branch>` can list files the PR did not change:** skip the
no-source row and the targeted-tests row, and write `full run: fetch failed` beside the row's
status; the no-test-commands row still applies. Take the first line that matches the PR's whole
diff:

| The PR | Run |
|---|---|
| Changes no source-affecting path (as that Test phase defines it) | nothing; record `gate skipped: no source-affecting paths`. The gate does not hold its merge back |
| Changes source, and the repo names no test commands | nothing, and do not merge: `full gate unavailable` |
| Touches a protected area | its own full run (smoke, then full) |
| Has targeted tests: the test files it added or edited, plus those that import or read a path it changed | smoke, then those tests |
| Anything else: no targeted test exists, or you cannot tell which tests cover it | the full run |

**A PR that changes no source-affecting path is not held back by the gate, because the Test phase
counts it as changing nothing the tests build or run:** it merges once step 6 lets it go on
(`review: clean`, no `Stopped:` line) and every other merge check passes; `gate skipped` is not a
failure. A Markdown or other docs file that Test phase's check sends to the gate is
source-affecting, so a PR that changes one takes a gate row.
**A PR that changes source merges only on a green gate, because otherwise nothing tested the code
being merged:** when the repo names no test commands its gate has nothing to run, and that is not a
pass. Red → do not merge.
A `direct` PR takes the same table. Write what ran beside the row's status. While iterating on a
fix, run only the targeted tests.

**Two fix rounds per item, at most**, counting review findings and a red gate together. Stop after
the first if the same failure comes back. **A PR with an unfixed blocking finding is never merged,
because this run merges unattended and the defect would ship with nobody having accepted it:** it stays open, with the
reason in its row, and its dependents are skipped. **A PR whose row says `review: unresolved` (a
failed or missing reviewer) is never merged either, because nobody reviewed it:** it stays open the
same way. **A PR that conflicts with `<base-branch>` (the `conflicts` reason in the merge checks)
is left open too, neither rebased nor resolved with a merge commit, because either changes the code
that was reviewed and tested:**
the reason goes in its row, and its dependents are skipped. The run ledger alone can cause this: each `lite-pr` or
`spec-to-pr` PR adds a line at the end of that skill's file in `cla.io/retro/`, so one left open can conflict there once
a sibling's line merges. A resume does not clear it: the PR stays open with the conflict until the user resolves it by
keeping both lines, and it is then theirs to merge, because its head has moved.

**Before marking any PR not merged**, whatever the reason, check what it really changes, as "Should this candidate merge?"
in `candidate-loop.md` does (`gh pr diff <pr> --name-only`), and record what the answer rests on. A
migration, shared seed data or a provisioning script, or a failed command, means it moves shared
environment state whatever the plan said: every later item is skipped.

### What the sub-skills would ask

Nobody is there to answer, so every sub-skill runs with `--unattended`, and its "Interface"
section says how each of its asks settles:

- `lite-pr`: pass a description concrete enough to plan without shaping. A likely duplicate is
  named in the PR body and the work goes on. A known-failing test ends the run with its `Stopped:`
  line. A diagnose escalation is invoked without asking.
- Either one: never with `--merge`, because this run does the merging, after its own checks.
- `spec-to-pr`: never with `--gate-on-push` or `--interactive`. Its investigation-first ask is
  settled at the opening gate (an investigation the scope needs first becomes its own earlier
  item). Its scope-split ask settles inside the run: each `Scope finding:` line its report carries goes under
  `## Asked at the end`; the run went on at full scope.
- Either one: the opening gate settled the permissions and the working tree before the call, so
  their stops should not fire. **A report that carries a line starting with `Stopped:` fails the item with that line as its reason, and its PR, if any, is not
  merged**, because the sub-skill stopped where an attended run would have asked. That covers a
  live spec still failing validation at Archive (`Stopped: archive`) and a non-zero `git_state.py`
  exit (`Stopped: git state`), which is also one of the stops above.

## 5. Finish

A follow-up PR opened here gets a row, a review and a merge the same way as an item: steps 4 to 6
of section 4.

1. Run the full test gate once on the updated `<base-branch>`. Red → a follow-up fix PR ("A fix
   needed after a merge" in `chain-merge.md`), with the same two-round limit. Still red → the run
   ends as **not done**, and the report says so first. No test commands named → say that no final
   run happened; that is not green.
2. Check that the docs match what merged and that no merged change is still listed in
   `openspec/changes/`. Fix a miss in a follow-up PR.
3. Remove the worktrees and branches this run created and merged, by "Plain-delete the merged leftover branches" and "Confirm no chain worktree is left" in
   `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md`. Leave those of open PRs, and
   everything the run did not create.
4. Report: done or not done; each item as merged (with its PR and any note beside its status, such as
   `gate skipped: no source-affecting paths`) or not merged (with why); the final
   run's result; every decision taken without asking; deferred findings; left-over branches, on GitHub and local, each with
   the command that removes it ("Merge, then confirm it landed" in `chain-merge.md`); and the
   open questions, irreversible steps first. List every entry under `## Spec proof` in the run notes, with its lines, merged or not. No release, no deploy: each one the scope named is
   listed as not done, from `## Asked at the end`, and a run whose scope named one never reports
   plain "done" without naming it.
