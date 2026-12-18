# Showing a new test fail before you trust it

Read this from Implement, when the change adds or changes a test. `SKILL.md`'s "For a bug fix, write its regression test first" holds the bug-fix rule (the regression test comes before the fix, per `/cla:diagnose` Phase 5).

A test written after the code passes whether the code is right or not, so a test never seen failing against the unfixed code is evidence of nothing. Read the failure before accepting it: an import error, a broken fixture or an unrelated test in the same run is a failure of the test, not proof it catches this defect.

**A bug-fix test written after the fix:** stash or revert the fix and watch the new test go red before you trust it.

Where reverting is impractical — a guard, a scanner, any check whose job is detecting something — add a non-vacuity test instead, asserting the check can still fire at all (`test_the_scanner_is_not_vacuous`). Prefer it for anything guard-shaped: watching a test fail is evidence at one moment, while a non-vacuity test keeps holding after a later refactor quietly turns the check into a no-op.
