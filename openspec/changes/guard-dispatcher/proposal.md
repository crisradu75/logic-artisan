## Why

The one-dispatcher merge left follow-ups in the shared guard loop and the Copilot adapter
(issue #641), and the test-suite split left comments naming test files that no longer exist
(two items of issue #646). Two are real defects: a guard that calls `sys.exit()` while loading
ends the whole dispatcher, and a guard that prints anything after its ask loses the ask.

## What Changes

- A guard raising `SystemExit` at import is that guard's load failure, classed from its source,
  like any other load failure (`load_declared_hook`).
- A guard's ask is read from the first JSON object that holds one, so a second object or trailing
  text no longer drops it (`extract_ask`).
- A misdeclared guard asks, and raises `GUARD_NOT_RUN`, only when the command has wrapped parts it
  skipped; with none it is reported as context only. This is the one decision that changes, as the
  issue item asks: no shipped guard is misdeclared, and the wiring tests stop one shipping.
- The dispatcher's own asks (unread parts, an enforcing guard that could not run, a misdeclared
  guard) come before the guards' asks, so the output cap trims a guard's words first.
- The unused `run_hook_file` is removed; its tests and the cd guard's test use the loop's own
  loader.
- Comments: the Copilot adapter names the unread-wrapper ask beside the oversize ask as a
  deliberate ask-not-deny (settled owner decision); the `GUARD_NOT_RUN` comments and
  `run_dispatch`'s docstring name the misdeclared case; stale `test_hooks_wiring.py`,
  `test_check_spec_proof.py`, `test_ask_destructive_git.py` and `test_dispatch.py` names are
  corrected in shipped comments and the `mutants/hooks/` docstrings; moved mutant anchors follow.
- Tests close the listed gaps: source-reader last-wins, `extract_context` on non-dict input, the
  dispatcher's own firing-log entry, an enforcing guard crashing on a part under a spent budget,
  and run counts for the command-only guards. The source pin `test_dispatcher_caps_its_output` goes;
  the flooded-call and flooded-block tests cover the cap by behaviour.

Skipped: none of the listed items.

No spec delta (`skip_specs: true`): the `sys.exit()` fix brings the code in line with the existing
guard-hooks requirement "A guard that could not run asks first"; the other changes touch no
specified outcome.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`hooks/_dispatch_lib.py`, both `dispatch-*-pretooluse.py`, `hooks/copilot-pretooluse.py`, one
comment in `check_spec_proof.py`; hook tests and mutant batches under `plugin-tests/`;
`CHANGELOG.md`, `DEVELOPER-GUIDE.md`.
