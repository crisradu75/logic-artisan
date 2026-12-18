## Why

The review of the `autopilot` spec left two gaps in `/cla:autopilot`'s merge rules, both recorded
as Important in `TODO.md`:

- "The test gate before a merge" records a pull request that changes no source-affecting path as
  `gate skipped: no source-affecting paths`, then says "A gate with nothing to run is not a pass".
  Read one way, a docs-only pull request merges; read the other, it never can. The spec leaves it
  open.
- The skill says "A conflicting PR is left open too, not rebased", but no requirement or test pins
  it, so a rewrite could drop it unnoticed.

## What Changes

- **Owner decision:** a pull request that changes no source-affecting path merges once its review
  is clean and every other merge check passes, with `gate skipped: no source-affecting paths`
  recorded. "Not a pass" applies only to a pull request that changes source and whose gate has
  nothing to run (the "repo names no test commands" row). The table row and the sentence under it
  are reworded so neither can be read the other way. The gate names its path list (the PR's diff
  against the fetched remote base, since the tree is clean when it runs), an unreadable or empty
  list counts as changing source, and the end report shows the `gate skipped` note beside a
  merged item.
- **Owner decision:** a pull request that conflicts with the base is left open, not rebased, with
  the reason in its row, and its dependents are skipped. The skill's sentence gains the reason, the
  row, and that a merge commit does not resolve it either; dependents are already skipped by
  step 1 of "Each item" ("anything it depends on did not merge").
- Two ADDED requirements in the `autopilot` spec, each pinned by a test in
  `plugin-tests/tests/skills/autopilot/`. The existing gate test is updated to the new wording.
- `/cla:multi-lite` and `_shared/references/chain-merge.md` already state both rules the same way
  (chain-merge step 3 records `gate skipped` and continues; step 5 and multi-lite's candidate loop
  never rebase a `conflicts` PR), so they are not edited.
- Two `docs/rule-ledger.md` lines under `skills/autopilot/SKILL.md`; a CHANGELOG entry; the two
  `TODO.md` lines removed.

Every other autopilot rule keeps its meaning. No change to `hooks/` or the brief-writer files.

Budget: protected

## Capabilities

### Modified Capabilities

- `autopilot`: two added requirements, the docs-only merge and the conflicting pull request.

## Impact

Shipped: `skills/autopilot/SKILL.md`. Tests: `plugin-tests/tests/skills/autopilot/`. Docs:
`docs/rule-ledger.md`, `CHANGELOG.md`, `TODO.md`.
