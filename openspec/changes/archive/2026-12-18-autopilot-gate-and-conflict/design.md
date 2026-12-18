## Context

Trigger: real ambiguity in a merge-safety rule (a protected area). The owner settled both questions;
this file records the wording choices and what was rejected.

## Decisions

### A docs-only pull request merges on a clean review

The table row says the gate does not hold the merge back, and the sentence below splits into two:
one for a pull request that changes no source-affecting path, one for a pull request that changes
source. Why: the old single sentence named no case, so it read as covering both rows.

- Rejected: a docs-only pull request never merges unattended. The owner decided otherwise, and
  `chain-merge.md` step 3 already continues on `gate skipped`.
- Rejected: run the full gate on a docs-only pull request anyway. It costs a full run for a diff
  the Test phase defines as not affecting the build.
- Rejected: delete "not a pass". It still guards a source change in a repo with no test commands.

### The gate reads the PR's diff, and an unreadable list counts as source

The gate runs on a clean tree, so the Test phase's working-tree path list would be empty and read as
docs-only. The gate names `git diff --name-only --no-renames` against `origin/<base-branch>` after a
fetch instead; a failed command or an empty list counts as changing source. Why: an empty list now
leads to a merge, so it must never pass for docs-only.

- Rejected: diff against the local `<base-branch>`. It goes stale in a worktree and pads the list
  with earlier items' files (the shared chain-merge reference forbids it).
- Rejected: rename detection on. A file moved out of a source folder lists only its new path.

- Rejected: `gh pr diff --name-only`. It lists the PR's head on the host, not the recorded
  `head_sha` the gate runs on.

### Two ADDED requirements, the existing gate requirement unchanged

Why: the existing heading is scoped to a pull request that changes source, so the docs-only case is
a separate outcome, and a MODIFIED block would carry the whole live requirement for no gain.

- Rejected: add a docs-only scenario to the existing requirement. Its sentence speaks only of a pull
  request that changes source, so the scenario would state an outcome its requirement does not.

### A conflicting pull request is left open, not rebased

The sentence keeps "left open too, not rebased", gains its reason (a rebase changes the code that
was reviewed and tested), names the `conflicts` reason recorded in its row, and says its dependents
are skipped, which step 1 of "Each item" already does.

- Rejected: resolve the conflict with a merge commit, as `chain-merge.md` lets a skill choose. It
  adds unreviewed code to an unattended merge.
- Rejected: edit `chain-merge.md` or `multi-lite`. Both already state the same rule.
