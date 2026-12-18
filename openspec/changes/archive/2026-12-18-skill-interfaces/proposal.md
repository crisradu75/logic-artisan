## Why

Skills call each other through free text, so a caller and a callee agree only by luck:

- `diagnose` guesses its mode from the call's wording and falls back to "assume unattended", so a
  caller that forgets to say anything gets a run that never asks.
- `spec-to-pr` knows its caller's internals: it cites `multi-pr`'s Tier A and blocker cases (d)
  and (f), and its scope-split rule names `multi-pr`'s closed blocker list.
- `lite-pr` decides whether anyone is there by naming its callers (`multi-lite`, `autopilot`).
- `autopilot`, `multi-lite`, `multi-pr` and others cite another file's steps by number ("step 3 of
  `candidate-loop.md`"), so inserting a step silently retargets the pointer.
- Twelve skills never read their overlay, so a repo's `cla.io/overlays/<skill>.md` for them is dead.

## What Changes

- Each skill another skill invokes (`spec-to-pr`, `lite-pr`, `diagnose`, `review-change`,
  `shape-decision`) gains a `## Interface` section: the arguments and flags it accepts, its mode,
  and the report fields a caller reads.
- A new `--unattended` flag. A caller that omits it gets an attended run; "assume unattended" goes.
  With the flag a skill never waits: each question its Interface names is settled as stated there
  or ends the run with one `Stopped: <point> — <reason>` line.
- `autopilot`, `multi-pr` and `multi-lite` pass `--unattended` to every skill they run;
  `spec-to-pr` passes it (and `--no-commit`) to `diagnose`; `lite-pr` passes it to `diagnose` when
  it was itself run with it.
- `spec-to-pr` stops citing `multi-pr`. Its unattended stops become report fields (`Stopped:` and
  `Scope finding:`); `multi-pr`'s change loop maps them to its own tiers and blocker cases.
- `diagnose` gains `--no-commit`, replacing the free-text "leave the fix uncommitted" request.
- Cross-file pointers cite a step's bold title or a heading, never its number. A test checks that
  no numbered cross-file pointer remains and that each cited title exists in its target file.
- Every skill except `cla-setup` (a later change owns it) carries the standard overlay-read line,
  and `overlays.md` lists the readers; the overlay reachability test covers all of them.
- `spec-to-pr` names `_shared/scripts/_git_common.py` at its real path.

No protected rule loses meaning: every stop, ask and halt keeps its trigger; only who declares the
mode and where the stop is reported change. Budget: 9 requirements.

## Capabilities

### New Capabilities

- `skill-interfaces`: the interface section, the `--unattended` flag and who passes it.

### Modified Capabilities

- `failure-diagnosis`: the mode comes from the flag.
- `change-workflow`: `spec-to-pr` accepts `--unattended`; `lite-pr`'s unattended branches key on it.
- `repo-context`: every skill applies its overlay.

## Impact

Shipped prose in `spec-to-pr`, `lite-pr`, `diagnose`, `review-change`, `shape-decision`,
`autopilot`, `multi-pr`, `multi-lite`, every skill that gains the overlay line, and
`_shared/references/overlays.md`; consistency and skill tests. Not touched: `cla-setup`, `hooks/`,
`_shared/references/subagent-brief.md`.
