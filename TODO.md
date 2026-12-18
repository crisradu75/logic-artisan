# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

## Deferred from PR #622 (save-permissions-more-dead-forms) — 2026-12-18

**Suggestions** (low-priority PR-review residue):
- [Suggestion][ suspected] .claude/plugins/cla/skills/save-permissions/scripts/merge_permissions.py `dead_reason` compound branch: for a subcommand led by a wrapper Claude Code strips (`timeout 5 a && b`), the suggested `Bash(timeout 5 a)` may itself never match, since matching runs on the stripped `a`; the flag is right, the suggestion could name the stripped command.
- [Suggestion] plugin-tests/tests/skills/save-permissions/test_save_permissions_spec.py `_LIVE`: no case for a leading empty segment (`Bash(&& a)`), `WebSearch( * )` with spaces, or `Bash(a ||)`; each shares a branch already tested.

## Deferred from PR #633 (autopilot-gate-and-conflict) — 2026-12-18

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Important][ pre-existing] .claude/plugins/cla/skills/_shared/references/chain-merge.md step 3 "The PR changes no source-affecting paths → nothing to gate" names no path list; `/cla:lite-pr`'s Test phase reads `git status --porcelain`, which step 1's clean-tree check leaves empty, so on the multi-lite and multi-pr merge path a source PR could read as docs-only and skip the full gate. autopilot now names its own list; chain-merge needs the same (`git diff --name-only --no-renames origin/<base-branch>...<head_sha>` after a fetch, a failed or empty list counting as source).
- [Suggestion][ pre-existing] .claude/plugins/cla/skills/multi-lite/references/candidate-loop.md step 8 "Never rebase a `conflicts` PR" says nothing about resolving it with a merge commit, which chain-merge step 5 leaves to the skill.
- [Suggestion][ suspected] plugin-tests/tests/skills/autopilot/test_autopilot_promises.py: the docs-only test does not pin lite-pr's "Treat any path not clearly docs as source-affecting", the rule that sends an unknown path to the gate.
- [Suggestion][ pre-existing] .claude/plugins/cla/skills/autopilot/SKILL.md step 5 picks `comment-analyzer` "for a docs-only diff" without naming where the path list comes from (reviewer choice only, not the merge).
- [Suggestion][ pre-existing] autopilot SKILL.md step 1 of "Each item" skips a dependent but does not say to record the reason in its row, which the spec's dependents scenarios expect.
- [Suggestion] openspec/specs/autopilot/spec.md: the conflicting-PR requirement's dependents clause overlaps "Dependents of an unmerged item are skipped"; kept because the owner's decision names it.
- [Suggestion] .claude/plugins/cla/skills/autopilot/SKILL.md "The test gate before a merge": "the path list `git fetch …`, then `git diff …`, print" reads as if the fetch prints paths; say "the paths `git diff …` prints after `git fetch origin <base-branch>`". (round-2 re-check)
- [Suggestion] autopilot SKILL.md, same section: after a failed fetch the diff against the stale ref may still print a list, so the item takes the targeted-tests row on more files than it changed rather than the full run; still a green gate, but the old wording promised the full run. (round-2 re-check)
- [Suggestion] openspec/changes/archive/2026-12-18-autopilot-gate-and-conflict/design.md: a stray blank line splits the "Rejected" bullets. (round-2 re-check)

## Deferred from PR #624 (autopilot-spec) — 2026-12-18

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Suggestion] openspec/specs/autopilot/spec.md: a queued or auto-merge PR counting as not merged (shared chain-merge steps) and "once a branch has been reviewed, nothing unrelated is added to it" are not stated.
- [Suggestion][ pre-existing] autopilot SKILL.md stops not in the spec or pinned: run notes not ignored ("run /cla:cla-setup first"), a known-failing test failing the item, an Archive validation failure failing the item, a host refusal setting `merging stopped`.
- [Suggestion] plugin-tests/tests/skills/autopilot/test_autopilot_promises.py: the dependents test pins the section heading (ordering, not skipping); the review test pins "Two fix rounds per item", which the requirement does not state.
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

**Settled** (owner decision 2026-12-18, the raise-the-flag fix closed unmerged): on Copilot an unread wrapper body stays an ask, not a deny, because the guard did run and only could not see inside the wrapper, which is what Claude Code does too.
- [Suggestion] .claude/plugins/cla/hooks/copilot-pretooluse.py: name the unread-wrapper ask beside the oversize ask as a deliberate exception to "a flagged call denies", so a later reader does not "fix" it into a deny.

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Suggestion] _dispatch_lib.py `run_dispatch`: a misdeclared guard asks and raises the flag even with no wrapper parts (every Edit/Write call, an unwrapped Bash command), where nothing went unchecked and "ran on the command only, not on each wrapped part" misleads; gate the ask and flag on `part_inputs`, keep the context notice. Fails safe; the wiring tests stop a misdeclaration shipping. (round 2, both reviewers)
- [Suggestion] _dispatch_lib.py: the dispatcher's own asks (misdeclared, errored-enforcing) are appended after the guards' asks, so `compose_output` truncates them first when the asks overflow; the decision survives, the explanation may not. Put them first.
- [Suggestion] dispatch-bash-pretooluse.py / dispatch-edit-write-pretooluse.py / copilot-pretooluse.py `GUARD_NOT_RUN` comments and `run_dispatch`'s return docstring still say the flag means a guard failed to load or crashed; it also means a misdeclared guard.
- [Suggestion][ pre-existing] _dispatch_lib.py `load_declared_hook` catches `Exception` only: a guard raising `SystemExit` at import escapes the loop and the dispatcher's own `except Exception`. The loop now loads skippable guards before the budget check, so it reaches guards the base skipped.
- [Suggestion][ pre-existing] _dispatch_lib.py `extract_ask`: stdout that is not exactly one JSON object (two objects, trailing text) drops a guard's ask; no shipped guard does this.
- [Suggestion] _dispatch_lib.py `run_hook_file` has no shipped caller left; only `test_dispatch_lib.py` uses it. Remove it or say it is kept for tests.
- [Suggestion] plugin-tests/tests/hooks: untested: `declaration_from_source` last-wins and a later non-literal assignment unsetting a name; `extract_context` on a non-dict payload or `hookSpecificOutput`; the dispatcher's own firing-log entries; an enforcing guard crashing on a part under a spent budget; `HOOK_READS_COMMAND_ONLY` run counts for `ask-destructive-git` and the lossy-merge guard.
- [Suggestion] plugin-tests/tests/hooks/test_hooks_wiring.py: `test_dispatcher_caps_its_output` reads `run_dispatch`'s source text; the behavioural cap tests in `test_dispatch.py` now cover it, so the source pin could go.

## Deferred from PR #627 (proc-helper) — 2026-12-18

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Important] .claude/plugins/cla/skills/spec-to-pr/SKILL.md:26 still says `scripts/_git_common.branch_name()`; the module moved to `_shared/scripts/` and `branch_name` now takes the root. Not edited here because the skill bodies belong to a later item; correct it to `_shared/scripts/_git_common.branch_name(change, root)`.
- [Suggestion][ suspected] .claude/plugins/cla/skills/_shared/scripts/_proc.py: gh is still resolved with `shutil.which`, which on Windows searches the working directory first, so a `gh.cmd` at a repo root would run; `probe_state.py` and `chain_check.py` already did this before. git now starts by its bare name.
- [Suggestion][ pre-existing] .claude/plugins/cla/skills/_shared/scripts/check_spec_proof.py: never sets `sys.dont_write_bytecode`, so its imports (`spec_proof_*`, now `_proc`) write bytecode into an installed plugin. `chain_check.py` never puts its own folder on `sys.path`, so under `python -I` its `ship_check` import fails.
- [Suggestion] plugin-tests/tests/consistency/test_git_calls_go_through_proc.py: the scan sees only `subprocess.*` attribute calls; it misses `from subprocess import run`, `os.system`, `os.popen`, and a git started through a variable in the three exempted files. pytest's pythonpath includes `_shared/scripts`, so in-process tests cannot catch a wrong `parents[N]` (all checked by hand).
- [Suggestion] .claude/plugins/cla/skills/cla-setup/scripts/check_fact_paths.py: its git degrade paths end in a silent `pass` (about line 199); say which check was skipped.
- [Suggestion] .claude/plugins/cla/lib/log_run.py `_git_toplevel`: drops the `RootNotFound` reason; the caller's error could carry it.
- [Suggestion] .claude/plugins/cla/skills/_shared/scripts/git_state.py: a hung git reads as "no branch"; the message could name the timeout. Its hang test covers `_current_branch` only.
- [Suggestion] .claude/plugins/cla/skills/annotate/scripts/annotations_store.py `repo_root`: the new warning does not name the root the walk then chose; the server banner's "saving to" line shows it.

## Deferred from PR #628 (skill-interfaces) — 2026-12-18

**Suggestions** (low-priority PR-review residue):
- [Suggestion] .claude/plugins/cla/skills/spec-to-pr/references/revise.md:163 and lite-pr/references/mutation-gate.md:12: the backup-and-restore mutant route is now keyed on `--unattended`, so an attended run takes the `git checkout -- <path>` route, which the destructive-git hook prompts on; an attended user can answer that prompt, but the old wording let the model avoid it.
- [Suggestion][ suspected] .claude/plugins/cla/skills/diagnose/SKILL.md Interface: an auto-triggered `diagnose` in an autonomous session that passes no flag is now attended and may ask and stall; every in-plugin caller passes the flag (owner decision: no flag means attended).
- [Suggestion][ suspected][ pre-existing] .claude/plugins/cla/skills/spec-to-pr/SKILL.md:24 `<arg>`: flags are stripped wherever they sit, so a description that names a flag (`add a --dry-run option`) loses the word and turns the flag on; consider taking flags only outside the description, or warning on a mid-text flag.
- [Suggestion] .claude/plugins/cla/skills/spec-to-pr/SKILL.md Test escalation: the `confirmed cause:` line now lives in the Handoff Test row only (Ship's commit is subject-only), so it reaches neither git history nor the PR body; consider the run record or the PR-body mirror.
- [Suggestion][ pre-existing] .claude/plugins/cla/skills/lite-pr/SKILL.md Ship: the hand-off to commit-push-pr does not name diagnose's `confirmed cause:` line; the rule lives only in references/diagnose-escalation.md.
- [Suggestion][ pre-existing] .claude/plugins/cla/skills/multi-lite/references/candidate-loop.md "Classify the outcome": no bullet for a lite-pr run that ends with neither a PR nor a `Stopped:` line (a push or PR-create failure).
- [Suggestion] .claude/plugins/cla/skills/multi-lite/references/bootstrap-and-tracking.md:15-21 and multi-lite/SKILL.md:45-47: the full quoted title plus `in candidate-loop.md` repeats several times per bullet; name the file once per paragraph.
- [Suggestion] plugin-tests/tests/consistency/test_cross_file_pointers.py: a pointer whose file name does not resolve is skipped silently, so a misspelled target passes; report unresolved names, allowing an explicit list of external ones.

## Deferred from PR #629 (version-stamp) — 2026-12-18

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking):
- [Suggestion] .claude/skills/release/: `/release` does not refresh this repo's `cla.io/setup-stamp.json`, so after each release the chains and `spec-to-pr` here warn "stale" until `/cla:cla-setup` (or `setup_stamp.py write`) runs; add the write to the release steps or accept the warning.
- [Suggestion][ suspected] .claude/plugins/cla/skills/cla-setup/scripts/setup_stamp.py `_rules_file_is_current`: a sibling `render_economy_rules.py` that loads but lacks `LABEL`/`RULES`/`render`, or a `render()` error other than `NotWritten`, ends `write` in a traceback (exit 1, nothing written) instead of a `NOT written` line.
- [Suggestion] .claude/plugins/cla/skills/_shared/references/chain-merge.md "Setup stamp, warn only" (same in spec-to-pr/SKILL.md "Bootstrap permissions"): state the "no stdout line" case first, so an exit-1 traceback is not read as a stale warning.
- [Suggestion][ suspected] setup_stamp.py `write`: a microsecond gap between the symlink and junction checks and the replace; `render_economy_rules.py` has the same gap.
- [Suggestion][ suspected][ pre-existing] setup_stamp.py `read_stamp`: on Python 3.13 `Path.exists`/`is_symlink` swallow a permission error, so an unstat-able stamp is reported "missing" (still warned, wrong reason).
- [Suggestion][ pre-existing] .claude/plugins/cla/skills/cla-setup/scripts/render_economy_rules.py `write`: `is_symlink()` does not see a Windows junction at `.claude/` or `.claude/rules/`; `setup_stamp.py` now refuses one for `cla.io/`.

## Review of the merged version-stamp change (#629) — 2026-12-18

- [test-gap, Suggestion] cla-setup `setup_stamp.py`: the RecursionError catches (manifest and stamp read) and the exception type name in `main`'s "NOT written" line are unpinned; removing either leaves the suite green.
- [test-gap, Suggestion] cla-setup `setup_stamp.py`: a deeply nested stamp now gives "unreadable", exit 1 (was "not checked", exit 2); no test pins it.
- [test-gap, Suggestion] cla-setup `setup_stamp.py` `_replace`: the stderr note for a non-OSError with a leftover temp file is untested.
- [pre-existing, Suggestion] cla-setup `setup_stamp.py` `_replace`: a KeyboardInterrupt right after a successful `os.replace` reports an interrupt although the stamp was updated.

## Deferred from shared-layer-tidy review — 2026-12-18

- [Suggestion] plugin-tests/tests/consistency/test_overlay_limits_and_untrusted_text.py `_FIELD_READERS`: the reader-folder check runs on the test's own table, and the `Stopped:` row matches any `Stopped:` in candidate-loop.md, not only inside "Classify the outcome".
- [Suggestion] `_shared/references/subagent-brief.md:93-94`: run-on sentence in slot 5's carry list ("…before writing this slot,** its …").

## Deferred from split-editing-block review — 2026-12-18

- [Suggestion][ pre-existing] `_shared/references/subagent-brief-read-only.md` "The editing block": names no `git clean` (only "anything else that mutates repository state" covers it); a builder is likelier than a reader to tidy untracked files.
- [Suggestion][ pre-existing] `multi-spec/references/phases.md` Phase 1 escalate-up grouping dispatch and `right-model/SKILL.md` Step 4's task launch cite no repository-state text, though the shared brief now says every dispatch carries one.
- [Suggestion][ suspected] `_shared/references/subagent-brief-read-only.md` "The editing block": a builder rewriting a whole in-scope file from a stale read can wipe uncommitted content another party wrote there; neither block names it (not a regression).
- [Suggestion] `_shared/references/subagent-brief.md` slot 1: does not say a builder's scope must also hold every file its `done` evidence writes (the `tasks.md` it ticks, its regression-test files); each current builder brief writer says so itself, but the next one written from slot 1 may not.

## Deferred from test-suite-split — 2026-12-18

- [Suggestion] `.claude/plugins/cla/hooks/_dispatch_lib.py:188`, `dispatch-bash-pretooluse.py:202`, `dispatch-edit-write-pretooluse.py:59` and `_shared/scripts/check_spec_proof.py:137`: comments still name `test_hooks_wiring.py` / `test_check_spec_proof.py`, which are now `test_hooks_wiring_*.py` / `test_check_spec_proof_*.py` (the split was test-only, so shipped files were left alone).
- [Suggestion] `plugin-tests/mutants/hooks/test_hooks_wiring.py:24,68` and `plugin-tests/mutants/hooks/test_ask_destructive_git.py:1,919`: docstrings and comments still name the pre-split `test_hooks_wiring.py` / `test_ask_destructive_git.py`.
