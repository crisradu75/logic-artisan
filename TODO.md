# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

## Deferred from PR #622 (save-permissions-more-dead-forms) — 2026-12-18

**Suggestions** (low-priority PR-review residue):
- [Suggestion][ suspected] .claude/plugins/cla/skills/save-permissions/scripts/merge_permissions.py `dead_reason` compound branch: for a subcommand led by a wrapper Claude Code strips (`timeout 5 a && b`), the suggested `Bash(timeout 5 a)` may itself never match, since matching runs on the stripped `a`; the flag is right, the suggestion could name the stripped command.
- [Suggestion] plugin-tests/tests/skills/save-permissions/test_save_permissions_spec.py `_LIVE`: no case for a leading empty segment (`Bash(&& a)`), `WebSearch( * )` with spaces, or `Bash(a ||)`; each shares a branch already tested.
