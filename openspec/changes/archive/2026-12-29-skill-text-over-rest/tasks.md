# Tasks

Paths are under `.claude/plugins/cla/`; `refs/` is `skills/_shared/references/`. No test calls GitHub: a fake `gh` answers or records. Every test carries its `requirement:` comment line.

**Files that run a refused command, or tell the agent to:** `refs/chain-merge.md`, `refs/ship.md`, `refs/orchestration-economy.md`, `refs/bash-discipline.md`; in `skills/spec-to-pr/`, `SKILL.md` and `references/` `archive.md`, `handoff.md`, `revise.md`, `branch-and-pr-base.md`; `skills/lite-pr/SKILL.md`, `skills/multi-spec/references/phases.md`, `skills/multi-lite/references/candidate-loop.md`, `skills/multi-pr/references/` `cleanup.md` and `discover-and-gate.md`, `skills/checkpoint/SKILL.md`, `skills/report-upstream/SKILL.md`; and the advice printed by `hooks/git/pre-push`.

**Files that only mention one:** `README.md`, `skills/autopilot/SKILL.md`, `skills/multi-lite/SKILL.md`, `skills/multi-pr/references/change-loop.md`, `skills/lite-pr/references/measured-by.md`, `skills/spec-to-pr/references/` `concurrent-runs.md`, `design-tradeoffs.md`, `workflow-diagram.md` and `required-permissions-narrow.json`. The hooks `_destructive_git_rules.py`, `_shell_text.py`, `ask-destructive-git.py`, `guard-bash-text.py` and `warn-stacked-pr-merge.py`, and the scripts `chain_check.py` and `probe_state.py`, belong to the first two pull requests.

**None found in:** `agents/`, `com.github.copilot/`, `output-styles/`, `lib/`.

## 1. Shared reference (`refs/github-rest.md`)

- [x] 1.1 The reference holds each step design decision 1 lists, in the forms decisions 2 to 4 set. Accept: a test checks every read with fields has `-X GET`, no route starts with `/` or holds `?`, and each call names host and repository.
- [x] 1.2 The reference resolves the repository first, stops when there is none, and opens a fork's branch upstream. Test, running its commands against a fake `gh`: `requirement: plugin-distribution / A skill changes only the repository and host gh resolves`.
- [x] 1.3 A body with backticks, `$(...)`, quotes and newlines reaches the fake `gh` byte for byte and runs nothing; an unreadable description is not edited. Test: `requirement: plugin-distribution / Text a skill sends to GitHub arrives as written`.
- [x] 1.4 The lookup rules cover an error, another branch's pull request and an empty list, and each skill that looks one up states what "could not check" does there. Test: `requirement: plugin-distribution / A GitHub lookup that fails is never reported as nothing found`.
- [x] 1.5 The create and comment steps look before any second attempt and never retry blind. Test: `requirement: plugin-distribution / A GitHub write whose answer was lost is not repeated blindly`.

## 2. Skills that use it

- [x] 2.1 Ship, Archive, Revise and Handoff of `/cla:spec-to-pr` use the reference, stacked parent lookup included. Accept: the `Risk:` line tests pass on the new commands.
- [x] 2.2 `/cla:lite-pr` creates the feature branch when on the default branch, then stages every changed file, commits, pushes and opens the pull request itself, with the same `Risk:`, `Checks:` and trailer rules; its duplicate search uses `search/issues`. Accept: no shipped step calls `commit-push-pr`, and a test pins the branch step before the commit.
- [x] 2.3 `/cla:checkpoint`, the lookups in `candidate-loop.md`, `cleanup.md` and `discover-and-gate.md`, and rule 12 of `orchestration-economy.md` use the reference; `gh pr diff` always names a pull request number. Accept: their existing tests pass, updated.
- [x] 2.4 "Landing a stack" retargets the child through `gh api`, still before its parent merges. Accept: the existing order test passes on the new command.
- [x] 2.5 Handoff prints `gh pr merge` with the pull request's link, in both the ready and the warnings case. Test: `requirement: change-workflow / The run's report`.
- [x] 2.6 The development-only rule of `/cla:spec-to-pr` also forbids a merge through `gh api`. Accept: a test finds the plain, `merge-async` and auto-merge routes in that rule.
- [x] 2.7 Reword the files listed above that only mention a refused command, outside design decision 11's allowed list. Accept: the gate test of 5.1 passes.
- [x] 2.8 The narrow permission list drops the four refused `gh pr` entries, keeps `gh pr diff` and `gh api`, and adds `gh browse -n`. The `pre-push` advice and `bash-discipline.md` name the `gh api` forms. Accept: tests pin both.
- [x] 2.9 `/cla:multi-spec` opens and looks up its batch pull request through the reference. Accept: its existing tests pass, updated.

## 3. Upstream reports

- [x] 3.1 The skill searches with `search/issues`, posts with `gh api` after the user's yes, and prints the returned URL last. Test: `requirement: upstream-reports / A report opens an issue and changes nothing else`.
- [x] 3.2 A refused target repository is found before the user is asked to approve posting, and the text is printed instead, with the target's link. Test: `requirement: upstream-reports / A report that cannot be filed is printed`.

## 4. Chained merges (`refs/chain-merge.md` and the skills that point at it)

- [x] 4.1 Remote checks come from `pr_checks.py --commit <head_sha>`, run in the background, and each exit code has its reason. Test: `requirement: change-chains / A chain merges only after the remote checks finish without a failure`.
- [x] 4.2 The merge state is read last before the call, and the note `behind base: merged tree not tested` is gone from `chain-merge.md`, `multi-pr/SKILL.md` and its `cleanup.md`, and `/cla:multi-lite`'s `bootstrap-and-tracking.md` and `phase4-and-log.md`, and every state but `clean` and `has_hooks` stops with a reason, `blocked` where a queue is required excepted. Test: `requirement: change-chains / A chain does not merge a pull request GitHub holds back`.
- [x] 4.3 The queue check and the call table follow design decision 5, with the answer saved and passed to `--merge-response`. Test: `requirement: change-chains / A chain uses the merge queue a branch requires`.
- [x] 4.4 Both merge calls carry `sha=<head_sha>` and the `ALLOW_PR_MERGE=1` prefix, and no other shipped file holds a merge call. Test: `requirement: change-chains / A chain merges only the commit it checked`.
- [x] 4.5 Refusals by GitHub, a GitHub-shaped 403 body among them, and errors about one pull request take separate arms, and `/cla:multi-lite`, `/cla:multi-pr` and `/cla:autopilot` skip or halt on the first kind. Test: `requirement: change-chains / A refused merge ends merging for the run`.
- [x] 4.6 Deletion follows design decision 8, and `git push origin --delete` is gone from the shipped text. Test: `requirement: change-chains / A chain deletes a merged branch only once the merge is confirmed`.
- [x] 4.7 Cleanup in `/cla:multi-pr` and the final report of `/cla:multi-lite` cover the branches the REST merge leaves, local and remote. Test: `requirement: change-chains / A chain's report names the branches it leaves behind`.
- [x] 4.8 The section on a failed merge gets a heading without `gh pr merge`, and every pointer to it follows. Accept: the pointer tests pass.

## 5. Gate test, checks and docs

- [x] 5.1 The gate test follows design decision 11, and planting `gh pr view` in a skill, an agent and a hook's advice fails it. Test: `requirement: plugin-distribution / Every skill's GitHub steps work where only REST answers`.
- [x] 5.2 Run each read in the reference with GETs against this repository in a cloud session. Accept: the pull request body lists each read and its answer.
- [x] 5.3 Break each rule of group 4 once by hand, confirm a test fails, and restore it. Accept: the pull request body lists each break and the test that caught it.
- [x] 5.4 Render `.claude/rules/cla-economy.md` again from its changed source. Accept: `test_cla_setup_economy_rules_file.py` passes.
- [x] 5.5 Update the tests that pin the old text: `test_chain_merge_shared.py`, `test_autopilot_promises.py`, `test_chain_skill_contradictions.py`, `test_multi_lite_policy_names_agree.py`, `test_review_sizing_single_source.py` and `test_report_upstream_spec.py`; repair stale mutation-batch anchors without running a batch. Accept: they and `test_mutation_batches_preflight.py` pass.
- [x] 5.6 `pytest plugin-tests -q -n 4 --dist loadfile`, `pytest plugin-tests/sweep` and `openspec validate --specs --strict` pass on the final commit.
- [x] 5.7 docs and spec map: `CHANGELOG.md` (`[Unreleased]`: rerun `/cla:cla-setup` for the economy rules, copy the `pre-push` hook again), `DEVELOPER-GUIDE.md` (merge command, refusals), the plugin's `README.md` (dependency table) and `docs/rule-ledger.md`; none affected: `openspec/spec-map.md`, `README.md` and `CLAUDE.md`, because no capability, command or install step changes.
- [x] 5.8 Try the create and edit calls for real on this change's own pull request, from a cloud session. Accept: the pull request body says which calls ran and what GitHub answered; the reference is corrected where it differs.

## Owner step, not part of this change

After all three pull requests merge and before the release, on the owner's Windows PC: run the test suite, then try the new commands on a throwaway pull request: open, edit, comment, plain merge and branch deletion, plus `merge-async` where a repository with a merge queue is at hand. This blocks the release, not this change.
