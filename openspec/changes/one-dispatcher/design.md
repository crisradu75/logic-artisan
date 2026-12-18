## Context

Trigger: cross-cutting change in a protected area (the guard hooks every installing repo runs).

## Decisions

### Each guard declares its own class and cost

`HOOK_CLASS` is `block`, `ask` or `warn`; `HOOK_WORST_CASE_SECONDS` is the guard's subprocess worst
case, a non-negative finite number no larger than the handler timeout (a bool is refused);
`HOOK_BEST_EFFORT` (only with `ask`) and `HOOK_READS_COMMAND_ONLY` default to false. A guard is
skippable under time pressure when its class is `warn` or it is best-effort, which is what
`_ADVISORY_HOOKS` and `_BEST_EFFORT_HOOKS` meant. All four are literal assignments at the top level,
so they can be read from the source of a guard that fails to load. `_destructive_git_probes.py`
keeps its 6 s probe budget as its own constant; a test pins it equal to the guard's declared cost.
- Rejected: a separate registry file. It is the central copy this change removes.
- Rejected: the class from the file-name prefix alone. It cannot say best-effort or command-only.

### One loop, `run_dispatch()`, in `_dispatch_lib.py`

It takes the dispatcher's file name (for the firing log), the ordered guard list, the input and,
for Bash, a reader of wrapper parts that it calls after starting the `Deadline`, so reading parts
still counts against the budget. It loads each guard, reads its declarations, decides skip or run,
runs it on the input and (unless command-only) each part, merges, prints one answer through the
current `sys.stdout`, and returns the exit code and whether an enforcing guard could not run;
each dispatcher's `main()` sets its `GUARD_NOT_RUN` from that, and lets exceptions propagate.
It loads a guard before deciding to skip it, because the cost now lives in the guard: module-level
work in every guard is imports and regex compiles, milliseconds against a skip margin of seconds.
An optional `deadline` argument lets a test start the loop on a spent budget without patching the
`Deadline` class, which the destructive-git probes also import for their own budget.
- Rejected: parsing the declarations from each guard's source on every call, which reads every
  guard file twice per call.

### A guard whose declarations cannot be read is enforcing, run once

A guard that fails to load is classed by the top-level literal declarations in its source, read
with `tokenize` so a docstring line cannot count (the last literal assignment of a name wins, as
when the module runs, and a non-literal one leaves it unread), under the same sanity rules; a skippable one with
no room is skipped as before, unreported. With no valid declarations it is enforcing, so its
failure asks. A loaded guard with a missing or invalid declaration runs as enforcing and command-only
(once, never per part, never skipped), a context line names the problem, and the call asks and
raises `GUARD_NOT_RUN`, because the wrapper parts it was not run on went unchecked. The wiring
tests fail on either, so neither ships.
- Rejected: a context line alone for a misdeclared guard. A broken declaration on a per-part
  blocking guard would let a wrapped body through unasked (review round 1).
- Rejected: running a misdeclared guard on every part. Its declared cost is unknown, and an
  enforcing guard is never skipped, so the part count would multiply an unbounded cost.
- Rejected: every unloadable guard enforcing. A typo in a warning guard would then ask on every
  call, the noise the best-effort rule exists to avoid.
- Rejected: skipping an undeclared guard. That is a silent loss of a check.

### The drift resolves toward the Edit/Write dispatcher

Both dispatchers read a guard's stdout `additionalContext`; contexts come before stderr warnings,
and on a block they are prefixed `[non-blocking warning from an earlier hook this same call]`
behind the skip notice and the warnings, as Edit/Write does now. The stdout half is decided by
copilot-cli "Copilot CLI enforces session guards" (a warning guard's warning is made available to
the agent), restated for both matchers as guard-hooks "Every guard warning reaches the agent". No
existing requirement decides the block-path skip notice; guard-hooks "A block carries the earlier
warnings and skips" now does. With the real guard order it cannot fire on Bash, where every
skippable guard runs after every enforcing one. Notes are joined with a newline, as Bash did
(Edit/Write's blank-line join of several notes changes, for one format), and the context is capped
once, on the serialized payload, as Edit/Write did: Bash's extra clamp before that made the
truncation notice report the clamped length (10,000) rather than the real one. One skip
notice says "advisory or best-effort" only when a best-effort guard was skipped, and one
enforcing-guard ask says "this call" on both.
- Rejected: the Bash behaviour. It drops a guard's stdout warning, against that requirement.

### `_fail_closed` stays in each dispatcher

It must run when `_dispatch_lib` itself failed to load, so it is stdlib-only and local. A test
pins the two copies identical, so they cannot drift.
- Rejected: a shared fail-closed module. If it failed to import, the dispatcher would exit 1 and
  fail open.
- Rejected: putting it in `_dispatch_lib.py`, which is unreachable in exactly that case.

### Proof that no guard changes its decision

The hook tests; then every hook input the base hooks suite sends, replayed through the base
commit's hooks and the new ones three ways: as recorded, with the budget spent (`CLA_HOOK_T0` set
about 14 s back), and for a sample with each guard in turn replaced by a syntax error and by a
raising `main()`, its declaration lines kept. Stdout, stderr, exit code and the firing-log rule
names are compared byte for byte after normalising the hooks path and traceback line numbers. A
base-against-base run shows zero differences. Every difference is listed in the PR with its cause;
none may change an exit code or a `permissionDecision`.

## Risks noted

- A dispatched guard file that is missing outright, so no source can be read, now asks on every
  call even when it was a warning guard; before, a missing warning guard was reported as context.
