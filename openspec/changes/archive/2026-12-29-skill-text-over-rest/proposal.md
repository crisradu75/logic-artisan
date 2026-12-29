# Proposal

## Why

A cloud session refuses the GraphQL calls behind `gh pr`, `gh issue` and `gh repo`, so there a skill cannot open, read, edit or merge a pull request. `gh api` works in the cloud and on a PC. This is the last of three pull requests, after `guard-rest-merges` and `read-github-over-rest`, so the merge guard already covers every merge call it adds.

## What Changes

- Every shipped step that runs `gh pr`, `gh issue` or `gh repo` uses `gh api`, from one shared command reference. `gh pr diff` stays, because it works in the cloud.
- `/cla:lite-pr` opens its pull request itself. Today it hands that to another plugin's command, which runs `gh pr create`.
- **Chained merges** use the plain REST merge call, or `merge-async` where the base branch requires a merge queue. A chain reads the remote checks with `pr_checks.py`, stops on a pull request GitHub holds back (where a queue is required, `blocked` does not stop it, because the queue applies the branch's rules itself), and deletes the merged branch in a separate call once the merge is confirmed.
- A merge GitHub refuses with HTTP 403, or a refused `merge-async` call, ends merging for that run.
- `/cla:report-upstream` prints the issue text where the session may not reach the target repository.
- `/cla:spec-to-pr` still prints `gh pr merge` for the user to run, now with the pull request's link.
- A gate test fails when a refused command returns to the shipped text outside a short allowed list.

Not in this change: the guards and scripts of the first two pull requests, and the repo-local `/release` skill.

Budget: protected

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `plugin-distribution`: five added requirements on how skills use GitHub.
- `change-chains`: seven added requirements on merging and cleaning up over REST.
- `change-workflow`: the run's report gives the pull request's link with the merge command.
- `upstream-reports`: a report that cannot be filed is printed.

## Impact

Shipped skill text, the narrow permission list and the `pre-push` hook's advice; `tasks.md` lists the files. No new script or dependency. Other repos get the changed economy rules only when they run `/cla:cla-setup` again, and the changed hook advice only when they copy the hook again; the changelog says both.

## Risks noted

- The merge, branch deletion and issue calls are specified from GitHub's published API description. The first real merge is the owner's trial before the release.
- A merge queue set by classic branch protection may not appear in the branch's rules. Then the chain stops, either on `blocked` or on the refusal of the plain merge, and the reason may not name the queue. The answer a private repository on a free plan gives there is also unverified.
- Deleting a branch that another open pull request is based on closes that pull request. The guard warns and, as today, does not stop it.
- An agent may still type a `gh pr` command from habit. In the cloud it fails with an error; it does no damage.
- `commit-commands` stays installed although nothing in CLA runs it after this change; dropping it is a later release's choice.
- Search answers lag by a few minutes, so a duplicate opened just before can be missed, as today.

## Open questions

None.
