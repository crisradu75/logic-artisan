# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

## Deferred from PR #622 (save-permissions-more-dead-forms) — 2026-12-18

**Suggestions** (low-priority PR-review residue):
- [Suggestion][ suspected] .claude/plugins/cla/skills/save-permissions/scripts/merge_permissions.py `dead_reason` compound branch: for a subcommand led by a wrapper Claude Code strips (`timeout 5 a && b`), the suggested `Bash(timeout 5 a)` may itself never match, since matching runs on the stripped `a`; the flag is right, the suggestion could name the stripped command.
- [Suggestion] plugin-tests/tests/skills/save-permissions/test_save_permissions_spec.py `_LIVE`: no case for a leading empty segment (`Bash(&& a)`), `WebSearch( * )` with spaces, or `Bash(a ||)`; each shares a branch already tested.

## Deferred from the autopilot run of 2026-12-18 (save-permissions)

- [suspected, Important] save-permissions `merge_permissions.py`: the compound-Bash colon check no longer allows whitespace before the colon, so `Bash(command :a && b)` is now refused (exit 3) where it was left alone; whether Claude Code reads `command :` as the parameter form decides it. (pr-622 re-check, both reviewers)
- [pre-existing, Suggestion] save-permissions SKILL.md step 3: "If there are none, say so and stop" comes before the dead-entry list, so with no new permissions the dead entries step 2 found are never shown.
- [Suggestion] save-permissions SKILL.md: "split only at `) and Bash(`" can read as dropping the `)` and `Bash(` around each cut; say "split between `)` and ` and Bash(`".
- [test-only, Suggestion] `test_save_permissions_spec.py`: `rsplit("; use ", 1)` would cut a suggestion whose quoted subcommand holds `; use `.

## Deferred from the docs-cleanup PR review

- [Suggestion] plugin-tests/tests/consistency/test_docs_name_shipped_paths.py:153-154: the comment still describes the root README's tree diagram and path floor; the README left `_DIAGRAM_FLOORS`, so reword it.
