# chain-merge — how a chain merges a pull request

`/cla:multi-lite`, `/cla:multi-pr` and `/cla:autopilot` merge pull requests during an unattended
run. This file holds the steps they share: the bootstrap before the chain starts, what the autonomy override may
not do to merging, recording the head, the pre-merge checks, the merge command, confirming the
merge, deleting the merged branch, a refused merge, and a fix needed after a merge. A single
`/cla:lite-pr` or `/cla:spec-to-pr` run given `--merge` reuses four of its sections by heading, through
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/single-merge.md`.

**What a skill does when a check fails stays in the skill.** Here a failed check gives a
**reason**, written beside the item's status in the run notes. `multi-lite` then leaves the PR open
or quarantines; `multi-pr` leaves an independent open and halts the chain when a later change needs
this one merged; `autopilot` spends its fix rounds, then leaves the PR open and skips what depends
on it.

Names used below:

- `<pr>`, `<branch>`, `head_sha` — the PR number, branch and head commit the run notes recorded for
  this item ("Record the head" below). Never a re-derived branch name or an in-context number.
- **run notes** — the skill's `cla.io/retro/<skill>-run-notes-<date>.md`. Local, gitignored working
  state: nothing adds, commits or pushes them.
- `<host>`, `<owner>`, `<repo>` — from "Resolve the repository" in
  `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`, whose rules hold for every
  GitHub call here. No repository resolved → nothing is merged.
- `<base-branch>` — resolved per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/base-branch-resolution.md`.

**`chain_check.py` makes the head and state comparisons below.** They used to be read by eye, and a
missed one merges commits nobody tested. Each subcommand reads `<pr>`, `<branch>` and `head_sha`
from the item's row itself, so it takes the notes path and the item's id, not a number or a branch:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" <subcommand> --notes <run notes> --id <id>
```

`--notes` takes one file: this run's notes, whatever date its name carries. A resume keeps writing
to the file the run started; the skill's own file says how to find it. An older chain's file can
hold a row for the same id, so the script reads no other file and expands no glob. A relative path
is read from the primary clone. The run notes stay in the primary clone and are never written
inside a worktree. In a worktree pivot, run the command from the worktree holding `<branch>`, or
pass `--root <worktree>`: the git checks look at that checkout, and the notes path stays the same.

- Exit 0 → the check passed. The first line says what holds.
- Exit 1 → do not take the step it guards. The first line is `FAIL <subcommand>: <reason>`;
  `<reason>` is the item's reason, written exactly as printed.
- Exit 2 → it could not check: `gh` missing or failing, an unclear answer from GitHub, the remote not answering, or a run-notes
  row it cannot read. This is not a pass. Do not take the step; the reason is
  `chain check could not run: <first line>`. Do not run it again hoping for 0. Any other exit code
  (the script not found, say) counts as 2.

## Bootstrap (once, before the chain starts)

1. **Permissions.** Compare `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/required-permissions.json`
   with `.claude/settings.local.json`, as `/cla:spec-to-pr`'s "Bootstrap permissions" section does
   (the permissions comparison only; "Setup stamp, warn only" below is this run's stamp check).
   Missing patterns → show them and apply on approval. This is the one ask outside the plan gate.
2. **Working tree.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py`.
   An in-progress op (exit 2) → resolve it per
   `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md`. Any other non-zero
   exit halts. The script does not look at uncommitted files, so also run `git status --porcelain`:
   a dirty tree with paths outside this run → "classify every dirty path" in
   `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/precheck.md`. A dirty tree at the start
   poisons every later item.
3. **Run notes are ignored.** The skill's Phase 0 runs `git check-ignore` on its own notes file
   name. Non-zero → stop.
4. **Start on a clean, current `<base-branch>`, in the primary clone.** If HEAD is on another
   branch that carries local commits unrelated to this run, leave that branch alone. Then
   `git checkout <base-branch>`, then `git pull`. A failed pull halts
   the run: every item would branch off a stale base.
5. **Setup stamp, warn only.** Once per run, after the pull, run
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/cla-setup/scripts/setup_stamp.py" check --root "$(git rev-parse --show-toplevel)"`.
   First, no stdout line or an exit other than 0, 1 or 2 (a crash can exit 1 with only a
   traceback) → print `setup stamp not checked: <the last stderr line>`. Never say it is
   current, because the stamp was not compared. Otherwise: exit 0 → say nothing. Exit 1 → print
   its line once as a warning (it ends "run /cla:cla-setup": the repo's setup copies are missing
   or older than this plugin) and list it again in the run's final report. Exit 2 → print its
   line, which starts `setup stamp not checked:`. Whatever the exit, the run goes on: stale
   copies degrade guidance, they do not break a run.

**Primary clone by default.** A linked worktree cannot check out `<base-branch>`, because the
primary clone holds it. If another live session contends for the primary clone, pivot to a
dedicated worktree: `git fetch origin <base-branch>`, then
`git worktree add .claude/worktrees/<id> -b <branch> origin/<base-branch>`. From then on, cut each
item's branch from `origin/<base-branch>` after a fetch.

## The autonomy override and merging

An invocation that says "operate autonomously", "don't ask, just run" or the like pre-confirms the
plan gate. The skill applies its recommended plan and states it, with every default it applied, as
its first output, so the user can still reply and override. Two limits bind merging:

- **It never widens merging.** It applies only a merge policy the invocation names, or else the
  skill's narrowest one. A pre-confirmed plan is not an authorization to merge more than the
  invocation asked for.
- **The shared-state answer is never pre-answered.** Whether each item moves shared environment
  state (a migration, seeded data, a provisioning step) is worked out from its artifacts exactly
  as in an attended run, and the first output shows each answer with what it rests on. A "no"
  with nothing behind it is an exemption, not a check.

The skill's own file says what else the override skips and what it never skips.

## Record the head

Whenever the skill the chain runs hands back an open PR, read its head: the `sha` of "Read a pull
request" in `github-rest.md`. A failed read leaves `head_sha` empty, which stops every merge of it.
Write `branch`, `pr_number` and `head_sha` to the item's row
in the run notes. That is the first hand-back, and every later call to that skill on the same item,
since the skill may have pushed.

**Before calling the skill again on an item that already has a `head_sha`** (a resume), run
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" resume --notes <run notes> --id <id> --base <base-branch>` first. Only `OK resume open` (exit 0, the PR
open on the recorded head) lets the skill run again. A different head means someone else pushed: do
not call the skill, and the reason is `head moved since review`, as exit 1 prints it. Its other
outcomes (`OK resume merged`, `PR closed without merging`, `recorded PR not found`, `not opened by
this chain`, `wrong base (<base>)`, `merged at a head this run did not check`, exit 2) also stop
the call; the skill's own resume step says what each means. **After `OK resume merged`, run step 3 of
"Merge, then confirm it landed" once for that item,** because a run that stopped between the merge and
the deletion left the branch on GitHub and no note of it.

`head_sha` is the commit the item's review and full test gate must cover. **Between hand-backs,
nothing updates it except a fix the orchestrator itself commits to `<branch>`,** and only once all
three checks below pass. After the push, run
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" fix-pushed --notes <run notes> --id <id>`, which makes them:

- `git rev-parse HEAD` must differ from the row's current `head_sha`. The same value means no commit was made (a hook rejected it, or nothing was staged).
- `git status --porcelain -- . ':(exclude)cla.io/retro'` must be empty. Anything listed is part of
  the fix that is not in the commit, which every later test would still see on disk.
- `git rev-parse HEAD` must equal `git ls-remote origin <branch>`.

The first two failing → the reason is `fix not committed`. The third failing → `push not verified`.
Exit 1 prints that reason; exit 2 is `chain check could not run: <first line>`. All three pass (exit 0) → write
the commit its first line names as the new `head_sha`.

A commit anyone else pushes — the user, a bot, another session — leaves `head_sha` behind, so the
pre-merge checks refuse that PR as `head moved`. **A resume never merges a moved head:** a PR whose
head differs from its recorded `head_sha` is left open as `head moved since review`, and one with no
recorded `head_sha` (the run notes were lost) as `head unverifiable (ledger lost)`. Both are the
user's to review and merge by hand.

## Pre-merge checks (every merge)

Run them in this order. The local gate runs before GitHub's merge state is read, because remote
checks are usually still running right after a push. A PR that turns out `dirty` at step 6
runs the step 3 test gate again on the resolved tree. A skill may run checks of its own first. `/cla:autopilot` alone
replaces step 3 with "The test gate before a merge" in its own `SKILL.md`.

**Spec proof, warn only.** Each time step 3, or the gate that replaces it, lets the merge go on, and
before step 4, in a repo with an `openspec/` folder, run
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/check_spec_proof.py" --root <the checkout step 1 checked> --base origin/<base-branch>`.
No `openspec/` folder → skip it and say nothing. It only reads: it reports changed requirements no
test or manual note proves, and other defects in the specs.

Keep the result in the run notes, in a `## Spec proof` section after every other section, under one
`### <id>` heading per item. **Never put it in the item's table row, because a `|` in it would split
the row and `chain_check.py` could then not confirm the merge.** Each run replaces what is under that
item's heading:
- Exit 0 → remove the item's heading and what is under it, and say nothing.
- Exit 1 with a `PROBLEM` line → print and write `spec proof: <n> problems` and those lines.
- Any other exit, or exit 1 with no `PROBLEM` line → print and write
  `spec proof: not checked: <last non-empty stderr line>`. Never call the specs clean, because
  nobody knows whether they are.

Whatever the exit, go on to step 4: a missing proof is a gap in the record, not a failed test. The
run's last report, a halt's included, lists every `## Spec proof` entry with its lines, whether or
not that item merged.

1. **The PR is this chain's and open on the recorded head, and so is the checkout.** Run
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" before-merge --notes <run notes> --id <id> --base <base-branch>`. Exit 0 →
   continue. Exit 1 → do not merge; the reason is the one its first line prints. Exit 2 → do not
   merge; the reason is `chain check could not run: <first line>`. It checks, and names the first that fails:
   - The row records a `head_sha`. None → `head unverifiable (ledger lost)`.
   - The PR's head branch is `<branch>` on this repository, not a fork, since the chain only
     merges a PR it opened and recorded: otherwise `not opened by this chain`. Its base is
     `<base-branch>`: otherwise `wrong base (<base>)`.
     Known limitation: in a fork workflow (`gh` resolves PRs on an `upstream` remote while the
     branch is pushed to a fork), every PR reads as from a fork, so every merge stops as `not
     opened by this chain`. The chain does not support that layout; its PRs are left open for the
     user to merge by hand.
   - `state` must be `OPEN`, or the reason is `not open (state <state>)`. The PR's head must equal `head_sha`; a different head means commits nobody tested
     or reviewed here, so do not merge, and the reason is `head moved`. The remote's
     `refs/heads/<branch>` (`git ls-remote`) must equal `head_sha` too, for the same reason.
   - `git rev-parse HEAD` must equal `head_sha`, or the reason is `local head mismatch`.
   - `git status --porcelain -- . ':(exclude)cla.io/retro'` must be empty; anything listed would be tested by the gate below without being part of the merge, so do not merge; the reason is `uncommitted changes`.
2. **A local head mismatch gets one more try.** When the only `PROBLEM` line is `local-head`, run
   `git checkout <branch>`, then `git pull`, then step 1's command once more. Still not exit 0 → do
   not merge, with the reason it prints.
3. **The full Test gate is green on `head_sha`.** Every merge of a PR that changes source needs this,
   because review fixes are committed after the item's own Test phase. **The paths the PR changes
   are the ones `git diff --name-only --no-renames origin/<base-branch>...<head_sha>` prints after
   `git fetch origin <base-branch>`, never the working tree, because step 1 left the tree clean and
   a list read from it is always empty.** `--no-renames` lists both sides of a moved file. Both arms
   below that read the PR's paths, the no-test-commands arm and the no-source arm, read this list.
   **A failed fetch, a failed diff or an empty list counts as changing source, because a list read
   against a stale base, or not read at all, does not show that the PR changes no source.** Read the
   list first: a PR that changes no source-affecting path takes the no-source arm without running
   the gate. Source-affecting is as `/cla:lite-pr`'s Test phase defines it, so a Markdown or other
   docs file that phase's check sends to the gate counts as source.
   Otherwise run the full gate the skill names, from
   `cla.io/project-facts.md`. A green run this session on exactly `head_sha`, with the tree
   unchanged since, counts. Under `Full gate: final-commit-only` in `cla.io/project-facts.md`, the
   item's own Test phase ran smoke and touched tests only and then one full gate after Archive, and
   its Handoff Test row names that run's commit `<gated>` (`full gate: green|red on <gated>`), which the
   calling skill, on reading that Handoff report, recorded as `gated_sha` with its result in the item's run-notes row; read
   them from the notes, not from context. A missing record runs the gate. That run is reused, not
   repeated, when either holds:
   - `<gated>` equals `head_sha`; or
   - `git log --format=%s <gated>..<head_sha>` lists only `docs: TODO.md` and `chore: spec-to-pr run log`, each at most once, and `git diff --name-only <gated>..<head_sha>` names only `TODO.md` and the run-log path Handoff stages (`cla.io/retro/spec-to-pr-runs.jsonl`).

   The allowance for those two commits is void when the full gate may read `TODO.md` or the run log: a gate command in `cla.io/project-facts.md` that names `TODO.md`, a Markdown linter or a `*.md` glob, or a wrapper whose contents this step does not read (a `make` target, a script). Unknown means run the gate. This is deliberately stricter than the docs-only check, because it reuses an earlier green run instead of judging a fresh one. A recorded red result means do not merge, and do not run the gate again. A non-zero exit from the `git log` or `git diff` above runs the gate. Any other case runs the gate here.
   - Green → continue.
   - Red → do not merge; the reason is `full gate red: <failing check>`. Do not re-run it hoping
     for green. A flaky gate is a finding for the user, not a retry.
   - `cla.io/project-facts.md` names no test commands and the PR changes source (a source-affecting path, as `/cla:lite-pr`'s Test phase defines them, on the list above, or any case that counts as changing source) → do not merge; the reason is `full gate unavailable`. A merge cannot treat this as a warning, because nothing would have tested the merged code.
   - The list above was read after a successful fetch and diff, is not empty, and holds no
     source-affecting path → nothing to gate. Record
     `gate skipped: no source-affecting paths` beside the status and continue.
4. **Remote checks have finished.** Start this as `Bash(run_in_background: true)`:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/pr_checks.py" --commit <head_sha>
   ```

   It reads the commit's check runs and statuses and waits for unfinished ones, 15 minutes at most,
   so it needs no watchdog. A completion notification wakes the session, so do not poll.
   - Exit 0 → every check passed or was skipped, or the commit has none (GitHub starts none for a
     conflicting PR, so step 6 catches a conflict); continue.
   - Exit 1 → do not merge; the reason is the one its first line prints, `checks not green` or
     `checks still pending`.
   - Exit 2, or any other code → do not merge; the reason is `checks not readable: <first line>`.
5. **Does the base branch require a merge queue?** Read its rules (write a `/` in the branch name as `%2F`):

   ```
   gh api --hostname <host> -X GET repos/<owner>/<repo>/rules/branches/<base-branch> -f per_page=100 --jq "map(.type)"
   ```

   A list of 100 is a full page: read on with `-f page=2`. Take the first that matches:
   - `merge_queue` is in the list → a queue is required.
   - The whole list was read and does not hold it → no queue is required.
   - HTTP 403 whose message says the repository's plan lacks this feature → no queue is required,
     because a queue needs the same feature.
   - Anything else → do not merge; the reason is `merge queue could not be checked: <first line of the error>`.
6. **GitHub's merge state allows the merge.** Read it last, right before the merge call, because the
   REST merge call may go through where GitHub holds a pull request back:

   ```
   gh api --hostname <host> repos/<owner>/<repo>/pulls/<pr> --jq .mergeable_state
   ```
   - `clean` or `has_hooks` → proceed.
   - `blocked` → where step 5 found a required queue, proceed: the queue applies the branch's rules
     itself, and GitHub may report `blocked` only because direct merging is off. Elsewhere the reason
     is `blocked by branch protection`, even when the signed-in user could bypass the rule.
   - `behind` → the reason is `branch behind its base`: the branch's rules want it up to date first.
   - `dirty` → the reason is `conflicts`. Never rebase or force-push to clear it: that rewrites the
     code that was tested and reviewed. Whether to resolve it with a merge commit is the skill's
     call; its own file says.
   - `unstable` → the reason is `checks not green`.
   - `draft` → the reason is `draft`.
   - `unknown` → GitHub has not computed it yet. Wait once with
     `python3 -c "import time; time.sleep(15)"` (`_shared/references/turn-liveness.md` "A watchdog"
     says why `python3`), then query again. Still `unknown` → the reason is
     `mergeability unknown`.
   - A failed read, or any other value → do not merge; the reason is `mergeability unknown: <the value or the first line of the error>`.

## Merge, then confirm it landed

Each time a skill asks the user whether to merge a PR, the question names the base branch and the PR title.

Both calls pass the checked head as `sha`, so GitHub refuses the merge if the branch moved after the
checks. **Step 5 decides which one, and it is made once.**

No queue required:

```
ALLOW_PR_MERGE=1 gh api --hostname <host> -X PUT repos/<owner>/<repo>/pulls/<pr>/merge -f sha=<head_sha> -f merge_method=squash
```

A queue required. This call can only add the PR to the queue, never merge it directly. Save its
answer, an error answer included, to `<merge-answer>`, a file in the session scratchpad named for this
PR (`merge-answer-<pr>.json`), because an earlier PR's answer would be read as this one's:

```
ALLOW_PR_MERGE=1 gh api --hostname <host> -X PUT repos/<owner>/<repo>/pulls/<pr>/merge-async -f sha=<head_sha> -f merge_action=merge_queue > <merge-answer>
```

**Prefix `ALLOW_PR_MERGE=1` to that one command, and export nothing.** `ask-destructive-git.py`
prompts on every merge, because a hook cannot tell an authorized merge from one an agent
assumed (two unrequested merges once shipped that way). A chain is the exception: the user confirmed
the plan that authorizes this merge, and a prompt in an unattended run would hang it. Never set
`ALLOW_DESTRUCTIVE_GIT=1`, here or to get any later step through (a `branch -D` included), because it
also disarms the force-push, `reset --hard` and branch-force-delete checks.

**An exit code of 0 does not prove a merge.** A queue only takes the PR in, and `merge-async` works in the background. Confirm it:

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" after-merge --notes <run notes> --id <id> --base <base-branch>`, with `--merge-response <merge-answer>` added after a `merge-async` call: it then follows a merge still pending for up to 90 seconds. The PR must be `MERGED` (exit 0), into `<base-branch>` at `head_sha`: a merge of any other head or into any other base is not this run's merge, and exit 1 names it (`merged at a head this run did not check`, `wrong base (<base>)`). A merged PR with no merge commit exits 2. Otherwise, after a merge call that succeeded:
   - Exit 1, `queued: merges later outside this run` (the PR joined a merge queue, or auto-merge is on) → that is the reason. It is not merged now, so it does not count as merged, and its branch is not deleted; the skill's final report says plainly that it will merge on its own. Do not disable it: the repo chose it.
   - Any other exit 1 → the reason is `merge not confirmed (state <state>)` or `merge not confirmed (still pending)`, as its first line prints it. Exit 2 → `merge not confirmed: it may have merged or may still merge (<first line>)`: the item does not count as merged, and the final report asks the user to look at the PR.
2. `MERGED` is the fact. Write `status: merged` and `merge_commit: <the commit the first line names>` to the row now.
3. **Delete the merged branch on GitHub**, only once the merge is confirmed (`after-merge` exited 0, or
   a resume printed `OK resume merged`), because a queued or unconfirmed PR still needs its branch.
   First list the open PRs based on it, because GitHub closes them when it goes:

     ```
     gh api --hostname <host> -X GET repos/<owner>/<repo>/pulls -f state=open -f base=<branch> --jq "map({number,base:.base.ref})"
     ```

   An entry whose `base` is `<branch>` → keep the branch and record
   `branch kept: open PR #<n> is based on it`. A failed read, or entries with another base only → keep
   it too, as `branch not deleted: could not check for PRs based on it`. An empty list → then
   `git ls-remote origin refs/heads/<branch>`:
   - It prints `head_sha` → delete it, once:

     ```
     gh api --hostname <host> -X DELETE repos/<owner>/<repo>/git/refs/heads/<branch>
     ```
   - It exits 0 and prints nothing, or the deletion answers `Reference does not exist` → already gone.
   - It prints another commit → someone pushed after the merge: keep the branch and record
     `branch kept: newer commits` beside the merged status.
   - It failed, or GitHub refused the deletion (a cloud session does) → record
     `branch not deleted: <first line of the error>` beside the merged status and go on. The change
     is still merged; the final report names the branch.
4. **Bring the local base up to date.** In the primary clone: `git checkout <base-branch>`, then
   `git pull`, then confirm `git log --oneline -1` shows `merge_commit`. In a worktree, which cannot
   check out `<base-branch>`: `git fetch origin <base-branch>`, then
   `git log --oneline -1 origin/<base-branch>`. A failure here is not a merge failure: record
   `base not updated` beside the merged status and continue. The next item pulls again before it
   starts, and **a pull that fails there halts the run**, since every later item would branch off a
   stale base.

**In a worktree, the local `<base-branch>` ref goes stale after every merge.** Compare and diff
against `origin/<base-branch>`, after a fetch, never the local ref; a stale ref silently pads a diff
with every earlier item's files.

**Leave the local feature branch.** Nothing here deletes it; the skill's final report names it. Run no force or history-rewriting git mid-chain (`git branch -D`,
`git push --force`, `git reset --hard`): `ask-destructive-git.py` prompts on each, and an unattended
prompt stalls the chain until a human returns. `ALLOW_PR_MERGE=1` does not cover `branch -D`, by
design.

**The final report names every branch a merge left behind,** on GitHub (`branch not deleted`,
`branch kept`) or in the local clone (`git branch --list <branch>` prints it). Give each with the
command that removes it: for a local one `git branch -D <branch>`, all of them on one line; for one on
GitHub the `DELETE` call above with its values filled in, and the PR's link. Before the
command for one on GitHub say why it is still there: newer commits, an open PR that GitHub would close
with it, a check that did not run, or GitHub's refusal, and then that the user should look for both before running it. Run neither command here: a force-delete can lose
commits, so it is the user's.

### If the merge call fails

Check the PR before reading the error: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" after-merge --notes <run notes> --id <id> --base <base-branch>`, with `--merge-response <merge-answer>` only when this PR's `merge-async` command ran and wrote that file.
Exit 1 with `merged at a head this run did not check`, `wrong base (<base>)` or `head unverifiable
(ledger lost)` → the PR merged, but not as this run checked it: that is the reason, and the arms
below do not apply. Exit 0 (`MERGED`) means the merge happened and only its answer was lost: take the
confirmation steps above, from step 2. Exit 1 with `queued: merges later outside this run` → take that arm
above. Otherwise, take the first arm that matches:

- **The host runtime refused to run the command at all** → a tool-permission denial from the host, with no output from `gh` itself. This is the answer for the whole run. Do NOT hunt for a flag spelling that gets through; that is working around a safety gate, not configuring one. Append `merging stopped: host refused merge of <id>` to the run notes header. The reason for this item is `merge refused`; every later merge this run is skipped without an attempt, with the reason `merge refused earlier in the run`. A fresh session drops that header line, because a refusal is a fact about the session that met it. Probing for this up front is not worth it: a probe that succeeds has merged something.
- **The plain call was refused and the message names a merge queue** → the queue is required by a rule step 5 could not see. Make the `merge-async` call above, once, and confirm it as any other.
- **GitHub answered either call with HTTP 403** (a cloud session that may not merge does), and the message names no rate limit. After `merge-async`, `<merge-answer>` then holds `"status": "403"` → GitHub's refusal is the answer for the whole run too, because the next PR meets the same one. Append `merging stopped: GitHub refused merge of <id>: <message>` to the run notes header; the reason is `merge refused: <message>`, and later merges are skipped as in the first arm. Make no other merge call, the other of the two included.
- **The answer was lost** (a dropped connection, a 5xx, an empty `<merge-answer>`), or GitHub gave no 4xx answer to the call and `after-merge` exited 2 with an `UNCHECKED gh` line → the merge may have happened, or may still happen from the queue. The reason is `merge not confirmed: it may have merged or may still merge (<first line>)`, and the final report asks the user to look at the PR. It does **not** set `merging stopped`. Do not make the call again.
- **Any other error** → the reason is `merge error: <first line of the error>`, or the `merge not confirmed` line `after-merge` printed where the answer was a merge result (its `status` is `pending`, `merged`, `enqueued` or `failed`; an error answer carries the HTTP code there). That covers a head that moved after the checks (HTTP 409), a conflict, a failing required check, a rate limit (HTTP 429, or a 403 that names one) and a disallowed merge method (405). It does **not** set `merging stopped`: it is about this PR or this moment. Do not make the call again.

## A fix needed after a merge

Never push a fix to `<base-branch>`. The `pre-push` hook refuses it where installed, and a chain does
not rely on that. Open a small follow-up branch and PR (`fix/<item>-review-followups` or similar),
record its head, and merge it through the same checks above.
