## 1. The helper

- [x] 1.1 Add `_shared/scripts/_proc.py`: `run()` for git or gh with a required directory and timeout, UTF-8 with `errors="replace"`, captured output, `shutil.which` resolution for gh only, `via_c_flag`; `toplevel()` raising `RootNotFound` with git's reason. Unit tests cover each refusal and each error path.
- [x] 1.2 Move `_git_common.py` to `_shared/scripts/`: `repo_root()` takes a start directory and raises instead of falling back; `overlay_path`, `branch_prefix` and `branch_name` take the root. Its tests move to `tests/skills/_shared/`.

## 2. Migrate the wrappers

- [x] 2.1 `_shared/scripts`: `ship_check._git` (local calls gain a 60 s bound reported as `Unchecked`), `chain_check._gh`, `check_spec_proof._git` (120 s, a timeout raises `CheckerError`), `git_state._current_branch` (10 s, fail-closed). Existing tests pass unchanged.
- [x] 2.2 `setup_guard._git` (60 s, `Unchecked`), the four git calls in `check_fact_paths.py`, `check_cite_drift._git`, `manual_worktree.run_git` (`via_c_flag`), `annotations_store.repo_root` (`via_c_flag`). Existing tests pass unchanged.
- [x] 2.3 `probe_state.py`: git and gh calls go through `_proc`; the root is resolved in `main()` and a failure exits 2 with git's reason and no JSON.
- [x] 2.4 `lib/log_run.py`'s root lookup uses `_proc.toplevel`; `spec_to_pr_aggregate.py` drops its copies of `_git_toplevel`, `_runs_dir` and `ROUND_TRIGGERS` and reads them from `log_run`.

## 3. Tests

- [x] 3.1 A consistency test carrying `requirement: plugin-distribution / A shipped script never waits on git or gh without limit`: every subprocess spawn in a shipped non-hook script is in `_proc.py` or on a named non-git list, and a `_proc.run` call without a timeout is refused; plus per-script tests that a timeout reports as could-not-run.
- [x] 3.2 A test carrying `requirement: change-workflow / The resume probe never guesses the repository`: `probe_state.py` run outside a repository exits 2, names git, and prints no JSON.
- [x] 3.3 Update the tests and mutation batches whose anchors or imports moved; `test_mutation_batches_preflight.py` passes.
- [x] 3.4 Byte-identical proof, in the session scratchpad: base (`git archive`) against new for each touched script that writes files (`setup_guard.py snapshot`, `check_cite_drift.py --fix`, `manual_worktree.py`, `log_run.py`, `annotations_store.append`), on identical fixture copies; same stdout, stderr, exit code and file bytes.
- [x] 3.5 Real-file check: the read-only scripts run on copies of this repo's real inputs (facts file, ledger, a change) with the same output as base.

## 4. Docs

- [x] 4.1 docs and spec map: `DEVELOPER-GUIDE.md` (§11 script table: `_proc.py` row, `_git_common.py` row moved), `CHANGELOG.md` (Unreleased entry); none affected: `README.md`, `CLAUDE.md`, `.claude/plugins/cla/README.md`, `docs/rule-ledger.md` (no line guards these scripts), `openspec/spec-map.md` (it links specs, not requirements). A grep for the moved names finds one stale line this change may not edit: `spec-to-pr/SKILL.md:26` still says `scripts/_git_common.branch_name()`; the skill bodies belong to a later change, which corrects it to `_shared/scripts/_git_common.branch_name(change, root)`.
