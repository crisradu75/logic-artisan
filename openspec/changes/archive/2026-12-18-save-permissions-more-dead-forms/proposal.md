# save-permissions: two more dead forms, named limits and output fixes

Budget: protected

## Why

Six follow-ups from the review of `save-permissions-dead-entries` (issues #615 to #620):

- A `Bash(...)` rule written for a whole compound command (`Bash(git add . && git commit -m x)`)
  is saved without a word, though Claude Code matches each subcommand on its own (#616).
- `WebSearch(x)` is let through as live; Claude Code's tools reference says a bare `WebSearch` is
  the only form (#617, in part).
- Drive-letter rules (#615), mis-cased tool names and `Bash(command:...)` on an allow list (#617)
  have no verdict, and the reason is not stated where a reader of the script or skill would look.
- `-h` prints exit code 3 cut off from the EXIT CODES list (#618).
- Nothing tests the last-resort escape of a character UTF-8 cannot encode (#619).
- The rule that an escape in the script's output is never copied into a rule sits in step 4 only,
  though step 3 also builds rules from that output (#620).

## What changes

- `merge_permissions.py` flags a `Bash` rule whose text, read by a deliberately small shell
  tokenizer, is two or more non-empty commands joined by `&&`, `||`, `;`, `|`, `|&` or `&` outside
  quotes, and suggests one exact rule per subcommand. A rule with a wildcard, expansion, grouping,
  redirect, comment, backslash or shell keyword is not judged (see `design.md`).
- It flags `WebSearch(<anything but *>)` and suggests `WebSearch`.
- Drive-letter rules, mis-cased tool names and `Bash(command:...)` stay unflagged; the script's
  docstring names each with the reason. Issues #615 and #617 stay open for a docs answer.
- The `-h` text lists exit code 3 with the other codes.
- A test feeds a lone surrogate and checks both output streams print it escaped, with the
  documented exit code and no traceback.
- SKILL.md states the escape rule once, before the steps, for every step that reads the script's
  output; a test pins it.

## Impact

- Ships to every installing repo and guards writes to the user's settings file: high risk.
- Specs: `permission-saving` / "A permission that can never match is not saved" gains a scenario.
- Docs: `CHANGELOG.md`, `docs/rule-ledger.md`, the script table row in `DEVELOPER-GUIDE.md`.
