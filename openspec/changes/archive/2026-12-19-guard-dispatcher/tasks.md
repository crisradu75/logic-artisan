## 1. Dispatcher fixes

- [x] 1.1 A guard raising `SystemExit` at import is an isolated load failure classed from its source; a test fails without the fix.
- [x] 1.2 `extract_ask` returns an ask printed beside a second object or trailing text; a test fails without the fix.
- [x] 1.3 A misdeclared guard asks and raises the flag only on a command with wrapped parts; with none it adds context only. Tests cover both, on both dispatchers.
- [x] 1.4 The dispatcher's own asks come before the guards' asks; a flooded-ask test fails when they trail.
- [x] 1.5 Remove `run_hook_file`; its callers in tests use `load_declared_hook` and `run_loaded_hook_each`.

## 2. Comments and tests

- [x] 2.1 Name the misdeclared case in the `GUARD_NOT_RUN` comments and `run_dispatch`'s docstring, and the unread-wrapper ask as a deliberate exception in the Copilot adapter.
- [x] 2.2 Correct stale test-file names in shipped comments and `mutants/hooks/` docstrings; move mutant anchors that the edits changed.
- [x] 2.3 Add the listed gap tests and drop the source pin `test_dispatcher_caps_its_output`; `pytest plugin-tests/tests/hooks` passes.

## 3. Docs

- [x] 3.1 docs and spec map: `CHANGELOG.md`, `DEVELOPER-GUIDE.md`, or none affected: `docs/rule-ledger.md` (no protected-area rule added or reworded), specs (no spec delta).
