## 1. Chain-merge step 3

- [x] 1.1 `chain-merge.md` "Pre-merge checks" step 3 names its path list: the paths `git diff --name-only --no-renames origin/<base-branch>...<head_sha>` prints after `git fetch origin <base-branch>`, never the working tree. Both the `full gate unavailable` arm and the no-source arm read it.
- [x] 1.2 Same step: a failed fetch, a failed diff or an empty list counts as changing source, with the reason in the same sentence; the reuse of an earlier green run and the never-re-run of a red one stay as they are. Keep the sentence ending "→ do not merge; the reason is `full gate unavailable`." verbatim (a mutation batch anchors on it).
- [x] 1.3 Test in `plugin-tests/tests/consistency/test_chain_merge_shared.py`, commented `requirement: change-chains / A chain skips the merge test gate only for a pull request its fetched diff shows changes no source`, pins 1.1 and 1.2 inside step 3 and asserts step 3 does not name `git status`.
- [x] 1.4 Move every `requirement: change-chains / An OpenSpec change chain merges only a later change's prerequisite, on the head it checked` marker (`test_chain_merge_shared.py`, `test_full_gate_final_commit_only.py`) to `requirement: change-chains / A change chain merges only a prerequisite another change needs, at the head its review and gate covered`. Accept: `grep` finds the old heading in no test.

## 2. Autopilot (`.claude/plugins/cla/skills/autopilot/SKILL.md`; tests in `plugin-tests/tests/skills/autopilot/test_autopilot_promises.py`)

- [x] 2.1 "The test gate before a merge": reword to "the paths `git diff ...` prints after `git fetch origin <base-branch>`"; add that a failed fetch skips the no-source and targeted rows and takes the full run, with its reason.
- [x] 2.2 Update `test_a_pr_that_changes_no_source_merges_on_a_clean_review` to the new wording and pin the clause that a failed fetch counts as changing source (requirement: autopilot / A pull request that changes no source is not held back by the test gate).
- [x] 2.3 New test, commented `requirement: autopilot / A pull request read after a failed fetch gets the full test run`, pins the failed-fetch sentence, that it names the full run, and that the no-test-commands row still applies.
- [x] 2.4 Step 5 keeps the risk call: `comment-analyzer` only for "Review sizing by risk"'s "Low risk, docs" row, docs judged on the gate's path list; a failed or empty list never counts as docs; high-risk prose keeps the high-risk reviewers. A new test pins the sentence.
- [x] 2.5 Step 1 of "Each item" writes the skip reason in the item's row, naming the unmerged dependency or shared-state change. Extend `test_dependents_of_an_unmerged_item_are_skipped` to pin it.

## 3. Multi-lite (`.claude/plugins/cla/skills/multi-lite/`; tests in `plugin-tests/tests/skills/multi-lite/test_chain_skill_contradictions.py` unless named)

- [x] 3.1 `references/candidate-loop.md` step 8's closing sentence: never rebase a `conflicts` PR nor resolve it with a merge commit, with the reason; status per 8b. Test commented `requirement: small-change-chains / A small-change pull request that conflicts with the base is left open, not rebased` pins it and that 8b quarantines the downstream of a must-merge candidate.
- [x] 3.2 `references/candidate-loop.md` "Classify the outcome" gains an arm: no PR and no `Stopped:` line → `failed — no pull request opened`, downstream quarantined, chain continues. Test commented `requirement: small-change-chains / A failed small change skips its dependents`; adjust the section split in `plugin-tests/tests/consistency/test_skill_interfaces.py` if needed.
- [x] 3.3 `no pull request opened` joins `references/phase4-and-log.md`'s Failed list, `references/bootstrap-and-tracking.md`'s status reasons and `SKILL.md`'s "A candidate fails by" list. The 3.2 test asserts all three name it.
- [x] 3.4 `SKILL.md`'s "They include the full Test gate on the exact head being merged" names the no-source skip. Test in `plugin-tests/tests/consistency/test_multi_lite_policy_names_agree.py`, commented `requirement: small-change-chains / What a small-change chain merges`, pins it and that chain-merge step 3 holds the no-source arm with its path list.
- [x] 3.5 Test commented `requirement: small-change-chains / A resumed small-change chain merges only the head it checked` asserts the resume re-enters step 8, whose 8b runs chain-merge's pre-merge checks, step 3's no-source arm included.
- [x] 3.6 `SKILL.md` description trigger becomes 'work through these small fixes from my decisions doc'. Accept: `grep` for `'work through these small fixes'` (with its closing quote) finds nothing in the plugin.
- [x] 3.7 `references/bootstrap-and-tracking.md` Phase 2 bullets and `SKILL.md`'s hoisted rules name `candidate-loop.md` once per sentence in the `"A", "B" and "C" in `candidate-loop.md`` form `test_cross_file_pointers.py` checks, keeping every quoted step title. Accept: `pytest plugin-tests/tests/skills/multi-lite plugin-tests/tests/consistency -n 4 --dist loadfile` passes.

## 4. Docs

- [x] 4.1 docs and spec map: `docs/rule-ledger.md` (chain-merge: the path-list line; multi-lite: the conflict line gains the merge commit, plus the no-PR failure line; autopilot: the path-list line gains the failed fetch), `CHANGELOG.md` (`[Unreleased]`), `DEVELOPER-GUIDE.md` §6 (both gate sentences, the chainers' and autopilot's, name the no-source skip and the fetched path list); none affected: `openspec/spec-map.md`, no new capability, and both READMEs, which do not describe these gates.
