# Tasks

**The autopilot skill body is not edited: every test reads the shipped text as it stands.**

## 1. Proof

- [x] 1.1 A test pins the opening gate: every foreseeable question asked before any item starts, and a mid-run question saved for the end unless going on could destroy or corrupt work. Test: `test_every_foreseeable_question_is_asked_at_the_opening_gate`. requirement: autopilot / Every foreseeable question is asked before any work
- [x] 1.2 A test pins that merging needs a yes covering this run only, the gate runs even when told not to ask, and the skill is explicit-only. Test: `test_merging_needs_a_yes_that_covers_this_run_only`. requirement: autopilot / Merging needs a yes for this run
- [x] 1.3 A test pins the reversible-choice default and the skip of an unapproved irreversible step with its dependents. Test: `test_an_uncovered_choice_is_defaulted_if_reversible_and_skipped_if_not`. requirement: autopilot / A choice nobody covered is settled without stopping
- [x] 1.4 A test reads the routes table: protected or shipped to spec-to-pr, other to lite-pr, trivial to direct, the user's route wins, a trivial edit never reaches the default branch. Test: `test_each_item_is_routed_by_what_it_touches`. requirement: autopilot / Each item takes the route its risk calls for
- [x] 1.5 A test pins that an unfixed blocking finding or an unresolved review is never merged, and an unreviewed PR gets one review pass. Test: `test_an_unfixed_blocking_finding_or_unresolved_review_is_never_merged`. requirement: autopilot / A pull request with an open blocking finding or an unfinished review is never merged
- [x] 1.6 A test pins the gate on exactly the head with a clean tree, red or unavailable never merging, and a protected area's own full run. Test: `test_a_merge_needs_a_green_gate_on_the_exact_head`. requirement: autopilot / A pull request that changes source merges only on a passing test gate
- [x] 1.7 A test pins that autopilot merges through the shared merge checks, which refuse a moved head and pass the checked head to the merge. Test: `test_a_moved_head_is_never_merged`. requirement: autopilot / A moved head is never merged
- [x] 1.8 A test pins the dependents skip and the shared-environment-state skip. Test: `test_dependents_of_an_unmerged_item_are_skipped`. requirement: autopilot / Dependents of an unmerged item are skipped
- [x] 1.9 The existing release test gains its marker. Test: `test_a_release_or_deploy_is_never_run_and_never_silent`. requirement: autopilot / The run never releases or deploys
- [x] 1.10 A test pins resume: notes reused, answers confirmed once, first unfinished item, recorded head checked, lost notes leave PRs open. Test: `test_a_stopped_run_resumes_from_its_run_notes`. requirement: autopilot / A stopped run resumes from its run notes
- [x] 1.11 A test pins cleanup of only created and merged worktrees and branches. Test: `test_cleanup_removes_only_what_the_run_created_and_merged`. requirement: autopilot / The run cleans up only what it created
- [x] 1.12 A test pins the end report's contents, the not-done-first rule and the no-final-run wording. Test: `test_the_end_report_says_what_is_done_and_what_is_not`. requirement: autopilot / The end report says what is done and what is not

## 2. The multi-lite description

- [x] 2.1 `multi-lite/SKILL.md`'s description ends with a `Triggers:` line naming `/cla:multi-lite` and three phrasings, as `multi-pr`'s does; `disable-model-invocation: true` stays; the skill lint passes.

## 3. Docs

- [x] 3.1 docs and spec map: `openspec/spec-map.md` (workflow step and skill row), `CHANGELOG.md`; none affected: `README.md`, `CLAUDE.md`, `DEVELOPER-GUIDE.md`, `.claude/plugins/cla/README.md` and `docs/rule-ledger.md` describe the skill, not its spec, and no rule changes.
