# Proposal

## Why

A cloud session refuses the GraphQL calls behind `gh pr` and `gh repo`. There the resume probe reports "no pull request" when it could not look, so a resumed run can redo finished work or open a second pull request; the chain checks cannot answer at all; and the stacked pull request warning says nothing. This is the second of three pull requests, after `guard-rest-merges` and before the skill text.

## What Changes

- One shared reader makes every GitHub read of the resume probe, the chain check and the stacked pull request warning through `gh api`, on the repository and host `gh` resolves.
- **Resume:** when GitHub cannot be checked, the probe exits 2 with no phase state, and the `/cla:spec-to-pr` resume step stops. Both change together.
- **Chain check:** the same verdicts from REST. An unclear answer exits 2. `after-merge` gains `--merge-response <file>`, the saved answer of a `merge-async` call, so it can follow a background merge and report a queued one.
- **Checks reader:** a new script, `pr_checks.py`, reads and waits for a commit's check runs and statuses.
- **Stacked warning:** it says "could not check" instead of staying silent, and also recognises a branch deleted by a separate `gh api` call. It never blocks.

Not in this change: skill text other than the resume step. `chain-merge.md` starts using `pr_checks.py` and `--merge-response` in the third pull request; until then its `gh pr` commands work as today.

Budget: protected

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `change-workflow`: two added requirements on resuming.
- `change-chains`: the merge confirmation also covers a merge queue; six added requirements on unclear answers, background merges and checks.
- `guard-warnings`: the stacked warning covers the API deletion; one added requirement for a check that could not run.
- `plugin-distribution`: three added requirements on how shipped scripts read GitHub.

## Impact

Shipped files: `probe_state.py`, `chain_check.py`, `warn-stacked-pr-merge.py`, the `/cla:spec-to-pr` resume step, and two new files in `_shared/scripts/`. No new dependency.

## Risks noted

- `merge-async` is untried: its answers are specified from GitHub's published API description, not from a real merge.
- Resuming offline now stops where it used to go on. A checkout with no git remote still goes on, because it can have no pull request; one whose remotes are not on GitHub stops.
- A cancelled check run that a newer run of the same name replaced can still read as not green. That stops a merge; it never lets one through.
- The stacked warning does not read `git push origin --delete`; the third pull request moves the chain step that uses it to `gh api`.
- The stacked warning reads `--repo`, `GH_REPO=` and a branch or address target on `gh pr merge` (added in review); options between `gh` and `merge` stay a stated miss.

## Open questions

None.
