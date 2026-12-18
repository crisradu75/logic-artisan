## Why

The two PreToolUse dispatchers (`hooks/dispatch-bash-pretooluse.py`, `hooks/dispatch-edit-write-pretooluse.py`)
each carry their own copy of the run loop, and the copies have drifted:

- The Edit/Write dispatcher reads a guard's stdout `additionalContext` and forwards it; the Bash one
  ignores it, so a Bash guard that warned that way would reach nobody.
- The Edit/Write dispatcher names the warning checks it skipped for time when a later guard blocks;
  the Bash one does not.

Adding a guard means editing up to five lists across two files (`_HOOK_FILES`, `_ADVISORY_HOOKS`,
`_BEST_EFFORT_HOOKS`, `_READS_COMMAND_ONLY`, and `HOOK_WORST_CASE_SECONDS` in `_dispatch_lib.py`),
and long history comments are copied in both dispatchers.

Budget: protected

## What Changes

- Each dispatched guard declares, in its own file, `HOOK_CLASS` (`block`, `ask` or `warn`, the three
  severities the developer guide's guard table already uses), `HOOK_WORST_CASE_SECONDS`, and the
  optional flags `HOOK_BEST_EFFORT` and `HOOK_READS_COMMAND_ONLY`.
- One shared `run_dispatch()` in `_dispatch_lib.py` runs the loop for both dispatchers. It reads
  the declarations as it loads each guard. Each dispatcher keeps only its ordered guard list, its
  `GUARD_NOT_RUN` flag, its fail-closed entry point and, for Bash, the size cap and wrapper reading.
- `HOOK_WORST_CASE_SECONDS` stops being a central table; `_dispatch_lib.py` holds the check that
  each declaration exists and is sane, and the wiring tests run that check over every guard.
- The drift resolves toward the Edit/Write dispatcher (design.md says why): both read a guard's
  stdout context and both name the skipped warning checks on a block.
- The history comments go (the copied "it used to ask for a non-zero exit" story in both
  dispatchers and in `_dispatch_lib.py`'s docstring); one `docs/evidence.md` section keeps it.

No guard changes what it decides. The hook tests, a byte-for-byte comparison of old and new
dispatcher output on the existing test inputs, and a mutation batch show it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `guard-hooks`: five requirements are added that pin what both dispatchers do when a guard cannot
  run, when time runs short, with a guard's warnings, and on a block.

## Impact

`hooks/_dispatch_lib.py`, both dispatchers, every dispatched guard (a declaration block, no logic
change), `hooks/_destructive_git_probes.py` (it read its 6 s budget from the central table at
import, so it now owns the constant), `plugin-tests/tests/hooks/` (wiring, dispatch, lib tests), the mutation batches that
anchored on moved text, `DEVELOPER-GUIDE.md` ("Adding a guard hook"), `cla.io/project-facts.md`
(the lockstep line), `docs/evidence.md`.
