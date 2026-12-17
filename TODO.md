# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- No spec scenario covers an overlay that changes a report field another skill reads.
- `save-permissions` step 5 verification is optional and cannot catch an accepted-but-dead entry.
- No spec scenario covers a no-seam note on lite-pr Ship's `Checks:` line (change-workflow spec, "The pull request says what was checked").
- Untrusted-text rule (`runtime-rules.md` section 5): when a session reviews a checked-out PR branch, the PR author may have edited `CLAUDE.md`, project facts or overlays; the rule still names them as directing the session.
- Untrusted-text rule: a docs page or search result full of how-to steps ("run `npm install x`") now counts as text that asks the session to do something, so the tell-the-user duty may get noisy. Loosening it for how-to steps was rejected because a planted command could then pass as a step; owner to decide whether the noise needs wording.
- `review-agents` spec: no scenario pins that a guard hook's block still stops the command under the widened untrusted-text rule.
- `test_lite_pr_triggers_name_their_references.py`: the `>= 7` floor in the glob test has no comment saying it should trip when a reference is removed, and the test name still says "moved reference".
- `test_rule_ledger.py`: on Windows a ledger heading with the wrong letter case or backslashes passes the sweep but would fail on Linux; compare against the real on-disk name.
- `test_rule_ledger.py`: the duplicate-heading check compares raw text, so `skills/./x/SKILL.md` and `skills/x/SKILL.md` count as two sections; compare resolved paths. A copied entry line is not reported either.
- `test_rule_ledger.py`: the `not origin` branch in `entry_problems` is unreachable now that the parser rejects an empty field; drop it.
- `docs/rule-ledger.md` header: list every shape rule the sweep test checks (entry floor, stray lines, non-empty sections).
