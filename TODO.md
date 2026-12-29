# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- `_destructive_git_probes.py`, `_rewrites_published`: a git that crashes, or a `rev-list --remotes`
  that fails, exits non-zero and so reads as a refusal, which is silence. Unproven.
- `_destructive_git_probes.py`, `_Probes.git`: `missed` is set only when a call is first made, not
  when its remembered `None` is read again. Latent: it matters only if two checks share a call.
- `_destructive_git_rules.py`, `_drive_path`: `os.path.isdir` runs outside the git deadline and may block on a disconnected network drive. Unproven.
- `_destructive_git_probes.py`, `_Probes.missed`: when several directories are missing, the prompt names only the first.
- `_destructive_git_rules.py`, `_CMD_VARIABLE`: a percent-encoded `-C` value such as `caf%C3%A9` asks on Windows, because `%C3%` reads as a variable.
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
