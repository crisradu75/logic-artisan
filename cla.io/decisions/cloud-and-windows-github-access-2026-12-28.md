# Cloud and Windows GitHub access — 2026-12-28

**Topic:** how CLA reaches GitHub so that it works both in Claude Code cloud sessions, which refuse GitHub's GraphQL API and so most `gh` porcelain, and on a local Windows machine with an ordinary `gh` sign-in (#692, #693). The topic was inferred from the conversation.

## Questions and choices

1. **How should CLA talk to GitHub?** → `gh api` (REST) everywhere, with the one exception in decision 6. One path serves the cloud and the PC.
2. **How much of CLA moves?** → Everything CLA runs with `gh pr`, `gh issue` or `gh repo`: the merge guard, the three scripts and all skill text. One limit stays: a cloud session reaches only the repositories attached to it, so there `report-upstream` prints the issue text for the user instead of filing it. `gh pr diff` works in the cloud and stays.
3. **What happens when GitHub cannot be checked?** → Stop only where a wrong guess does damage, otherwise warn. Stops: resuming `spec-to-pr`, and the merge checks in chained runs, which stop today. Warns: the stacked-PR check, which says "could not check" instead of staying silent. An ambiguous answer (a 404 that may mean no access, a deleted fork) counts as could not check.
4. **How many PRs?** → Three, merged in order: the guard, the scripts, the skill text. The guard is in place before any skill merges through `gh api`.
5. **When is Windows checked?** → Once, on the owner's PC, after all three PRs merge and before the release: the test suite, and a short trial of the new commands on a throwaway PR. Other repos install from a release tag, so nothing unchecked on Windows reaches them.
6. **What does a chained run do where a repo requires a merge queue?** → It uses `gh pr merge` for that case only. On a PC the PR joins the queue as now; in the cloud the command is refused, so the run stops and says why. Raised by the cold check. **Reopened by the independent review:** GitHub's REST API has `PUT /repos/{owner}/{repo}/pulls/{n}/merge-async`, which can add a pull request to a merge queue. That option was not offered when this was answered; the owner is asked again.

## Decision Summary

| # | Question | Choice |
|---|---|---|
| 1 | GitHub access | `gh api` everywhere, except decision 6 |
| 2 | Scope | Everything CLA runs with `gh pr`, `gh issue` or `gh repo` |
| 3 | GitHub cannot be checked | Stop where a wrong guess does damage, otherwise warn |
| 4 | PRs | Three, in order: guard, scripts, skill text |
| 5 | Windows check | Once, after all three and before the release |
| 6 | Merge queues | Reopened: `gh pr merge` for this case only, or `merge-async` |

**Noted, not asked:**

- **Downstream consumers:** every repo that installs CLA; the choices above hold for all of them.
- **Reversibility:** a published tag is never moved, so a mistake after the release means a new version.
- **Release:** one patch release after the Windows check, because these are fixes and no skill or guard is added or removed.
- **Outside service (limits, timeouts, cost, data, abuse, testing):** the same service and the same data as today.
- **Guard:** it asks before a merge or an auto-merge through `gh api`; plain reads do not prompt, and `ALLOW_PR_MERGE=1` drops this prompt as it does for `gh pr merge`.
- **Printed merge command:** the line `spec-to-pr` prints for the user to run stays `gh pr merge`, with the PR link added for cloud sessions, because the user runs it, not CLA.
- **Drift:** the third PR adds a test that fails when a refused command returns to a skill outside a short allowed list.

## What an independent review added (2026-12-28)

These make the choices above precise. None changes a choice; the one that could is decision 6.

**Guard (first PR)**

- It asks on a `PUT` in any spelling of `-X` or `--method` to `pulls/N/merge`, `pulls/N/merge-async` or `pulls/N/ccr/auto_merge` (the cloud's auto-merge route), with the path quoted or not, with a leading slash or a full URL, through `gh.exe`, and inside a wrapped command. It also asks on `gh api graphql` with `mergePullRequest`, `enablePullRequestAutoMerge` or `enqueuePullRequest`.
- It stays silent on a `GET` of those paths, on a `DELETE` of `ccr/auto_merge`, and on a body that only mentions a merge.
- `ALLOW_PR_MERGE=1` covers every new form, or an unattended chain would hang on the prompt.
- Pull request and issue bodies sent through `gh api` get the treatment `gh pr create` bodies get today: a multi-line inline body warns, and a body that only mentions a destructive command does not prompt.

**Scripts (second PR)**

- A pull request is looked up by branch with `head=OWNER:BRANCH`, and the returned `head.ref` is checked. Without the owner GitHub ignores the filter and returns other pull requests.
- A script reads and waits for the checks, from check runs and commit statuses, all pages. REST reports `pending` with `total_count: 0` for a commit that has no statuses, so a literal translation would block every repo without CI.
- `probe_state.py` and the `spec-to-pr` resume step that reads it change together, so `main` never reads "could not check" as "no pull request".
- The repository is the one `gh` itself resolves, as today. The host comes from that remote, because `gh api` otherwise uses the default host.
- Query values go as `-X GET -f key=value`, never as `?a=b&c=d`: CLA refuses to pass `&` to a `gh.cmd` shim on Windows. A test covers the shim.
- `gh auth status` is never the test for access: it can call a working cloud sign-in invalid.

**Skill text (third PR)**

- The merge reads `mergeable_state` just before merging and stops when it is `blocked`, because `gh pr merge` refuses a blocked pull request by itself and a REST merge may not.
- A merge refused by the cloud (HTTP 403) stops further merges in that run, like a refusal by the host.
- Bodies go from a file with `-F body=@<file>`.
- `gh pr merge --delete-branch` also deletes the local branch and the REST call does not, so the cleanup steps change with it.
- Rules copied into other repos (`orchestration-economy.md`) reach them only when `/cla:cla-setup` is run again; the changelog says so.
- The repo-local `/release` skill does not ship and stays as it is.

## To verify during the build

- The `gh api` write commands. #693 lists most of them as untried.
- Whether a cloud session allows `merge-async`, and how a branch that requires a queue is detected.
- With `gh api`, deleting the merged branch is a separate command, which the stacked-PR warning must recognise. A cloud session refuses a remote branch deletion (#693).

## Why it matters and what's next

Today a resumed `spec-to-pr` in the cloud reads "could not check" as "no pull request", chained runs cannot merge there, and a `gh api` merge passes the merge guard with no prompt.

Next: `/cla:multi-spec` on this file, then one `/cla:spec-to-pr` per change, in order:

1. **Merge guard:** `/cla:spec-to-pr`, because guard hooks are a protected area.
2. **Shared helper and the three scripts:** `/cla:spec-to-pr`, because it changes a guard hook and scripts that ship to other repos.
3. **Skill text:** `/cla:spec-to-pr`, because it changes merge steps that ship to other repos.
