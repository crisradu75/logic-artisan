# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- `_destructive_git_probes.py`, `_rewrites_published`: a git that crashes, or a `rev-list --remotes`
  that fails, exits non-zero and so reads as a refusal, which is silence. Unproven.
- `_destructive_git_probes.py`, `_Probes.git`: `missed` is set only when a call is first made, not
  when its remembered `None` is read again. Latent: it matters only if two checks share a call.
- `_destructive_git_rules.py`, `_drive_path`: `os.path.isdir` runs outside the git deadline and may block on a disconnected network drive. Unproven.
- `_destructive_git_probes.py`, `_Probes.missed`: when several directories are missing, the prompt names only the first.
- `_destructive_git_rules.py`, `_CMD_VARIABLE`: a percent-encoded `-C` value such as `caf%C3%A9` asks on Windows, because `%C3%` reads as a variable.
- `hooks/git/pre-push`: a local ref containing a newline makes it refuse the push whatever its target, with no override.
