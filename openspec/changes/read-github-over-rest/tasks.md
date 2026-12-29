# Tasks

No test calls GitHub: each answers through a fake `gh` built from redacted real responses. Every test carries its `requirement:` comment line.

## 1. Shared reader (`_shared/scripts/_github.py`)

- [x] 1.1 Save real `gh api` GET answers for a merged, an open and a missing pull request, a filtered list, check runs and a combined status as redacted fixtures; where this repository has none, such as check runs, use GitHub's published example and label it. Accept: every reader test uses them.
- [x] 1.2 The reader sends only `gh api` and `gh browse -n`. Accept: a fake `gh` that refuses every other command, `auth status` included, still gets answers. Test: `requirement: plugin-distribution / The plugin's GitHub checks work where only REST answers`.
- [x] 1.3 Repository, host and owner resolve as design decisions 2 and 3 say. Accept: tests cover an Enterprise host, a transferred repository and no remote. Test: `requirement: plugin-distribution / GitHub is read on the repository and host gh resolves`.
- [x] 1.4 Every argument list the reader builds passes the existing `.cmd` refusal check, and a branch `x&calc` is reported as not checked. Test: `requirement: plugin-distribution / GitHub checks work through a gh.cmd shim on Windows`.
- [x] 1.5 A 403, 404, 422, 429 or 5xx, a timeout, non-JSON output and a missing or wrongly typed field each give "could not check" with a reason. Accept: one parametrised test.

## 2. Resume (`probe_state.py` and the `/cla:spec-to-pr` resume step)

- [x] 2.1 The probe exits 2 with the reason and no JSON when GitHub is not checked, and its JSON is otherwise unchanged; no git remote reads as no pull request. The tests that fake `gh repo view` and `gh pr view` are rewritten. Test: `requirement: change-workflow / A resume stops when GitHub cannot be checked`.
- [x] 2.2 The resume step says that a non-zero exit stops the run with the printed reason, starts no phase and never counts as "no pull request". Accept: a test finds that rule in the step.
- [x] 2.3 The branch lookup sends `head=OWNER:BRANCH`, checks the returned branch, prefers the open pull request and finds a fork's. Test: `requirement: change-workflow / A resume finds only its own branch's pull request`.

## 3. Chain check (`chain_check.py`)

- [x] 3.1 `before-merge`, `after-merge` and `resume` read through the shared reader with unchanged reasons and exit codes. No `gh pr` or `gh repo` text stays in `chain_check.py` or `probe_state.py`. Accept: the existing chain check tests pass, their fake `gh` and command assertions rewritten and their expected verdicts unchanged.
- [x] 3.2 A 404 and a deleted fork behave as specified, and a found problem still wins. Test: `requirement: change-chains / An unclear answer from GitHub is never a chain verdict`.
- [x] 3.3 An `enqueued` merge answer reports the queued reason, and a trial merge commit on an open pull request is never reported as a merge. Test: `requirement: change-chains / A chain counts a merge only when the host reports it merged`.
- [x] 3.4 `--merge-response` covers pending then merged, pending at the limit, failed, a missing file, an answer with no result, a GitHub error body holding a `status`, and an expired request, on a fake clock. Test: `requirement: change-chains / A background merge is followed to its result`.

## 4. Checks reader (`_shared/scripts/pr_checks.py`)

- [x] 4.1 Every published check run result and commit status state maps to its verdict, and the script joins the list in `test_scripts_run_isolated.py`. Test: `requirement: change-chains / One command gives the verdict on a commit's remote checks`.
- [x] 4.2 No checks in two reads exits 0; a check found in the second read is waited for. Test: `requirement: change-chains / A commit with no checks is not held up`.
- [x] 4.3 The wait ends at `--wait`, on a fake clock. Test: `requirement: change-chains / Waiting for checks ends`.
- [x] 4.4 A later page, a short count, a refused list and one failed read during the wait behave as specified. Test: `requirement: change-chains / Checks that were not all read never pass`.

## 5. Stacked pull request warning (`warn-stacked-pr-merge.py`)

- [x] 5.1 The API deletion warns in every method, route and program spelling the merge guard reads, with a slash in the branch name; other API calls stay silent and ask GitHub nothing. Test: `requirement: guard-warnings / Deleting the base of a stacked pull request warns`.
- [x] 5.2 Each failure warns and exits 0, including a reader that fails to load. Its advice names `gh api`, not `gh pr edit`. Accept: the tests that expected silence now expect the warning, and those that fake `gh pr` are rewritten. Test: `requirement: guard-warnings / A stacked pull request check that could not run says so`.
- [x] 5.3 All the hook's calls together end within its declared 8 seconds. Accept: a test with a `gh` that never answers.

## 6. Checks and docs

- [ ] 6.1 Break each guard-hook fix and each could-not-check path once by hand, confirm a test fails, and restore it. Accept: the pull request body lists each break and the test that caught it.
- [x] 6.2 Run the probe, `chain_check.py resume`, `pr_checks.py` and the hook read-only against this repository in a cloud session. Accept: each answers, and the pull request body says so.
- [x] 6.3 Repair every stale mutation-batch anchor the edits cause, without running a batch. Accept: `test_mutation_batches_preflight.py` passes.
- [ ] 6.4 `pytest plugin-tests -q -n 4 --dist loadfile` and `openspec validate --specs --strict` both pass on the final commit.
- [x] 6.5 docs and spec map: `CHANGELOG.md` (`[Unreleased]`), the script and guard tables in `DEVELOPER-GUIDE.md`, the guard table in `.claude/plugins/cla/README.md`, and `docs/rule-ledger.md` for the resume stop; none affected: `openspec/spec-map.md`, `README.md` and `CLAUDE.md`, because no capability, command or install step changes.
