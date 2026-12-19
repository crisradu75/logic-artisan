## Why

Issue #642 lists seven leftovers from the proc-helper review of the stdlib scripts the plugin ships.
Each was checked against the tree. Three are real defects. On Windows `_proc.run` looks gh up with
`shutil.which`, which searches the working directory first, so a `gh.cmd` at a repo's root would run.
`chain_check.py` imports `ship_check` before anything puts its folder on `sys.path`, so it fails
under `python -I`. `check_spec_proof.py` never turns bytecode writing off, so its imports write
`__pycache__` into an installed plugin. The rest are error messages that drop a reason, and gaps in
the scan that keeps process starts in `_proc`.

## What Changes

- `_proc` finds gh on PATH's absolute entries only, applying PATHEXT itself; the working directory
  and relative entries are skipped. git keeps its bare name.
- `chain_check.py` puts its own folder on `sys.path` before its imports; `check_spec_proof.py` sets
  `sys.dont_write_bytecode`. A new test runs the four shared entry scripts from a copy under
  `python -I` and checks that they start and write no bytecode, which the in-process tests could not
  see.
- `log_run.py`'s refusal outside a repository carries git's reason. `git_state.py`'s
  `_current_branch` returns its reason with the branch, so the JSON error and the stderr line name
  a timeout or git's message. `check_fact_paths.py` prints why git was skipped and which root the
  `.claude` walk checks instead. Annotate's `repo_root` warning names the root it falls back to.
- The spawn scan also sees bare names imported from `subprocess`, any `subprocess` alias, and
  `os.system`, `os.popen` and the `os.exec*`/`os.spawn*` family, and a command string's first word.
- Docs: CHANGELOG, DEVELOPER-GUIDE §11 script table.

No spec delta: no interface or outcome a user relies on changes; the fixes are internal lookups and
message wording.

**Left out:**
- A git started through a variable in the three exempted files: catching it needs data-flow
  analysis, and the exemptions are reviewed by name in `_NOT_GIT`.
- `probe_state.py` and `check_spec_proof.py` resolve `openspec` with `shutil.which` too: outside
  this issue's items; the same fix applies if wanted.
- `_current_branch` hang test location: it is `test_a_hung_git_is_fail_closed_in_git_state` in
  `test_git_calls_go_through_proc.py`, now also pinning the timeout reason.
