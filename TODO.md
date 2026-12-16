# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- No spec scenario covers an overlay that changes a report field another skill reads.
- The untrusted-text rule covers issue and PR text only, not web pages or other tool results; owner to decide whether to widen it.
- Ship's `Checks:` list in `lite-pr/SKILL.md` does not name the no-seam note; the rewrite scenario does not check the `Checks:` line.
- `test_lite_pr_triggers_name_their_references.py` lists only some of lite-pr's references; consider a glob over `references/` instead of a hand list.
- Make the shared "before the move" wording plain in all skills and its test (`test_overlays_are_reachable.py`); consider moving new-worktree's resolver block if `test_skill_lint.py` is relaxed.
- `save-permissions` step 5 verification is optional and cannot catch an accepted-but-dead entry.
- `_shared/references/orchestration-economy.md` says to use `gh pr checks` for green; it does not cover a repo with no CI, where there are no checks to read.
- `test_the_stamp_reaches_the_dispatcher_deadline` (`test_hooks_wiring.py`) failed once in a full `-n 4` run (8.5s left, needs more than 10) and passed alone; it may be sensitive to machine load.
- `test_rule_ledger.py`: on Windows a ledger heading with the wrong letter case or backslashes passes the sweep but would fail on Linux; compare against the real on-disk name.
- `test_rule_ledger.py`: the duplicate-heading check compares raw text, so `skills/./x/SKILL.md` and `skills/x/SKILL.md` count as two sections; compare resolved paths. A copied entry line is not reported either.
- `test_rule_ledger.py`: the `not origin` branch in `entry_problems` is unreachable now that the parser rejects an empty field; drop it.
- `docs/rule-ledger.md` header: list every shape rule the sweep test checks (entry floor, stray lines, non-empty sections).
