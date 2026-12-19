## 1. Flags around the description

- [x] 1.1 `spec-to-pr`'s `<arg>` and Interface read flags only from the start and end of the arguments; a test pins the rule and checks every in-plugin call puts its flags after the name. requirement test: `test_spec_to_pr_reads_flags_only_before_or_after_the_description` (change-workflow / Flags are read only around the description).

## 2. Confirmed cause

- [x] 2.1 `spec-to-pr` Handoff writes the `Confirmed cause:` sentence into the PR body; `lite-pr` Ship hands the line to the commit message. Test: `test_a_confirmed_cause_reaches_the_pr_body_or_the_commit` (change-workflow / A cause found by a test escalation reaches what ships).

## 3. Cheap fixes

- [x] 3.1 The mutation gate's backup route is open to attended runs in `revise.md` and `mutation-gate.md`. Test: `test_the_mutation_gate_backup_route_is_open_to_an_attended_run_too`.
- [x] 3.2 `<branch>` names `branch_name(<change-name>, <repo root>)`, matching the function's signature.

## 4. Docs

- [x] 4.1 docs and spec map: CHANGELOG.md; none affected: DEVELOPER-GUIDE.md and docs/rule-ledger.md, because no script, layout or protected-area rule changes.
