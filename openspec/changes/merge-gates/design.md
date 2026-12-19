## Context

Triggers: a cross-cutting change (`chain-merge.md` is followed by `multi-lite`, `multi-pr` and, apart
from step 3, `autopilot`) and a merge-safety rule in a protected area (shipped to other repos). The
owner settled the path list, the failed-fetch rule and multi-lite's conflict rule; this file records
the remaining choices and what was rejected.

## Decisions

### The chains read the PR's paths from its diff against the fetched remote base

Chain-merge step 3 states the list itself: the paths
`git diff --name-only --no-renames origin/<base-branch>...<head_sha>` prints after
`git fetch origin <base-branch>`, never the working tree. A failed fetch, a failed diff or an empty
list counts as changing source, so the full gate applies, with step 3's reuse of an earlier green
run and its never-re-run of a recorded red one unchanged. The no-test-commands arm (`full gate
unavailable`) uses the same list. Why: step 1 leaves the tree clean, so the working-tree list that
`/cla:lite-pr`'s Test phase reads is always empty and reads as docs-only. "Source-affecting" keeps
`/cla:lite-pr`'s meaning (any path not clearly docs).

- Rejected: the working tree (`git status --porcelain`). Empty after step 1, which is the defect.
- Rejected: `gh pr diff --name-only`. It lists the host's head, not the recorded `head_sha`.
- Rejected: the local `<base-branch>`. It goes stale in a worktree and pads the list.
- Rejected: a `chain_check.py` subcommand that prints the list. One command plus a sentence does it.

### A failed fetch forces the full run, in the chains and in autopilot

Autopilot's gate keeps its table; a failed fetch skips both the no-source row and the targeted row.
The sentence is reworded to "the paths `git diff ...` prints after `git fetch origin
<base-branch>`". Why: against a stale ref the diff can list files the PR did not change, so the
targeted row would test the wrong set.

- Rejected: take the targeted row on the stale list. It is still a green gate, but on files the PR
  may not have changed; the owner chose the full run.
- Rejected: leave the item open on a failed fetch. A transient network fault would block a PR the
  full run can clear.

### Autopilot's reviewer choice reads the gate's list

Step 5 keeps the risk call of "Review sizing by risk": `comment-analyzer` only for its "Low risk,
docs" row, with "docs" judged on the list "The test gate before a merge" names. A failed or empty
list never counts as docs, and high-risk prose still gets the high-risk reviewers. Why: one list for
both choices, and the sizing table stays the one source for reviewers.

- Rejected: a separate list for the reviewer. Two lists can disagree on the same PR.
- Rejected: `comment-analyzer` for any docs-only diff. It bypasses the high-risk row for prose that
  rewords a protected rule.

### Multi-lite leaves a conflicting PR open, with no rebase and no merge commit

Step 8's closing sentence names both, with the reason, and the status follows 8b: `open — conflicts`
for an independent candidate, `failed-merge — conflicts` with quarantine for one that must merge
before a later one.

- Rejected: resolve with a merge commit as `multi-pr` does. It adds unreviewed code to an unattended
  merge; the owner decided against it.
- Rejected: move the rule into chain-merge step 5. `multi-pr` resolves conflicts with a merge commit
  on purpose and re-gates the result.

### A lite-pr run with neither a PR nor a `Stopped:` line fails the candidate

The candidate is `failed — no pull request opened`, its downstream subtree is quarantined, and the
chain goes on. The reason is listed wherever multi-lite lists failure reasons: Phase 4's Failed
list, the ledger's status reasons and `SKILL.md`'s "A candidate fails by" list. Why: nothing reached the base, and step 3's clean-tree check already halts the run if
the failed push left the primary clone dirty.

- Rejected: halt the whole run. The base is untouched.
- Rejected: search GitHub for a PR on the branch. An unreported PR has no recorded head and could
  not merge anyway.

### Spec shape

`change-chains` gains one requirement for both chains and swaps the multi-pr merge requirement for
a rewrite under a new heading; `small-change-chains` modifies three (the merge, the resume and the
failure) and adds the conflict rule; `autopilot` modifies the no-source requirement and adds the
failed-fetch one. In every rewrite the no-source exception attaches to the full-suite clause only,
never to the clean-tree or head checks.

- Rejected: fold the failed-fetch rule into autopilot's source requirement. Its three scenarios
  are at the limit, and the outcome is distinct.
- Rejected: MODIFIED for the multi-pr merge requirement. With the exception it is 522 characters;
  the config sends an over-limit rewrite to REMOVED plus ADDED.
- Rejected: leave the two head requirements as they are. They would still demand a full-suite run
  on a pull request the gate skips.

### Prose-only items

The dependents-skip reason, the path-list wording, the trigger phrase and the repeated file names
change no outcome a spec states, so they get no requirement. The dependents reason is already a
scenario of autopilot's "Dependents of an unmerged item are skipped"; its test gains the sentence.

- Rejected: drop the trigger list from multi-lite's description. `disable-model-invocation: true`
  means it never auto-fires, but the list still tells a reader how the skill is meant to be asked.

## Risks / Trade-offs

- [The full run costs more after a failed fetch] → Only on a fetch failure, which is rare and
  usually transient.
- [Tests pin sentences, not behaviour] → Same as every skill-prose test here; each pinned sentence
  is the one the model follows.
