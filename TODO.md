# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- `_destructive_git_probes.py`, `_rewrites_published`: a git that crashes, or a `rev-list --remotes`
  that fails, exits non-zero and so reads as a refusal, which is silence. Unproven.
- `_destructive_git_probes.py`, `_Probes.git`: `missed` is set only when a call is first made, not
  when its remembered `None` is read again. Latent: it matters only if two checks share a call.
- `_destructive_git_common.py`, `_drive_path`: `os.path.isdir` runs outside the git deadline and may block on a disconnected network drive. Unproven.
- `_destructive_git_probes.py`, `_Probes.missed`: when several directories are missing, the prompt names only the first.
- `_destructive_git_common.py`, `_CMD_VARIABLE`: a percent-encoded `-C` value such as `caf%C3%A9` asks on Windows, because `%C3%` reads as a variable.
- `_firing_log.py`: two hooks rolling the log over at once can lose one line, and a `firings.log.1` that is a directory or a link is not handled. The log is advisory.
- `_firing_log.py`, `_is_link`: any Windows reparse point counts as a link, so a cloud-synced folder may stop the log silently. Unproven.
- `guard-bash-text.py`, `_powershell_targets`: unseen targets: `New-Item -Name ../x`, `-LiteralPath` shortened below two letters and its `-PSPath` alias, a path on the line after a backtick, a blank after `-Destination:`, and `pwsh -Command '... ..\x'` from the Bash tool (the backslash reading depends on the tool).
- `ask-destructive-git.py`, pre-push note: `git -C other push` checks the current clone, and a probe that fails drops the note silently. It never prompts.
- `ask-destructive-git.py`: in the PowerShell tool a flag that follows a backtick ending a comment asks, and a dry-run flag on a continued line does not silence a `git clean`. Both follow from reading the command joined and as written.
- `block-cd-in-bash.py`: `cd |cat` is blocked while `cd|cat` is allowed, and a `cd` inside a comment is blocked.
- `guard-hooks` spec, "A write outside the checkout through .. asks first": "delete" could be read to include the source of a `mv`; reword.
- `hooks/git/pre-push`: a local ref containing a newline makes it refuse the push whatever its target, with no override.
- `render_economy_rules.py`, `_replace`: when the write fails and removing the temp file fails too, the message names only the first error.
- `render_economy_rules.py`, `_read`: a frame that is present but unreadable is reported as "missing or empty".
- `plugin-tests/sweep/docs/test_implementer_model_single_source.py`: the docstring still names `cla-economy.md` as the file holding the implementer table; it is `cla-orchestration.md` now.
- `economy-rules-file.md`, "Before you orchestrate": an implementer is pointed at rule 7 only, so rule 8's "leave `scratchpad/` lines out of the diff" is not read and such lines may be reported as debris.
- `_shared/references/cleanup.md`: "Phase 4" and "step 5" are the multi-PR skill's numbering, left from before the move.
- `setup_stamp.py`: the header's first paragraph and the cla-setup spec say a rules file is "missing"; the check also covers an empty file or a folder at the path.
- `openspec/changes/archive/`: `port-copilot-cli-guard-hooks` is archived twice; DEVELOPER-GUIDE should say which copy stands.
- `plugin-tests/conftest.py`: an edit and its revert, or a checkout to another commit and back, during a full run leaves the gate line unmarked; `pytest.exit(returncode=0)` mid-run would still print a `0 failed` line; `{"linux": null}` reads as no pin; the skip check compares totals only, so one lost and one new skip cancel out; on a mismatch pytest's own summary is still the last line.
- `plugin-tests/expected-skips.json`: a Windows machine with symlink rights (elevated or Developer Mode) skips fewer tests than the pin of 36.
- `plugin-tests/conftest.py`: no test covers the `-o` exclusion or the untracked-files status flag.
- `/release`: a pin changed in the same range as a new skip is caught only by PR review; Step 2 could show the pin's diff since the last tag.
- `plugin-tests/tests/time_budget.py`: the factor is wall time, but some limits measure CPU time, so load loosens those more than it slows them (the 14 second ceiling still holds).
- Plugin README, `ask-destructive-git`: "asks when a subcommand or flag comes from a variable it cannot resolve" is broader than the known-miss list under it, and the list leaves out the deliberate non-checks named in the guard's docstring.
- `plugin-tests/sweep/docs/test_guard_tables_agree.py`: the docstring calls the guide the one full reference; for `ask-destructive-git` the plugin README now is.
- `openspec/specs/plugin-distribution`, "Publishing a release": does not state the two-platform gate-line precondition `/release` now has.
- Root README: "Install OpenSpec" still has no command; the repo names none.
- `--merge` (`single-merge.md`): never exercised on a real pull request, and no live `lite-pr` run has written its record yet; the first real use should be watched.
- `lite-pr-runs.jsonl`: two lite pull requests open at once conflict on the ledger's last line, and a chain cannot clear that by itself; allowing a keep-both-lines resolution of that one file, followed by a new gate, would remove the dead end.
- `multi-lite/references/phase4-and-log.md`: "once its upstream has merged" should say "at the head this run checked", and "left as `conflicts` again" is not the wording for a plain open pull request under `merge-dependencies-only`.
- `spec_to_pr_aggregate.py`: on Python 3.11 only, a `tokens` value nested about 990 deep still ends the report, because the off-shape check runs outside the recursion catch; the full-path report can also fail to print a warn reason holding a lone surrogate.
- `log_run.py`: a lone surrogate or a 5,000-digit integer in a record gives a traceback instead of the one-line refusal (nothing is written); a one-digit fraction of a second in `started` is refused on Python 3.8.
- `migrate_run_records.py`: a date-only `ts` with a real `started` later that day cannot be mapped.
- `single-merge.md`: a blank exported `ALLOW_PR_MERGE` reads as set and refuses, though the guard would still prompt.
- `openspec/specs/cla-setup`: still says setup seeds "the empty ledger"; it now seeds two.
- `openspec/specs/change-workflow`: "A large change's build is never left half-done by one helper running out of context" and `git-guards` "A long command is read within the guard's time" still read as internal steps or measurements.
- `_destructive_git_probes.py`: the mutant "an unnamed repository reaches the branch probes" survives, before and after the split; no test covers that branch.
- `_destructive_git_merges.py`: two comments still say a pattern is defined "above", which was true in the old single file.
- Old-against-new comparison of the split: the command corpus never reached the drive-path translation, the unreadable redirect target, the read cap and the two-directory stash reason; their own tests cover them.
