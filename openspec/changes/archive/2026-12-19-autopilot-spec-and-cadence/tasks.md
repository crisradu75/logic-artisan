## 1. The skill

- [x] 1.1 "Rules for the whole run" gains the hourly progress report: done, in progress, left, percent complete and time remaining, on one re-armed progress timer that is stopped when the run ends.
- [x] 1.2 Same section gains the check rule: skip a check costing more than it can catch, repeat no sub-skill review or green full run on one commit, never remove a merge's review or green gate.
- [x] 1.3 "Run notes" resume says a merged item is not redone.

## 2. Tests

- [x] 2.1 Test `test_a_queued_merge_does_not_count_as_merged` pins the shared queued-merge rule inside the merge range autopilot follows (requirement: autopilot / A pull request queued to merge later does not count as merged).
- [x] 2.2 Test `test_nothing_unrelated_is_added_to_a_reviewed_branch` pins the reviewed-branch sentence (requirement: autopilot / Nothing unrelated is added to a reviewed branch).
- [x] 2.3 Test `test_the_run_stops_when_its_notes_are_not_ignored` pins the stop and that it precedes the questions (requirement: autopilot / The run does not start while its notes could be committed).
- [x] 2.4 Test `test_a_sub_skill_stop_fails_its_item` pins the `Stopped:` rule, the known-failing test and the archive stop (requirement: autopilot / A sub-skill that stops fails its item).
- [x] 2.5 Test `test_a_refused_merge_stops_merging_for_the_session` pins the shared refusal arm and the resume dropping it (requirement: autopilot / A merge the host refuses stops merging for the session).
- [x] 2.6 Test `test_progress_is_reported_at_least_once_an_hour` pins the report contents and a timer of at most an hour (requirement: autopilot / Progress is reported at least once an hour).
- [x] 2.7 Test `test_checks_are_neither_repeated_nor_oversized` pins the rule and its carve-out for the merge's review and gate (requirement: autopilot / Checks are neither repeated nor oversized).
- [x] 2.8 Existing tests: the dependents test drops the heading pin; the fix-round cap moves to `test_fix_rounds_are_capped_per_item`; the cleanup, resume and docs-only tests pin the shared steps and sentences they relied on.

## 3. Docs

- [x] 3.1 docs and spec map: `docs/rule-ledger.md` (the check rule's carve-out under `skills/autopilot/SKILL.md`), `CHANGELOG.md` (`[Unreleased]`), `DEVELOPER-GUIDE.md` (the autopilot paragraph); none affected: `openspec/spec-map.md`, whose autopilot link already covers the capability.
