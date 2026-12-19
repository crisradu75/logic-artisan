## 1. Real defects

- [x] 1.1 `_proc.run` resolves gh from PATH's absolute entries with PATHEXT, never the working directory; falls back to the bare name. Tests in `test__proc.py` plant a gh in the working directory and on PATH, and cover the bare-name fallback.
- [x] 1.2 `chain_check.py` puts its folder on `sys.path` before importing `ship_check`; `check_spec_proof.py` sets `sys.dont_write_bytecode`. `test_scripts_run_isolated.py` runs the four shared entry scripts from a copy under `python -I --help`: exit 0, no `__pycache__`.

## 2. Messages

- [x] 2.1 `log_run.py` outside a repository exits 1 with git's reason and the `CLAUDE_RETRO_DIR` hint; tested in `test_log_run.py`.
- [x] 2.2 `git_state.py` `_current_branch` returns `(branch, reason)`; the hang test asserts the timeout reason.
- [x] 2.3 `check_fact_paths.py` prints git's reason and the fallback root; tested in `test_project_facts_paths.py`.
- [x] 2.4 Annotate's `repo_root` warning ends with the chosen root; tested in `test_annotations_store.py`.

## 3. Scan

- [x] 3.1 `test_git_calls_go_through_proc.py` `_spawns` sees `from subprocess import`, `subprocess` aliases and `os.system`/`os.popen`/`os.exec*`/`os.spawn*`; `_names_git` reads a command string's first word. New parametrized cases pin each.

## 4. Docs

- [x] 4.1 docs and spec map: `CHANGELOG.md`, `DEVELOPER-GUIDE.md` (script table, `_proc.py` row), or none affected: `docs/rule-ledger.md` (no protected-area rule added or reworded), specs (no spec delta).
