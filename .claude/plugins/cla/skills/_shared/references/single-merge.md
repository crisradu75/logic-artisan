# single-merge — merging the one pull request a run opened

`/cla:lite-pr` and `/cla:spec-to-pr` follow this file only when the user passed `--merge`, once their
last commit is pushed and their report is printed. Without the flag, neither merges.

**The merge itself is `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`: read its
names and exit codes at the top, then "Record the head", "Pre-merge checks (every merge)", "Merge, then confirm it landed" and
"If the merge call fails", and follow them as written except where this file differs.** Its other
sections are for chains. Where it says "this chain", read "this run".

**A refusal ends the step.** Any check below that fails, or could not run, leaves the pull request open, because "could
not check" is never "safe to merge". Fix nothing here, and try nothing again beyond the retries the borrowed sections
themselves give (one for a local head mismatch, one for an `unknown` merge state), which still apply. Print the last line
of the run as `Merge: not merged — <reason>`, then the pull request's link and no merge command. A pull request that
turns out to be merged already takes its own line in §5 instead.

## 1. Is the run clean?

Take the first that holds as the reason:

- **A phase ended `warn` or `fail`,** by the status the run record carries → `<phase>: <its reason>`.
  A review that was skipped counts as `warn`.
- **A blocking finding is still open, or a rejected remedy is** → `open finding: <finding>`.
- **A blocking finding was deferred** → `deferred finding: <finding>`. Any entry under the report's "Deferred Known
  Issues" counts, whichever subsection holds it and even when every phase ended `ok`, because deferring closes a
  finding for the run while the defect is still in what would merge.
- **An earlier session ran this change's pull request review,** so this one never saw what it found →
  `earlier review not seen by this run`. Never infer that it was clean, because an open finding would merge.
- **The pull request does not target the repo's default branch** (a stacked child, `--pr-base`) →
  `stacked child: lands after its parent`, or `wrong base (<base>)` for any other branch.
- **`printenv ALLOW_PR_MERGE` prints a value** → `ALLOW_PR_MERGE is set in this session`, because the guard hook then
  skips the prompt that stands for the user's go-ahead. Exit 1 with nothing printed means it is not set. Do not unset
  it to get past this.
- **`printenv ALLOW_DESTRUCTIVE_GIT` prints a value** → `ALLOW_DESTRUCTIVE_GIT is set in this session`, because that
  override silences every git prompt of the guard hook, the merge prompt included. Do not unset it either.

## 2. The head, and the one-row notes file

`head_sha` is the full commit id `git rev-parse HEAD` printed right after this run's own last push.
**Never take it from GitHub or read it later, because a commit someone else pushed meanwhile would
then look like this run's.** This replaces reading the head in "Record the head"; the rest of that
section is about resumes and chain fixes and does not apply.

`chain_check.py` reads a run-notes table. Write one with the Write tool, outside the working tree (the
session scratchpad), named `single-merge-<pr>.md`, and pass its absolute path as `--notes`, with
`--id this-run`:

```
| id | status | branch | pr_number | head_sha | merge_commit |
|---|---|---|---|---|---|
| this-run | open | <branch> | <pr> | <head_sha> |  |
```

## 3. The checks

Run "Pre-merge checks (every merge)" in its order, with two differences:

- **Its step 3, the full test gate, always runs on `head_sha`, whatever the pull request changes.** The
  gate is this skill's own Test gate, smoke then full (or the `--test-cmd` command). Its arms that
  skip the gate for a change with no source, or reuse a run on an earlier commit, do not apply,
  because the user asked for this one merge and nobody else checks it. Only a green run this session
  on exactly `head_sha`, with the tree unchanged since, counts instead. No test commands named →
  `full gate unavailable`.
- **After that gate, in a repo with an `openspec/` folder,** run
  `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/check_spec_proof.py" --root <work tree> --base origin/<base branch>`.
  Any exit but 0 → `spec proof: <its first PROBLEM line, or the last stderr line>`.
  This replaces that section's "Spec proof, warn only": a chain warns and merges, while a single run
  leaves the pull request open.

## 4. The merge call

Print `Merge <PR title> into <base branch>?` on its own line, then make the call "Merge, then
confirm it landed" gives, **without its `ALLOW_PR_MERGE=1` prefix**. With the variable
and the wider override not set in the session either (§1), the guard hook then asks the user, and that answer is the go-ahead.

**Never set `ALLOW_PR_MERGE` for this merge, inline or exported, and never respell the call to avoid
the prompt, because in a single run nobody has confirmed the merge before it.** A chain sets it only
because its user approved a plan at the start. The hook's own message offers the prefix: do not take it.

The user declines → `declined at the merge prompt`. "If the merge call fails" applies to any other failure,
except that there is no notes header to write and no later merge to skip.

## 5. After it

Confirm it, delete the merged branch on GitHub and update the local base exactly as "Merge, then confirm it landed"
says. Then print the outcome as the run's last lines:

- `Merge: merged as <merge_commit>`, only when `after-merge` exited 0. A `queued` or `merge not
  confirmed` result is `Merge: not confirmed — <reason>`, with the link, and never "merged", because the pull request may
  still be open.
- `Merge: merged, but not as this run checked it — <reason>`, with the link, when `after-merge` exited 1 with
  `merged at a head this run did not check`, `wrong base (<base>)` or `head unverifiable (ledger lost)`, or when a check
  before the merge call gave `not open (state MERGED)`. Never report such a pull request as "not merged", because it
  has merged and the user needs to look at what landed. Delete no branch for it.
- Which branch the checkout is on now, any `base not updated`, and each branch left behind with
  the command that removes it, as that section words it.
- In a linked worktree: that it is still there, and that
  `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md`, "Before any removal, list what would be lost", says how to
  remove it. Remove nothing here.
- After `/cla:spec-to-pr`: the archive merged with the change, so nothing is left to archive.

The run record was committed before this step so that it merges with the pull request. It carries
no merge outcome, and a `--merge` in its `flags` means a merge was asked for, not that one happened.
