# Proposal

## Why

CLA is moving from `gh pr`, `gh issue` and `gh repo` to `gh api`, so one path serves the cloud and the PC. The guard hooks do not know that path yet. This is the first of three pull requests, so the guard is in place before any skill merges through `gh api`.

What the hooks do today, from piping sample commands into them:

| Command | `gh pr` form | `gh api` form |
|---|---|---|
| A merge, bare or in `bash -c` | asks | silent |
| A quoted heredoc body that mentions `git push --force` | silent, with the multi-line warning | asks about a force-push, no warning |
| A quoted body with a real newline | warns | silent |
| A single-line quoted body that mentions a destructive command | silent | silent |
| A body holding `$(git push --force)`, which the shell runs | asks | asks |

## What Changes

- The merge prompt also covers a `PUT` to `pulls/N/merge`, `pulls/N/merge-async` and `pulls/N/ccr/auto_merge`, and a `gh api graphql` call with `mergePullRequest`, `enablePullRequestAutoMerge` or `enqueuePullRequest`, however the command is spelled.
- Reads of those routes, turning auto-merge off, and text that only mentions a merge stay silent.
- `ALLOW_PR_MERGE=1` covers every new form.
- Pull request and issue bodies sent through `gh api` are treated as `gh pr create` bodies are.
- When the route is visible but the method is a variable, the guard asks. When the whole route is a variable, or a GraphQL query comes from a file or standard input, it stays silent and the hook's notes name the miss, because asking there would prompt on ordinary API calls.

Not in this change: the three scripts, the stacked pull request warning among them, and the skill text (the second and third pull requests).

Budget: protected

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `git-guards`: five added requirements, for API merges, their spellings, what stays silent, the override, and bodies.
- `guard-warnings`: the multi-line body warning also covers `gh api`.

## Impact

Shipped hooks: `ask-destructive-git.py`, `_destructive_git_rules.py`, `_shell_text.py` and `guard-bash-text.py`, which Copilot CLI runs too. Tests are in `plugin-tests/tests/hooks/`. No new dependency. Existing `gh pr` behaviour is unchanged.

## Risks noted

- The `merge-async` call is untried against GitHub, so its exact shape may need a correction when the skill text lands.
- `ALLOW_PR_MERGE=1` typed inside or before `bash -c "..."` does not silence a `gh pr merge` today, and will not silence an API merge; setting it in the environment does.

## Open questions

None.
