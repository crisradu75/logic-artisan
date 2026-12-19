# Mutation gate for review fixes (the "Mutation gate" of `SKILL.md`'s Review; "the fix commit" is its "Commit the fixes")

2. **Mutation gate (by hand, not an automated mutation batch; required before the commit in "Commit the fixes" in `SKILL.md`, for every fix of a blocking finding and every guard-hook rewrite, per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`).** Such a fix
   is a change like any other and earns the same evidence the original code needed —
   "the reviewer's finding is now handled" is not that evidence. Break **what the fix
   touches**, not only what it targets: correcting one return path routinely breaks another. Do each one by hand: edit the code so the defect is back, run the affected
   test, confirm it FAILS, then restore the edit exactly — a test that still passes has not been
   shown to catch anything, and an unrestored edit ships the defect. Stage the fix first (`git add
   <path>`), then restore each mutant with `git checkout -- <path>`. Unstaged, that checkout
   discards the fix along with the mutant, and so does `git stash`. Re-stage after every further
   edit to the fix, or the next restore reverts that edit. The `ask-destructive-git` hook prompts
   before this checkout, because the mutated file differs from the index. The backup route needs no
   prompt, so take it under `--unattended`, where nobody can answer one, and attended whenever you
   would rather not stop on it. Back up the fixed file, before any mutant, to the session scratchpad. Copy it
   back after each mutant. Re-copy the backup after every further edit to the fix, or the next
   copy-back reverts that edit. Never put a backup anywhere else outside the checkout. A delegate
   briefed per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md` follows that brief's own mutation route instead. It mutates a
   scratchpad copy, never the live file. Its result is not verified against the live tree. The
   orchestrator treats it as unverified and runs the mutant itself before committing. **A test that DOES fail is
   not thereby correct: read the assertion that killed the mutant and confirm it states the
   behaviour you want.** A test written from a wrong mental model kills mutants exactly as
   reliably as a right one, and the green result reads as confirmation. Worst where the mutant
   is the *simpler* form of the code: if the simpler form is right, the test defending the
   original is defending the bug. Full rule and the case that produced it:
   `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/test-quality-gates.md`, "How planting goes wrong".
   Fix a surviving mutant, or name it in the final report with a reason. A clean
   run is evidence about the mutants you thought of and nothing else.
