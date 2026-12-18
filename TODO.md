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

## Deferred from PR #625 (rule-duplicates) — 2026-12-18

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Suggestion] .claude/plugins/cla/skills/lite-pr/SKILL.md:116 "From that set, run the roles…" follows the protected set and can read as applying to it only; say "From whichever set applies".
- [Suggestion] lite-pr/SKILL.md:116: the model sentence (copied from model-routing.md) names three roles; the narrow agents' `sonnet` is reached only through review-dispatch.md. Any change goes in model-routing.md first.
- [Minor][ pre-existing] lite-pr/SKILL.md:120,126: lite-pr's fix round closes a finding on the edit and never cites INT-CAP (review-integrity.md); a doc fix closes on the edit alone.
- [Suggestion][ suspected] .claude/plugins/cla/skills/review-change/references/checklist.md:206: the pointer says to read review-integrity.md before the verdict; INT-SYC governs Step 2's verification, so read it before Step 2 too.
- [Suggestion] plugin-tests/tests/consistency/test_review_integrity_single_source.py: the defining phrases are exact and case-sensitive (a lightly reworded definition slips past), and any bold span or "re-read of the corrected hunk" in a citation would false-fail.
- [Suggestion][ pre-existing] plugin-tests/tests/consistency/test_reviewer_dispatch.py:182: Revise's model pin checks fragments; "`opus`" anywhere satisfies the high-risk half. Pin the sentence as lite-pr's is.
- [Suggestion][ pre-existing] .claude/plugins/cla/README.md:14: the glossary example gives the default list but not the always-protected floor.
- [Suggestion][ suspected] docs/rule-ledger.md review-integrity.md entries: the origin SHAs (9cd5f32f, ee4034ad) were carried from the old entries, not re-verified.

## Deferred from PR #626 (one-dispatcher) — 2026-12-18

**Deferred-Known-Issue** (out of scope: fixing it changes a decision, which this PR promised not to):
- [Important][ pre-existing] .claude/plugins/cla/hooks/_dispatch_lib.py `run_dispatch`: the unread-wrapper-parts ask does not raise the returned `GUARD_NOT_RUN`, so on Copilot an unread wrapper body stays an ask while a misdeclared guard's skipped parts deny. Raise the flag for it, or name it beside the oversize ask as a deliberate exception in `copilot-pretooluse.py`.

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Suggestion] _dispatch_lib.py `run_dispatch`: a misdeclared guard asks and raises the flag even with no wrapper parts (every Edit/Write call, an unwrapped Bash command), where nothing went unchecked and "ran on the command only, not on each wrapped part" misleads; gate the ask and flag on `part_inputs`, keep the context notice. Fails safe; the wiring tests stop a misdeclaration shipping. (round 2, both reviewers)
- [Suggestion] _dispatch_lib.py: the dispatcher's own asks (misdeclared, errored-enforcing) are appended after the guards' asks, so `compose_output` truncates them first when the asks overflow; the decision survives, the explanation may not. Put them first.
- [Suggestion] dispatch-bash-pretooluse.py / dispatch-edit-write-pretooluse.py / copilot-pretooluse.py `GUARD_NOT_RUN` comments and `run_dispatch`'s return docstring still say the flag means a guard failed to load or crashed; it also means a misdeclared guard.
- [Suggestion][ pre-existing] _dispatch_lib.py `load_declared_hook` catches `Exception` only: a guard raising `SystemExit` at import escapes the loop and the dispatcher's own `except Exception`. The loop now loads skippable guards before the budget check, so it reaches guards the base skipped.
- [Suggestion][ pre-existing] _dispatch_lib.py `extract_ask`: stdout that is not exactly one JSON object (two objects, trailing text) drops a guard's ask; no shipped guard does this.
- [Suggestion] _dispatch_lib.py `run_hook_file` has no shipped caller left; only `test_dispatch_lib.py` uses it. Remove it or say it is kept for tests.
- [Suggestion] plugin-tests/tests/hooks: untested: `declaration_from_source` last-wins and a later non-literal assignment unsetting a name; `extract_context` on a non-dict payload or `hookSpecificOutput`; the dispatcher's own firing-log entries; an enforcing guard crashing on a part under a spent budget; `HOOK_READS_COMMAND_ONLY` run counts for `ask-destructive-git` and the lossy-merge guard.
- [Suggestion] plugin-tests/tests/hooks/test_hooks_wiring.py: `test_dispatcher_caps_its_output` reads `run_dispatch`'s source text; the behavioural cap tests in `test_dispatch.py` now cover it, so the source pin could go.
