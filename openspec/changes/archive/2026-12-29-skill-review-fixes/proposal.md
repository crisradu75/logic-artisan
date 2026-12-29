## Why

The project review of 2026-12-29 found that plain requests reach the heavy path, that the two paths
disagree on when the test gate may be skipped, and that every session and subagent loads rules only
an orchestrator uses (the open issue on the economy rules file).

Budget: protected

## What Changes

- **Triggers.** "Take this change to a PR" starts `lite-pr`, the documented default; `spec-to-pr`
  keeps the OpenSpec wording. `diagnose` drops the bare words "bug", "regression" and "flaky".
  `multi-lite` and `multi-pr`, which only a typed command starts, list no spoken trigger. The root
  README states the protected-area criterion instead of small against big.
- **One rule for skipping the test gate.** A shared reference defines a source-affecting path; both
  Test phases read it. On the full path a Markdown-only change the gate reads is now tested.
- **The economy rules are split.** `cla-setup` writes a short always-loaded file and a second file
  an agent reads before it orchestrates. The "Opus" line defers to a skill's routing table.
- **Small fixes.** `shape-decision` names the one write it makes before the yes; the seeded feedback
  inbox has a neutral title; `new-worktree` drops an undefined placeholder.
- **Layout.** The chain cleanup reference moves to the shared folder, and the files that stay with
  their owner are recorded there.

**Left out:**
- Moving the setup stamp script: it loads the rules renderer from its own folder, so it stays and
  is recorded as an exception.
- The review's note on the change-budget sentence: not reproduced; the default budget is seeded.
- Folding `multi-lite` into `autopilot`: its own decision.

## Capabilities

### Modified Capabilities

- `cla-setup`: two rules files, the stamp covers both.
- `change-workflow`: one rule for skipping the test gate.
- `plugin-distribution`: a release checks both rules files before it refreshes the stamp.

## Impact

Shipped skill text and one shipped script. A repo picks up the split by running `/cla:cla-setup`
again. No guard hook changes.
