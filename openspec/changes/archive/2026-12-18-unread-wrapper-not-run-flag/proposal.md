## Why

When the Bash dispatcher cannot read every body a shell wrapper hands to another shell (`bash -c`,
`eval`, `pwsh -Command`, ...) — the reading raised, stopped at a cap, went past the wrapper depth,
or the command plus its bodies passed the scan limit — it asks, because part of what the wrapper
runs went unchecked. It does not raise its `GUARD_NOT_RUN` flag for that ask.

The Copilot CLI adapter reads that flag, not the reason's words, to tell a call no guard fully
checked from one a guard checked and asked about: a flagged call is denied (copilot-cli "Copilot
hook failures have an explicit policy"). So on Copilot an unread wrapper body stays an ask, while
the same unchecked parts left by a guard that declares itself wrongly are denied. The one-dispatcher
change recorded this as a pre-existing Important finding and left it, since fixing it changes a
Copilot decision.

Budget: protected

## What Changes

- `run_dispatch()` returns the not-run flag as true when the wrapper-parts reader reported
  something it could not read, as it already does for an enforcing guard that could not run and
  for a misdeclared guard. Each dispatcher's `main()` sets `GUARD_NOT_RUN` from it, unchanged.
- In Claude Code nothing changes: the call asked before and asks with the same reason. Only the
  flag, which Claude Code never reads, differs.
- In Copilot CLI such a command is denied instead of asked, with the dispatcher's reason.
- The comments that say what the flag means (both dispatchers, the adapter, `run_dispatch`'s
  docstring) name all three causes.
- The oversize-command ask (no guard ran at all) keeps no flag and stays an ask on Copilot: it is
  the adapter's one named exception, unchanged here.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `copilot-cli`: "Copilot hook failures have an explicit policy" gains the unread-wrapper case.

## Impact

`hooks/_dispatch_lib.py`, both dispatchers and `hooks/copilot-pretooluse.py` (comments), the
plugin README's Copilot CLI hook caveats, the hook tests, the `plugin-tests/mutants/hooks/`
batches for the dispatch loop and the adapter, `TODO.md`.
