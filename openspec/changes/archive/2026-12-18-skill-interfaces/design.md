## Context

Trigger: a cross-cutting change. It touches how every chaining skill calls its sub-skills, and the
protected area "anything shipped to other repos": a wrong mode makes a shipped skill ask nobody,
or never ask a user who is there.

## Decisions

- **The interface lives in the callee, under `## Interface`, in three parts:** arguments and flags,
  mode, report fields. A caller passes flags and reads fields; it never names how the callee works
  inside. Why: the callee is the one file that changes when its behaviour changes.
- **Attended is the default; `--unattended` is the only way to declare the other mode.** Why: a
  wrong *unattended* guess silently skips the user's pruning or answer, and a forgotten word is the
  common failure. A caller that forgets the flag now gets a question, which is visible.
- **With `--unattended`, every ask point either has a stated unattended answer or ends the run with
  `Stopped: <point> — <reason>`.** The run never waits. `spec-to-pr`'s points: permissions,
  git state, working-tree precheck, investigation-first, scope split, Archive's two halts. A scope
  split on a change that can still be built as written continues at full scope and reports a
  `Scope finding:` line; one that cannot ends with `Stopped: scope`.
- **`--gate-on-push` or `--interactive` with `--unattended` stops before Propose**, because a pause
  nobody answers stalls the caller.
- **`multi-pr` maps the fields to its own tiers:** `Stopped: archive` is a Tier A halt (blocker
  (d)); `Stopped: scope` and `Stopped: investigation-first` are blocker (f); `Scope finding:` lines
  become labelled issues, as its "Mid-chain blockers" already says of non-blockers. `autopilot`
  fails the item on any `Stopped:` line and lists scope findings for the end. Meaning kept: the
  same triggers stop the same runs.
- **`diagnose --no-commit`** replaces the free-text "leave the fix uncommitted". `lite-pr` passes
  it as before; `spec-to-pr` now passes it too, because its Test phase also runs before Ship
  creates the feature branch, so a `diagnose` commit there would land on the base branch.
- **`shape-decision` is attended only:** with `--unattended` it stops before its first question.
  `multi-spec` invokes it with the user's confirmation, so it passes no flag.
- **Cross-file pointers to a numbered list item cite the item's bold title in quotes.** Items cited
  that way and lacking a title get one. A pointer to a numbered heading ("Phase 5", "§2a",
  "Step 2b") already cites a heading and stays. A test rejects the numbered list-item forms and
  checks each quoted title exists in the file it names.
- **The standard overlay line** is the one `spec-to-pr` uses: "A repo's overlay for this skill
  follows `…/overlays.md`." `overlays.md` gains a "Skills that read their overlay" list.

## Rejected alternatives

- Keep "assume unattended" and add an `--attended` flag: keeps the silent failure for the
  forgetful caller.
- Put each skill's interface in one shared file: a caller would again depend on a file the callee
  does not own, and the two drift.
- Convert every numbered step into a heading: a large restructure of the chain files for the same
  stability a quoted bold title gives.
- Let `spec-to-pr` keep the multi-pr tiers but name them generically: still the caller's internals.
