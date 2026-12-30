## 1. Deltas

- [x] 1.1 Move the lite-only requirements word for word into `lite-change-workflow`; `openspec validate lite-path-spec-split --strict` passes.
- [x] 1.2 Restate two `change-workflow` headings, keeping sentence and scenarios; the same validation passes.

## 2. Proof

- [x] 2.1 Point the test for "A labelled failure ships only by a person's choice" at `requirement: lite-change-workflow / A labelled failure ships only by a person's choice`.
- [x] 2.2 Point the test for "A search for duplicate work before building" at `requirement: lite-change-workflow / A search for duplicate work before building`.
- [x] 2.3 Point the test for "The pull request says what was checked" at `requirement: lite-change-workflow / The pull request says what was checked`.
- [x] 2.4 Point the tests for "A bug fix starts with its regression test" at `requirement: lite-change-workflow / A bug fix starts with its regression test`.
- [x] 2.5 Point the tests for "The pull request description describes the branch as it is" at `requirement: lite-change-workflow / The pull request description describes the branch as it is`.
- [x] 2.6 Point the test for "A duplicate match shares a concrete detail" at `requirement: lite-change-workflow / A duplicate match shares a concrete detail`.
- [x] 2.7 Point the test for the resume heading at `requirement: change-workflow / A resume that cannot find the repository reports nothing about the change`.
- [x] 2.8 Point the tests for the proof-report heading at `requirement: change-workflow / Unproven requirements are reported without blocking the run`.
- [x] 2.9 Carry the manual proofs of the other four moved requirements under the new spec name; the spec proof checker reports no problem.

manual: lite-change-workflow / A small change without OpenSpec: an end-to-end run; checked by running `/cla:lite-pr`.
manual: lite-change-workflow / A test already failing on the base is labelled, not fixed: the label is a reading judgement made by the model from skill prose; checked in a scratch repo, not re-run for this move.
manual: lite-change-workflow / One reported rerun for a failure with no code error: model behaviour from skill prose; checked in a scratch repo, not re-run for this move.
manual: lite-change-workflow / Matched work is left untouched: checked in scratch runs against a matched pull request, not re-run for this move.

## 3. Docs

- [x] 3.1 docs and spec map: openspec/spec-map.md
