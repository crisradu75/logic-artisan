# Design

Trigger: cross-cutting change (every skill that uses GitHub) with security weight (merge calls).

## Context

Read on 2026-12-28 with GETs from a cloud session, or from `gh` 2.89.0's source:

| Read | Answer |
|---|---|
| `gh pr view` | 403, GraphQL is not available |
| `gh pr diff <n> --name-only` | works |
| `rules/branches/main` | the active rules, by `type`; a required queue is the type `merge_queue` |
| `branches/main/protection` without classic protection | 404 |
| `mergeable_state` | `unknown` on the first read of an open pull request |
| `search/issues` for a public repository not attached to the session | works |
| the same repository itself | 403 |
| `gh pr merge` on `BLOCKED` or `BEHIND` | refuses, unless a queue is required |
| `gh pr merge --delete-branch` with a queue | refuses, because deleting the branch drops the pull request from the queue |

## Decisions

**1. One reference, `_shared/references/github-rest.md`, holds the REST form of each step.** It covers resolving the repository, and finding, reading, opening, editing and retargeting a pull request, searching, and issues. Skills name the step and keep their own rules. The merge and branch deletion calls stay only in `chain-merge.md`, because they are safe only after its checks.
- Rejected: a wrapper script, because a command and a sentence do the job.
- Rejected: the commands in each skill, because the copies would drift.

**2. `gh browse -n` gives the host and repository, once per run.** Every call then passes `--hostname` and an explicit `repos/<owner>/<repo>` path, as the scripts do.
- Rejected: `{owner}/{repo}` placeholders, because the call goes to the default host.

**3. The head is `OWNER:BRANCH`.** The owner is the resolved repository's own `owner.login`, or the fork's when the branch was pushed to one. A lookup counts only when the returned `head.ref` matches.

**4. Fields.** A read passes `-X GET` with `-f key=value`, because `gh api` turns a call with fields into a `POST`. Titles use `-f`; bodies use `-F body=@<file>`, because `-f` would post the literal `@<file>`. No route starts with a slash, because Git Bash on Windows rewrites it as a path.

**5. Which merge call.** `rules/branches/<base>`, all pages, decides:

| Rules | Call |
|---|---|
| no `merge_queue` | `PUT .../merge` with `sha` and `merge_method=squash` |
| `merge_queue` | `PUT .../merge-async` with `sha` and `merge_action=merge_queue`, which never merges directly |
| a 403 saying the plan lacks the feature | as no queue |
| any other error | no merge |

When the plain call's refusal names a merge queue, the chain makes one `merge-async` call. The `merge-async` answer is saved in the session scratchpad, error answers included, and passed to `after-merge --merge-response`. An answer whose `status` is `pending`, `merged`, `enqueued` or `failed` is a merge result about that pull request. GitHub's error bodies also carry a `status`: `"403"` is a refusal that ends merging for the run, unless its message names a rate limit, and any other code (409 for a moved head, 422, 429) is an error about that pull request or that moment.
- Rejected: `merge-async` for every merge, because it adds a wait where the plain call answers at once.

**6. The merge state is read after the queue check and right before the call.** `clean`, `has_hooks` and nothing else goes on, except that `blocked` also goes on where a queue is required: `gh pr merge` skips that check there, and GitHub may report `blocked` merely because direct merging is off. `behind` stops, as `gh pr merge` refuses it too. The note `behind base: merged tree not tested` goes, because that state now stops.

**7. A refusal by GitHub uses the existing `merging stopped` header line,** with GitHub's message in place of the host's. After any failed call, `after-merge` runs first, as today, because the merge may have happened.

**8. Branch deletion.** After `after-merge` exits 0, or a resume finds the change merged at its recorded head, no open pull request may be based on the branch (GitHub would close it) and `git ls-remote` must still show the recorded head; then `gh api -X DELETE .../git/refs/heads/<branch>`, which the stacked warning reads. A branch already gone is success. `git push origin --delete` goes, because no warning reads it. REST deletes no local branch, so `/cla:multi-lite` now reports its own, as `/cla:multi-pr` does.

**9. `pr_checks.py` runs in the background** with its own 900-second limit, which replaces the watch and its watchdog.

**10. `/cla:lite-pr` commits, pushes and opens the pull request itself,** first creating the feature branch when it is on the default branch, as `commit-push-pr` does today.
- Rejected: keeping `commit-commands:commit-push-pr`, because it runs `gh pr create`.

**11. The gate test scans every shipped text file** for `gh pr` (except `diff`), `gh issue`, `gh repo` and `commit-push-pr`. Its allowed list names a file, the exact text and a count: the merge line a user runs, the rule that forbids merging, and the hooks that recognise these commands with the guard table that describes them. Every other mention is reworded.
- Rejected: allowing whole skill files, because a command could return there unseen.
