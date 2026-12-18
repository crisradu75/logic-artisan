## Why

The shipped scripts under `skills/*/scripts/`, `_shared/scripts/` and `lib/` each run git or gh
through their own wrapper, with their own timeout and decoding choices. Several set no timeout at
all (`ship_check.py` for local calls, `setup_guard.py`, `check_spec_proof.py`, `git_state.py`), so a
hung git leaves the calling skill waiting with no answer. A "common" module lives inside one skill
(`spec-to-pr/scripts/_git_common.py`), and when git cannot name the repo root it falls back to the
working directory, so the resume probe can answer about the wrong tree. `spec_to_pr_aggregate.py`
keeps copies of `lib/log_run.py`'s ledger-directory resolver and round-trigger list, held equal only
by tests.

Budget: protected

## What Changes

- New `_shared/scripts/_proc.py`, stdlib only: one `run()` for git or gh with a required timeout,
  UTF-8 decoding with `errors="replace"`, captured output, and a required directory (no cwd
  default). `toplevel()` names the repo root or raises an error that says git could not.
- Every git or gh wrapper in the shipped scripts (hooks excepted) calls it. Each keeps its own
  mapping from a failed start or a timeout to its exit code and message, so its output stays the
  same; the calls that had no timeout get one, and a timeout there reports as "could not run".
- `_git_common.py` moves to `_shared/scripts/`; `repo_root()` no longer falls back to the working
  directory, and the branch-prefix helpers take the repo root from their caller. `probe_state.py`
  exits 2 with git's reason when it cannot find the root.
- `spec_to_pr_aggregate.py` reads `_runs_dir` and `ROUND_TRIGGERS` from `lib/log_run.py`.
- DEVELOPER-GUIDE §11's script table gains `_proc.py` and moves the `_git_common.py` row.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `plugin-distribution`: shipped scripts bound every git or gh call and report a call that hung
  or could not start as could-not-run.
- `change-workflow`: the resume probe stops with git's reason instead of probing the working
  directory when git cannot find the repo root.

## Impact

Shipped scripts: `_shared/scripts/` (`_proc.py` new, `_git_common.py` moved, `ship_check.py`,
`chain_check.py`, `check_spec_proof.py`, `git_state.py`), `cla-setup/scripts/` (`setup_guard.py`,
`check_fact_paths.py`), `multi-pr/scripts/check_cite_drift.py`,
`new-worktree/scripts/manual_worktree.py`, `annotate/scripts/annotations_store.py`,
`spec-to-pr/scripts/probe_state.py`, `spec-to-pr-retro/scripts/spec_to_pr_aggregate.py`,
`lib/log_run.py`. Tests under `plugin-tests/tests/` for those areas, the mutation batches whose
anchors moved, `DEVELOPER-GUIDE.md` §11. No hook and no `SKILL.md` changes.
