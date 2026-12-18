## 1. The skill

- [x] 1.1 `.claude/plugins/cla/skills/autopilot/SKILL.md` "The test gate before a merge": the no-source row says the gate does not hold the merge back; the sentence under the table states the docs-only merge and limits "not a pass" to a pull request that changes source.
- [x] 1.2 Same file: the conflicting-PR sentence keeps "left open too, not rebased" and adds its reason, the `conflicts` reason in its row, and that its dependents are skipped.
- [x] 1.3 Review fixes, same file: the gate names its path list (the PR's diff, not the clean tree) and an unreadable or empty list takes the full run; a merge commit does not resolve a conflict either; the end report shows the note beside a merged status.

## 2. Tests

- [x] 2.1 Test `test_a_pr_that_changes_no_source_merges_on_a_clean_review` in `plugin-tests/tests/skills/autopilot/test_autopilot_promises.py` pins the row and the docs-only sentence, and that a clean review is still required (requirement: autopilot / A pull request that changes no source is not held back by the test gate).
- [x] 2.2 Test `test_a_conflicting_pr_is_left_open_not_rebased` in the same file pins the conflict sentence and the dependents skip in step 1 of "Each item" (requirement: autopilot / A pull request that conflicts with the base is left open, not rebased).
- [x] 2.3 Update `test_a_merge_needs_a_green_gate_on_the_exact_head` to the new "not a pass" sentence, scoped to a pull request that changes source.

## 3. Docs

- [x] 3.1 docs and spec map: `docs/rule-ledger.md` (two lines under `skills/autopilot/SKILL.md`), `CHANGELOG.md` (`[Unreleased]`), `TODO.md` (the two autopilot Important lines removed); none affected: `openspec/spec-map.md`, whose autopilot link already covers the capability, `.claude/plugins/cla/README.md`, `README.md` and `DEVELOPER-GUIDE.md`, which do not describe autopilot's gate rows or its conflict handling.
