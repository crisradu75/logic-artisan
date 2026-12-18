## Trigger

Security: the change rewords the rule that keeps a dispatched agent from destroying the user's
uncommitted work, a protected area (the user's own files).

## Decisions

- **Three texts, chosen by what the dispatch does.** A diff reviewer gets the diff-review rule, a
  dispatch that only reads gets the read-only block, a dispatch that builds or fixes gets the
  editing block. Why: each dispatch then carries exactly one text and none contradicts its task.
- **The editing block lives in `subagent-brief-read-only.md`, beside the read-only block.** Why:
  both are slot 3's repository-state wording; keeping them side by side shows the one difference.
  The file keeps its name, since over a dozen shipped citations and the ledger point at it.
- **"Your own files" means slot 1's scope.** Slot 1 already names exact paths, and slot 3 names
  what is off limits. Why: no new field, and a builder's scope is already checked against
  `tasks.md`.
- **A builder undoes its own edit by editing it back, never with git.** Why: `git checkout --` or
  `git restore` on its own file also wipes uncommitted content it did not write.
- **The mutation clause is kept in the editing block.** A builder mutation-tests on a scratchpad
  copy, as before. Why: the mutation gates in `revise.md` and `lite-pr` already read a delegate's
  mutant result as unverified on that basis.
- **When unsure whether a dispatch edits, it is read-only.** Why: the narrower text fails safe;
  a builder whose brief is read-only returns `blocked`, it does not lose work.

## Rejected alternatives

- Reword the read-only block to "revert or discard a file's uncommitted content" and let slot 2's
  task grant edits (the earlier TODO proposal): one block for reviewers and builders weakens what a
  reviewer is told.
- Keep one block and add an edit grant in slot 2 of every builder brief: the contradiction stays
  in the text, and a missed grant leaves a builder with a brief that forbids its task.
- Rename `subagent-brief-read-only.md`: churn across citations and the ledger for no rule change.
