# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- `_destructive_git_probes.py`, `_rewrites_published`: a git that crashes, or a `rev-list --remotes`
  that fails, exits non-zero and so reads as a refusal, which is silence. Unproven.
- `_destructive_git_probes.py`, `_Probes.git`: `missed` is set only when a call is first made, not
  when its remembered `None` is read again. Latent: it matters only if two checks share a call.
