# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

## Deferred from PR #622 (save-permissions-more-dead-forms) — 2026-12-18

**Suggestions** (low-priority PR-review residue):
- [Suggestion][ suspected] .claude/plugins/cla/skills/save-permissions/scripts/merge_permissions.py `dead_reason` compound branch: for a subcommand led by a wrapper Claude Code strips (`timeout 5 a && b`), the suggested `Bash(timeout 5 a)` may itself never match, since matching runs on the stripped `a`; the flag is right, the suggestion could name the stripped command.
- [Suggestion] plugin-tests/tests/skills/save-permissions/test_save_permissions_spec.py `_LIVE`: no case for a leading empty segment (`Bash(&& a)`), `WebSearch( * )` with spaces, or `Bash(a ||)`; each shares a branch already tested.

## Deferred from PR #624 (autopilot-spec) — 2026-12-18

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Important][ pre-existing] .claude/plugins/cla/skills/autopilot/SKILL.md "The test gate before a merge": the table records a PR that changes no source-affecting path as `gate skipped`, then says "A gate with nothing to run is not a pass"; whether a docs-only PR merges is unclear. The `autopilot` spec leaves it open; settle it in the skill, then in the spec.
- [Important][ pre-existing] openspec/specs/autopilot/spec.md: "A conflicting PR is left open too, not rebased" (autopilot SKILL.md, two-fix-rounds paragraph) is in neither the spec nor a test.
- [Suggestion] openspec/specs/autopilot/spec.md: a queued or auto-merge PR counting as not merged (shared chain-merge steps) and "once a branch has been reviewed, nothing unrelated is added to it" are not stated.
- [Suggestion][ pre-existing] autopilot SKILL.md stops not in the spec or pinned: run notes not ignored ("run /cla:cla-setup first"), a known-failing test failing the item, an Archive validation failure failing the item, a host refusal setting `merging stopped`.
- [Suggestion] plugin-tests/tests/skills/autopilot/test_autopilot_promises.py: `test_a_merge_needs_a_green_gate_on_the_exact_head` pins "A gate with nothing to run is not a pass", which the reworded requirement does not rely on; the dependents test pins the section heading (ordering, not skipping); the review test pins "Two fix rounds per item", which the requirement does not state.
- [Suggestion] test_autopilot_promises.py: the cleanup test pins autopilot's prose only, not the shared multi-pr cleanup steps it cites; the resume test does not pin "merged items are not redone".
- [Suggestion][ suspected] .claude/plugins/cla/skills/multi-lite/SKILL.md description: the trigger 'work through these small fixes' is close to lite-pr's and multi-pr's phrasing; 'work through these small fixes from my decisions doc' would tie it to the doc.

## Deferred from the autopilot run of 2026-12-18 (save-permissions)

- [suspected, Important] save-permissions `merge_permissions.py`: the compound-Bash colon check no longer allows whitespace before the colon, so `Bash(command :a && b)` is now refused (exit 3) where it was left alone; whether Claude Code reads `command :` as the parameter form decides it. (pr-622 re-check, both reviewers)
- [pre-existing, Suggestion] save-permissions SKILL.md step 3: "If there are none, say so and stop" comes before the dead-entry list, so with no new permissions the dead entries step 2 found are never shown.
- [Suggestion] save-permissions SKILL.md: "split only at `) and Bash(`" can read as dropping the `)` and `Bash(` around each cut; say "split between `)` and ` and Bash(`".
- [test-only, Suggestion] `test_save_permissions_spec.py`: `rsplit("; use ", 1)` would cut a suggestion whose quoted subcommand holds `; use `.

## Deferred from the docs-cleanup PR review

- [Suggestion] plugin-tests/tests/consistency/test_docs_name_shipped_paths.py:153-154: the comment still describes the root README's tree diagram and path floor; the README left `_DIAGRAM_FLOORS`, so reword it.
