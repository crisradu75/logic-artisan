## 0. Baseline (before any hook edit)

- [x] 0.1 Record every hook-script input the base commit's hooks suite sends, with its cwd and env, by a throwaway pytest plugin in the session scratchpad; this is the input set for task 3.8. Not checked in.

## 1. Declarations in each guard

Tasks 1 and 2 land in one commit: the tree does not run between them.

- [x] 1.1 Add `HOOK_CLASS`, `HOOK_WORST_CASE_SECONDS` and, where they apply, `HOOK_BEST_EFFORT` and `HOOK_READS_COMMAND_ONLY` to the 11 Bash-dispatcher guards, each figure's arithmetic beside it, as literal assignments; no guard logic changes.
- [x] 1.2 The same for the 4 Edit/Write guards.
- [x] 1.3 `_destructive_git_probes.py` owns its probe budget as a constant instead of reading the central table; a test pins it equal to `ask-destructive-git.py`'s declared cost.
- [x] 1.4 Repoint the prose comments in hooks that name the central table or a dispatcher list at the guard's own declaration (`ask-broad-git-add.py`, `ask-staged-debug-tag.py`, `warn-lossy-merge-resolution.py`, `warn-stacked-pr-merge.py`, `warn-stray-scratch-artifact.py`, `warn-wholesale-rewrite.py`, `_destructive_git_rules.py`, `_destructive_git_probes.py`).

## 2. One loop

- [x] 2.1 In `_dispatch_lib.py`, replace the `HOOK_WORST_CASE_SECONDS` table with the declaration reader and its sanity check (known class, finite cost within the handler timeout, best-effort only on `ask`, boolean flags), and the literal-source reader for a guard that fails to load.
- [x] 2.2 Add `run_dispatch()`: load and classify each guard, skip or run it, run it per wrapper part unless it reads the command only, and merge blocks, asks and warnings.
- [x] 2.3 Its output: read a guard's stdout context on both dispatchers, put the skip notice and earlier warnings ahead of a block, join notes with a newline and cap the context once on the serialized payload, print one answer, return the exit code and whether an enforcing guard could not run.
- [x] 2.4 Reduce both dispatchers to their guard list, `GUARD_NOT_RUN` (set by `main()` from `run_dispatch()`'s return), `_fail_closed` and, for Bash, the size cap and wrapper reading; remove the history comments.

## 3. Tests

- [x] 3.1 Wiring tests keep every existing pin, read from the declarations: sane values for every dispatched guard, the enforcing sum fits, per-part enforcing guards cost 0, every skippable guard admissible on an idle budget, warn guards cannot block or ask, best-effort guards can ask and never block, the exact best-effort set, the per-guard enforcing pins, skippable after enforcing in the Bash order.
- [x] 3.2 A wiring test that the literal-source reader agrees with the loaded module for every guard, and one that the two `_fail_closed` copies are identical.
- [x] 3.3 Move `test_dispatch.py`'s fakes onto the shared loop's seams and give fake guard files their declarations; add tests for an undeclared guard (run as enforcing, a context line names it) and a load failure classed from its source.
- [x] 3.4 Update the other tests that read the table or a dispatcher list (`test_ask_destructive_git.py`, `test_ask_broad_git_add.py`, `test_warn_lossy_merge_resolution.py`, `test_warn_wholesale_rewrite.py`, `test_dispatch_lib.py`) to read the declarations; `test_copilot_hooks.py` still passes, the flagged ask still becomes a deny.
- [x] 3.5 Tests carrying `requirement: guard-hooks / A guard that could not run asks first`: an enforcing guard that fails to load asks on each dispatcher; a best-effort one does not.
- [x] 3.6 Tests carrying `requirement: guard-hooks / A warning guard that could not run is reported` and `requirement: guard-hooks / A shortage of hook time drops only warnings` (block and ask survive a spent budget, the skip stays out of context).
- [x] 3.7 Tests carrying `requirement: guard-hooks / Every guard warning reaches the agent` (a Bash guard's stdout context now reaches the agent) and `requirement: guard-hooks / A block carries the earlier warnings and skips` (an Edit/Write block names the skipped date check).
- [x] 3.8 Replay task 0.1's inputs through the base commit's hooks (`git archive`) and the new ones: as recorded, with a spent budget, and (a sample) with each guard broken in turn; compare stdout, stderr, exit code and firing-log rule names byte for byte, and explain every difference; none changes an exit code or a decision. Throwaway script in the session scratchpad; a base-against-base run shows zero differences.

## 4. Mutation batch

- [x] 4.1 Repoint the batches whose anchors moved (`plugin-tests/mutants/hooks/`: `test_dispatch_lib.py`, `test_hooks_wiring.py`, `test_ask_destructive_git.py`, `test_ask_broad_git_add.py`, `test_ask_plugin_cache_edit.py`, `test_ask_secret_in_checkpoint.py`, `test_copilot_hooks.py`, `test_dispatch_oversize.py`), each still finding its anchor.
- [x] 4.2 Add `plugin-tests/mutants/hooks/test_dispatch.py` for `run_dispatch()` and the declaration reader; required because guard-hook files are rewritten.
- [x] 4.3 Run that batch serially, with no reviewer reading the tree; every planted bug is killed or explained.

## 5. Docs

- [x] 5.1 docs and spec map: `DEVELOPER-GUIDE.md` ("Adding a guard hook" and §8's guard-wiring prose), `cla.io/project-facts.md` (the lockstep line), `docs/evidence.md` ("The guard dispatchers never exit non-zero to report a failed guard"), `openspec/spec-map.md` if it lists guard-hooks requirements; none affected: `README.md`, `CLAUDE.md`, `.claude/plugins/cla/README.md`, `docs/rule-ledger.md`, `CHANGELOG.md`, each after a grep for the dispatcher lists and the table finds nothing to change.
