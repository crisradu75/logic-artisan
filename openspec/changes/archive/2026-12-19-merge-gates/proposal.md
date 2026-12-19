## Why

Issue #638 lists nine gaps in the merge gates of `/cla:autopilot`, the shared chain-merge steps and
`/cla:multi-lite`. One is a real hole: chain-merge step 3 skips the full test gate for a pull request
that "changes no source-affecting paths" without naming where that list comes from. `/cla:lite-pr`'s
Test phase reads it from `git status --porcelain`, which step 1's clean-tree check leaves empty, so on
the `multi-lite` and `multi-pr` merge path a source change could read as docs-only and merge untested.
The rest are wording gaps and one missing outcome in multi-lite's candidate loop.

## What Changes

- **Owner decision:** chain-merge step 3 reads the PR's paths from
  `git diff --name-only --no-renames origin/<base-branch>...<head_sha>` after
  `git fetch origin <base-branch>`. A failed fetch, a failed diff or an empty list counts as changing
  source, so the full gate runs.
- **Owner decision:** in autopilot's "The test gate before a merge" a failed fetch forces the full
  run, not the targeted row. The path-list sentence is reworded so the fetch does not read as the
  command that prints the paths.
- Autopilot step 5 picks `comment-analyzer` only for the sizing table's "Low risk, docs" row, judged
  on the same path list the gate reads; a failed or empty list never counts as docs. Step 1 of "Each
  item" records the skip reason in the item's row.
- **Owner decision:** multi-lite never rebases a `conflicts` PR, and never resolves it with a merge
  commit either, the same as autopilot.
- multi-lite's "Classify the outcome" gains an arm for a `/cla:lite-pr` run that ends with neither a
  PR nor a `Stopped:` line: the candidate fails as `no pull request opened` and its dependents are
  quarantined. The reason joins the Phase 4 Failed list, the ledger's status reasons and `SKILL.md`'s
  "A candidate fails by" list, and `SKILL.md`'s "full Test gate on the exact head" sentence names the
  no-source skip.
- Cheap edits: multi-lite's trigger phrase becomes 'work through these small fixes from my decisions
  doc', and `bootstrap-and-tracking.md` and multi-lite's `SKILL.md` name `candidate-loop.md` once per
  paragraph instead of after every quoted step title.
- Tests in `plugin-tests/tests/` pin each new sentence. Docs: rule ledger, CHANGELOG,
  DEVELOPER-GUIDE §6.

**Left out:**
- A Markdown-only PR still skips a gate that may read Markdown (a Markdown linter, a `*.md` glob).
  Pre-existing in `/cla:lite-pr`'s definition of docs, which every gate here borrows; changing it is
  its own decision.
- `/cla:autopilot` gets no status for a sub-skill run that ends with neither a PR nor a `Stopped:`
  line. Out of the issue's scope; the multi-lite arm is the model for a follow-up.
- `/cla:multi-pr` keeps resolving a `conflicts` PR with a merge commit. The owner decision covers
  multi-lite only, and chain-merge step 5 still leaves that choice to each skill.

Every issue item is otherwise in scope. No change to `hooks/`, to `chain_check.py` or to multi-pr's
files.

Budget: protected

## Capabilities

### Modified Capabilities

- `change-chains`: one added requirement, the chains' no-source gate skip and its path list; the
  multi-pr merge requirement is removed and re-added under a new heading with the no-source
  exception, since the rewrite would exceed the length limit.
- `small-change-chains`: "What a small-change chain merges" and "A resumed small-change chain merges
  only the head it checked" allow the no-source skip (the clean-tree check stays unconditional); "A
  failed small change skips its dependents" counts a run that opened no PR as failed; one added
  requirement, the conflicting PR.
- `autopilot`: "A pull request that changes no source is not held back by the test gate" counts a
  list read after a failed fetch as source; one added requirement, a failed fetch gets the full run.

## Impact

Shipped: `skills/_shared/references/chain-merge.md`, `skills/autopilot/SKILL.md`,
`skills/multi-lite/SKILL.md`, `skills/multi-lite/references/candidate-loop.md`,
`skills/multi-lite/references/bootstrap-and-tracking.md`,
`skills/multi-lite/references/phase4-and-log.md`. Tests: `plugin-tests/tests/consistency/`,
`plugin-tests/tests/skills/autopilot/`, `plugin-tests/tests/skills/multi-lite/`. Docs:
`docs/rule-ledger.md`, `CHANGELOG.md`, `DEVELOPER-GUIDE.md`.
