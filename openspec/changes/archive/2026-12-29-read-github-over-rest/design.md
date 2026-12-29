# Design

Trigger: cross-cutting change (one reader behind two scripts, a new script and a guard hook).

## Context

Read on 2026-12-28 with GETs from a cloud session, on this repository:

| Read | Answer |
|---|---|
| `pulls` with `head=<branch>`, no owner | the filter is ignored: other pull requests come back |
| `pulls` with `head=OWNER:<no such branch>` | `[]` |
| a missing pull request | 404 |
| a repository not attached to the session | 403 (not read: outside the cloud, GitHub answers 404 for a private repository the sign-in cannot see) |
| check runs of a commit without CI | `total_count: 0` |
| its combined status | `state: pending`, `total_count: 0` |
| its check suites | one suite, `queued`, with no runs |
| a merged pull request | `state: closed`, `merged: true` |
| `gh browse -n` | the resolved repository's URL, host included |

## Decisions

**1. One shared reader, `_shared/scripts/_github.py`, over `_proc.run`.** It returns an answer, "GitHub says there is none", or "could not check" with a reason; each caller maps those to its own exit code. The hook loads it by path only after a command matched, and a failed load is a "could not check" warning.
- Rejected: a second copy in the hooks folder, because the rules for an unclear answer would drift.
- Rejected: trying `gh pr` first and falling back, because the owner chose one path.

**2. The repository and host come from `gh browse -n`,** run in the checkout. Reads then pass `--hostname` and the explicit `repos/<owner>/<repo>` path. The hook uses the session's directory, and the route's own repository and any `--hostname` when an API deletion names them.
For the resume probe, a checkout with no git remote at all is a clear "no pull request", not "could not check".
- Rejected: `{owner}/{repo}` placeholders, because `gh api` fills them from the remote but sends the call to the default host.
- Rejected: parsing `git remote`, because it would repeat `gh`'s own choice between remotes.

**3. The owner in `head=OWNER:BRANCH` comes from the own answer of the repository the branch was pushed to** (its push remote and every remote with a tracking ref of its name; the resolved repository when there is neither; only a tracking ref proves a push, so without one an open pull request from another remote's repository stops the resume), not from the remote, because a wrong owner returns `[]`, so after a transfer the old owner would read as "no pull request".

**4. Query values go as `-X GET -f key=value`,** and answers are parsed in Python. A query string or a `--jq` filter with a pipe holds characters the `gh.cmd` check refuses.

**5. REST fields map to today's states.** `closed` with `merged: true` is `MERGED`; `merge_commit_sha` is read only then, because an unmerged pull request can carry a trial one. A null `head.repo` is "could not check". A missing or wrongly typed field is "could not check".

**6. A 404 on a pull request number is settled by listing one page of pull requests.** A listed page proves they are readable, so the 404 means "not found".

**7. `after-merge` takes the saved `merge-async` answer as a file.** It holds both an immediate result (`merged`, `enqueued`, `failed`) and, when `pending`, the id to ask about, so no agent copies an id. A pull request carries no merge queue field in REST, so this is the only source for "queued". The pull request is read first and last, and `merged` there wins over the file. The result is polled every 5 seconds; one 90-second deadline covers every read of the command, so it fits a default two-minute command. Only the `status` values `pending`, `merged`, `enqueued` and `failed` are a merge result, because GitHub's error bodies also carry a `status`. Without the option, `after-merge` behaves as today.
- Rejected: repeating the merge call to learn its state, because it is a write.

**8. `pr_checks.py` is its own script, `--commit <sha> [--wait <seconds>] [--root <dir>]`.** It takes the full commit id the caller tested, so a later push cannot swap the commit. Exit codes and the first line (`OK`, `FAIL`, `UNCHECKED`) follow `chain_check.py`. It polls every 60 seconds; `--wait 0` reads without waiting for unfinished checks. Check suites are ignored, because a suite with no runs can stay `queued` for good.
- Rejected: a `chain_check.py` subcommand, because it would need run notes, which other callers lack.

**9. The hook keeps its declared 8 seconds** as one limit across all its calls, so a third call cannot push the guards that block past the handler's limit. Its retarget advice names `gh api -X PATCH repos/<owner>/<repo>/pulls/<child> -f base=<base>`.

**10. The probe's could-not-check exit is 2 with no JSON,** as when git finds no repository.
- Rejected: an `unchecked` field in the JSON, because a reader that skips it still sees no open pull request.
