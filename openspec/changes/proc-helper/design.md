## Context

Trigger: a cross-cutting change. One helper replaces the subprocess code of a dozen shipped
scripts in six skills and `lib/`.

## Decisions

**`_proc.run()` raises; each caller maps.** `run(tool, args, *, cwd, timeout, ...)` returns the
`CompletedProcess` and lets `OSError` and `subprocess.TimeoutExpired` propagate unchanged. Each
script keeps a thin adapter that turns them into its own error (`Unchecked`, `CannotRun`,
`GitError`, a synthetic result, `None`), which is what keeps every exit code and message the same.
- Rejected: a result object with an `error` field. Every caller would need new mapping code, and
  the old messages would have to be rebuilt from it.

**The directory is required, never defaulted.** `cwd` is a required keyword; `None` or an empty
value raises `ValueError`. A caller whose repo is the process working directory by design
(`check_fact_paths.py`, `log_run.py`) passes `Path.cwd()` itself. `via_c_flag=True` (git only)
hands the directory to git as `-C <dir>` instead, for the two callers that did that, so a missing
directory stays git's own error and not an `OSError`.
- Rejected: defaulting to the working directory, the fallback this change removes.
- Rejected: dropping `-C` for `cwd=`; a pruned worktree path in `manual_worktree.py` would then
  raise instead of returning git's non-zero exit.

**The timeout is required.** No default, so each call site states its bound. New bounds: 60 s for
`ship_check.py`'s local calls and `setup_guard.py`, 120 s for `check_spec_proof.py` (it lists every
file), 10 s for `git_state.py`. A timeout there now reports as could-not-run (exit 2, or
`git_state.py`'s fail-closed exit 1).
- Rejected: one module-wide default; it hides the bound from the reader of the call.

**`run()` resolves gh with `shutil.which` and starts git by its bare name.** `probe_state.py` and
`chain_check.py` already resolved gh that way, so an npm or scoop `.cmd` shim starts on Windows.
git keeps the bare name every other git call used: on Windows `which` searches the working
directory first and applies PATHEXT, so it would let a `git.cmd` committed at a repo's root run
in place of git.
- Rejected: `which` for both; review found it widens that exposure to every git call.

**`_git_common.py` moves to `_shared/scripts/` and keeps its name.** Its branch-prefix helpers take
the root from the caller, so `probe_state.py` resolves the root once and a failure stops the probe
with exit 2 before any phase is read. The name stays because `spec-to-pr`'s `SKILL.md` names
`_git_common.branch_name()`, and this change does not edit skill bodies.
- Rejected: folding it into `_proc.py`; branch naming is not process running.

**Loading by path.** A script outside `_shared/scripts/` puts that folder on `sys.path` from its
own `__file__` and turns bytecode writing off, as `chain_check.py` does for `ship_check.py`, so it
works under `python -I` and writes nothing into an installed plugin.
- Rejected: `importlib` loading by file; two scripts importing `_proc` would get two module
  copies, and tests that patch `subprocess.run` would still reach both, so it buys nothing.

**The aggregator imports `lib/log_run.py`.** `_runs_dir` and `ROUND_TRIGGERS` come from the writer,
so the reader cannot drift. Importing `log_run.py` runs nothing but its path setup (`_shared/scripts` on `sys.path`,
bytecode writing off).
- Rejected: keeping the copies with their drift tests; the brief asks for one source.

**Hooks are out of scope.** They load through the dispatcher and a later change owns them.

## Risks

- A script that now has a timeout could time out on a very large repo where it used to finish
  slowly. The bounds match the ones the sibling scripts already use for the same kind of call.
