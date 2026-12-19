## Why

The `autopilot` spec and its promise tests do not state or pin everything the skill does: several
stops and merge rules live only in prose, some tests pin the wrong sentence, and the shared steps
the cleanup and docs-only tests rely on are not pinned. The owner also asked for two run-wide
rules: a progress report at least once an hour, and no over-validation or duplicate checks.

## What Changes

- **Spec, seven ADDED requirements** (`specs/autopilot/spec.md`): a queued or auto-merge pull
  request is not merged; nothing unrelated joins a reviewed branch; the run stops when its notes are
  not ignored; a sub-skill's stop fails its item (a known-failing test, an archive validation
  failure); a host's merge refusal stops merging for the session; the hourly progress report;
  checks neither repeated nor oversized.
- **Skill, two new run-wide rules.** The hourly report says what is done, in progress and left,
  with a percent complete and the wall-clock time remaining. It uses one progress timer at a time
  in the `turn-liveness.md` watchdog form, re-armed after each report, stopped when the run ends.
  The check rule skips a check that cannot catch more than it costs, repeats no sub-skill review
  and no green full run on the same commit, and never removes the one review or the green gate a
  merge needs. Resume now says a merged item is not redone.
- **Tests:** the dependents test drops its pin of the section heading, which pins ordering, not
  skipping. The fix-round cap moves out of the review test into a test of its own, since the
  requirement does not state it. The cleanup test pins the shared cleanup steps it cites. The
  resume test pins "a merged item is not redone". The docs-only test pins lite-pr's "Treat any path
  not clearly docs as source-affecting". Each new requirement gets a test.
- The stray blank line in the archived `autopilot-gate-and-conflict` design note is removed.
- **Kept as is, owner decision:** both dependents clauses, in the conflicting-PR requirement and
  in "Dependents of an unmerged item are skipped".

Every other autopilot rule keeps its meaning. No change to `hooks/` or the shared references.

Budget: protected

## Capabilities

### Modified Capabilities

- `autopilot`: seven added requirements.

## Impact

Shipped: `skills/autopilot/SKILL.md`. Tests: `plugin-tests/tests/skills/autopilot/`. Docs:
`docs/rule-ledger.md`, `CHANGELOG.md`, `DEVELOPER-GUIDE.md`.
