## 1. Release

- [x] 1.1 `/release` Step 3 runs `setup_stamp.py write` after branching and before the commit, adds the stamp to the path-scoped `git add`, and goes on after a `NOT written`; Step 5 reports the line. Test: `test_step_3_refreshes_the_setup_stamp_and_commits_it_with_the_bump` (requirement: plugin-distribution / A release refreshes the source repo's setup stamp).

## 2. Script defects

- [x] 2.1 A render sibling that lacks a name, or whose `render()` raises any error, makes `write` print `NOT written` and exit 1 with the old stamp intact. Test: `test_a_broken_render_script_is_a_not_written_line_not_a_traceback`.
- [x] 2.2 `read_stamp` reports a stamp it cannot stat as `unreadable: <reason>`, never `missing`. Test: `test_a_stamp_that_cannot_be_looked_at_is_unreadable_with_the_reason_not_missing`.
- [x] 2.3 `render_economy_rules.py` refuses a junction at `.claude/` or `.claude/rules/` and writes nothing through it. Test: `test_a_junction_at_either_folder_is_refused_and_nothing_is_written_through_it` (Windows only).

## 3. Prose

- [x] 3.1 The chain Bootstrap and `spec-to-pr` state the no-output case before exit 1. Test: `test_each_start_step_runs_check_warns_and_goes_on` checks the order.

## 4. Test gaps

- [x] 4.1 A deeply nested stamp gives `unreadable`, exit 1, and a deeply nested manifest gives `not checked`, exit 2. Test: `test_a_deeply_nested_stamp_is_unreadable_and_a_deep_manifest_is_not_checked`.
- [x] 4.2 `main`'s `NOT written` line names the exception type. Test: `test_an_unexpected_os_error_in_write_names_its_type`.
- [x] 4.3 A non-OSError during the replace, with a temp file that cannot be removed, prints the stderr note and re-raises. Test: `test_a_non_os_error_during_replace_names_a_temp_file_it_could_not_remove`.

## 5. Docs

- [x] 5.1 docs and spec map: `CHANGELOG.md`, `DEVELOPER-GUIDE.md` (script table, `setup_stamp.py` row), or none affected: `docs/rule-ledger.md` (no protected-area rule added; the "never say current" rule is reworded but keeps its meaning), README files (no count or skill list changes).
