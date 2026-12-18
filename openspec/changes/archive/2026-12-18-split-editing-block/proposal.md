## Why

Slot 3 of the shared sub-agent brief sends "the read-only block" to every dispatch except a diff
reviewer. That block forbids editing a file directly, yet the implement delegate, the Revise fix
delegate and the proposal-authoring agents exist to edit files. Their only licence is a slot-2
grant the block itself does not mention, so every builder and fix brief contradicts itself. A
delegate that obeys the block does nothing; one that ignores it has learned that the block is
optional, including its bans on reverts that destroy uncommitted work.

## What Changes

- Owner decision (2026-12-18): split the rule.
  - Read-only dispatches (reviewers, fact-gatherers, analysis agents, verdict seconding) keep the
    read-only block, unchanged in meaning.
  - Dispatches that build or fix get a new, narrower **editing block**: change only the files the
    brief's scope names as the agent's own (slot 3 names what it must not touch); never revert,
    restore, reset, stash, switch or check out, and never `git checkout -- <path>`, because the tree
    may hold uncommitted work; commit or push only if the brief grants it. It keeps the reason
    clause, the ~344-insertion incident, the process, cache and scratchpad-mutation rules.
- `subagent-brief-read-only.md` states which dispatch gets which of the three texts (diff-review
  rule, read-only block, editing block), and slot 3 of `subagent-brief.md` says the same.
- Every brief writer that dispatches a builder or fixer cites the editing block: the implement
  delegate, the Revise fix delegate (through `subagent-brief-fix.md`), multi-spec's authoring
  agent, and the escalate-up Propose authoring agent. Read-only dispatchers (review-change's three
  injections, verdict seconding) keep the read-only block.
- Tests pin both blocks and which writer cites which; the INT-CAP evidence pins are tightened.
- `docs/rule-ledger.md`, `docs/evidence.md`, `CHANGELOG.md` and `TODO.md` are updated.

No protected rule is weakened: the editing block keeps every repository-state ban of the read-only
block except editing the agent's own named files, which a builder must do.

Budget: protected

## Risks noted

- A dispatcher not found by the grep keeps sending the read-only block to a builder: the old
  contradiction, no new loss.
- A scope written as a broad directory lets a builder edit more than intended; slot 1 already
  requires exact paths.

## Capabilities

### Modified Capabilities

- `change-workflow`: two added requirements, one for helpers that build or fix and one for helpers
  that only read.

## Impact

Shipped: `skills/_shared/references/subagent-brief-read-only.md`, `subagent-brief.md`,
`subagent-brief-fix.md`, `model-routing.md`, `_shared/README.md`,
`skills/spec-to-pr/references/implement-delegate.md`, `revise.md`,
`skills/multi-spec/references/authoring-brief.md`. Tests under `plugin-tests/tests/consistency/`.
Docs: `docs/rule-ledger.md`, `docs/evidence.md`, `CHANGELOG.md`, `TODO.md`. No hook changes.
