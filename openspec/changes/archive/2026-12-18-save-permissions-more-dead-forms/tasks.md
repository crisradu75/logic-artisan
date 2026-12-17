# Tasks

**Every shipped edit (files under `.claude/plugins/cla/`) cites no issue or pull request number of this repo, and the script stays stdlib-only.**

## 1. The script

- [x] 1.1 `dead_reason` flags a `Bash` rule that a small tokenizer reads as two or more non-empty commands joined by an unquoted separator, suggesting one exact rule per command; a rule holding any form `design.md` excludes is not judged. A test covers dead and live compound rules.
- [x] 1.2 `dead_reason` flags `WebSearch(<not *>)` with `WebSearch` as the form to use; `WebSearch(*)` and `WebSearch` stay live. A test covers both.
- [x] 1.3 The docstring lists exit code 3 with the other exit codes and names the forms left unflagged with the reason; a test checks `-h` prints exit codes 0 to 3 in order with nothing between.
- [x] 1.4 A lone surrogate in a new entry and in a saved entry prints escaped on stderr and stdout, with exit 3 and exit 0 and no traceback; a test checks both.

requirement: permission-saving / A permission that can never match is not saved — `test_dead_reason_flags_the_documented_dead_forms_and_no_live_one`, `test_a_compound_command_rule_is_refused_with_one_rule_per_command`.

## 2. The skill

- [x] 2.1 SKILL.md states once, before the steps, that an escape in the script's output is never copied into a rule, for steps 2 to 5; step 4 no longer carries its own copy. A test pins the sentence's place and that it occurs once.

## 3. Real-file check

- [x] 3.1 `--list-dead` and `dead_reason` run read-only on copies of real settings files in `scratchpad/save-permissions-615/`; every new flag is checked by hand, and no live entry is flagged.

measured: 30 copied settings files holding 1414 rules (allow, deny and ask); old and new `--list-dead` both flag 9 entries, 0 new flags and 0 dropped; no copy changed.

## 4. Docs

- [x] 4.1 docs and spec map: `CHANGELOG.md`, `docs/rule-ledger.md`, `DEVELOPER-GUIDE.md` (script table row); none affected: `README.md`, `CLAUDE.md`, `.claude/plugins/cla/README.md` and `openspec/spec-map.md` name the skill or capability, not its checks.
