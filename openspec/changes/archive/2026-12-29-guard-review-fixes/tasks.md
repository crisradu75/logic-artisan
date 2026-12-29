## 1. Guards

- [x] 1.1 A `cd` with no target is a directive; `cdk deploy`, `cd-tool x` and `(cd)` stay allowed; blocked in a subagent too. Tests carry `requirement: guard-hooks / A cd inside a shell command is blocked`.
- [x] 1.2 A `..` target of `rm`, `rmdir`, `unlink`, `touch`, `ln`, `rsync` and the PowerShell delete and write cmdlets asks; a source, a `-Value` and an inside path stay silent. Tests carry `requirement: guard-hooks / A write outside the checkout through .. asks first`.
- [x] 1.3 A force, hard or delete flag after a backtick line break or after `2>&1` / `&>log` asks; a flag of a later command does not. Tests carry `requirement: git-guards / A force-push, hard reset or forced branch delete asks first`.
- [x] 1.4 `guard-bash-text` and `block-dishonest-commit` raise on an internal error and stay silent on bad JSON. Tests carry `requirement: guard-hooks / A guard that could not run asks first`.
- [x] 1.5 The firing log writes nothing through a linked `cla.io` or `guard-log` and rolls over past its cap; tested.
- [x] 1.7 A `git push` from a clone with no `pre-push` hook prints a note and no prompt; a clone with any `pre-push`, a command that does not push, and a git that cannot answer get none. Tests carry `requirement: git-guards / A push from a clone with no pre-push hook is noted`.
- [x] 1.6 `ask-plugin-cache-edit` compares Windows-shaped paths by their parts; tested on any host.

## 2. Docs

- [x] 2.1 docs and spec map: `CHANGELOG.md`, `.claude/plugins/cla/README.md` and `DEVELOPER-GUIDE.md` (guard tables and known misses), or none affected: `docs/rule-ledger.md` (no rule added or reworded), `openspec/spec-map.md` (no capability added).
