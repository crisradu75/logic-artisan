# Proposal

## Why

`/cla:lite-pr`, the default path, leaves no run record, and a `/cla:spec-to-pr` record says neither how long the run took nor what its agents cost. So the retro sees only the minority path, and nobody can check a speed or cost change against past runs.

Neither skill merges. A person who merges a single pull request by hand does it with no check that its head is still the commit the run reviewed and tested. The chain skills have that check; a single run cannot reach it.

## What Changes

- `/cla:lite-pr` appends one counts-only record per opened pull request to `cla.io/retro/lite-pr-runs.jsonl` and commits it on that pull request's branch.
- Both ledgers accept a start time, from which the writer works out the wall minutes, and token counts by source. Older records stay valid.
- `/cla:spec-to-pr-retro` reports time and tokens for the runs that recorded them, and a short summary of the lite ledger. With only older records its output does not change.
- `/cla:cla-setup` creates the lite ledger and stops listing it as retired.
- `--merge`, on both skills, merges the run's own pull request after a clean run, a full gate on the final commit and the checks a chain runs. The user answers the merge prompt. It is refused together with `--unattended`.
- `/cla:lite-pr` reads its flags at either end of the description, not only the front.
- A run ledger counts as docs when a skill decides whether a change needs the test gate, because every lite run now commits a line to one.

Budget: protected

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `run-ledgers`: the lite record, time and tokens, and what the retro shows of them; the writer's refusal now names two ledgers.
- `change-workflow`: the `--merge` step, for both skills.
- `lite-change-workflow`: where flags are read.
- `skill-interfaces`: a chain never passes `--merge`.

## Impact

Shipped: `lib/log_run.py`, the retro's aggregator, `lite-pr`, `spec-to-pr`, `cla-setup`, one line each in the three chain skills, and a new shared reference. No hook, permission pattern or dependency changes.

## Risks noted

- Two lite pull requests open at once both append to the same file, so the second to merge can show a conflict there. `/cla:spec-to-pr` already has this. The fix is to keep both lines, and `/cla:multi-lite`'s report says so.
- Repos that kept the lite ledger from before it was retired hold lines in an older shape. The reader skips and counts them.
- Nothing here has merged a real pull request yet: the merge step is prose, and its checks are the chain's own script.

## Open questions

None.
