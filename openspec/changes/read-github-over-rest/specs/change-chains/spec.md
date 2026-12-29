# Spec Delta

## MODIFIED Requirements

### Requirement: A chain counts a merge only when the host reports it merged

After a chain's merge command, the chain check's `after-merge` SHALL exit 0 and name the merge commit only when the host reports the pull request merged into the base at the recorded head, SHALL exit 1 with `queued: merges later outside this run` when an automatic merge is pending or it joined a merge queue, and with another reason in every other case it could check, and SHALL exit 2 when it could not check or the host names no merge commit.

#### Scenario: Auto-merge turned on instead of a merge

- **WHEN** the merge command exits 0 but the pull request is still open with auto-merge pending
- **THEN** `after-merge` exits 1 with `queued: merges later outside this run` and the item does not count as merged

#### Scenario: Someone else merged other commits

- **WHEN** the pull request is merged but at a head other than the one the run notes recorded
- **THEN** `after-merge` exits 1 with `merged at a head this run did not check` and the item does not count as merged

#### Scenario: The pull request joined a merge queue

- **WHEN** the saved merge answer says `enqueued`, or leads to a result that does, and the pull request is still open
- **THEN** `after-merge` exits 1 with `queued: merges later outside this run` and the item does not count as merged

## ADDED Requirements

### Requirement: An unclear answer from GitHub is never a chain verdict

When GitHub's answer does not settle what the chain check asked, the chain check SHALL exit 2 and say what it could not check, unless another check already found a problem.

#### Scenario: A 404 that may mean no access

- **WHEN** GitHub answers 404 for the recorded pull request and the repository's pull requests cannot be read either
- **THEN** the chain check exits 2, not 1 with `recorded PR not found`

#### Scenario: A 404 in a readable repository

- **WHEN** GitHub answers 404 for the recorded pull request and lists the repository's pull requests
- **THEN** `before-merge` and `resume` exit 1 with `recorded PR not found`

#### Scenario: A deleted fork

- **WHEN** GitHub no longer names the repository the pull request's head branch is in
- **THEN** the chain check exits 2 and the pull request is not merged

### Requirement: A background merge is followed to its result

Given the saved answer of an asynchronous merge call by `--merge-response <file>`, the chain check's `after-merge` SHALL wait up to 90 seconds for a merge still pending, and SHALL exit 0 only when the pull request itself then reads as merged.

#### Scenario: The merge finishes while it waits

- **WHEN** the saved answer is `pending` and the pull request merges at the recorded head within the limit
- **THEN** `after-merge` exits 0 and names the merge commit

#### Scenario: The merge fails or stays pending

- **WHEN** the pull request is unmerged and the merge ends `failed`, or is still pending at the limit
- **THEN** `after-merge` exits 1 with `merge not confirmed (state OPEN)` or `merge not confirmed (still pending)`, and prints GitHub's failure message when there is one

#### Scenario: The answer cannot be read

- **WHEN** the pull request is unmerged, and the file is missing or holds no merge result, or GitHub no longer has that merge request
- **THEN** `after-merge` exits 2

### Requirement: One command gives the verdict on a commit's remote checks

`pr_checks.py --commit <sha>` SHALL exit 0 only when every check run and commit status GitHub holds for that commit has finished as passed, skipped or neutral, and SHALL exit 1 with `checks not green` as soon as one has finished any other way.

#### Scenario: A failure among passes

- **WHEN** one check run failed and the others passed or are still running
- **THEN** it exits 1 with `checks not green` and names the failed check

#### Scenario: Only a commit status failed

- **WHEN** every check run passed and one commit status is `failure` or `error`
- **THEN** it exits 1 with `checks not green`

#### Scenario: A result it does not know

- **WHEN** a check run finished with a result outside GitHub's published list
- **THEN** it exits 1 with `checks not green`

### Requirement: A commit with no checks is not held up

`pr_checks.py` SHALL exit 0 and say no checks were reported when GitHub holds no check run and no commit status for the commit in two reads 60 seconds apart, whatever `--wait` says.

#### Scenario: A repository without CI

- **WHEN** GitHub reports the combined status `pending` with a count of 0 and lists no check run, in both reads
- **THEN** it exits 0 and says no checks were reported

#### Scenario: Checks register late

- **WHEN** the first read finds nothing and the second finds a running check
- **THEN** it goes on as for any running check

### Requirement: Waiting for checks ends

`pr_checks.py` SHALL wait for unfinished checks for at most the seconds given by `--wait`, 900 by default, and SHALL then exit 1 with `checks still pending`.

#### Scenario: A check that never finishes

- **WHEN** a check is still running when the wait ends
- **THEN** it exits 1 with `checks still pending` and names the check

#### Scenario: Checks finish during the wait

- **WHEN** every check passes before the wait ends
- **THEN** it exits 0 without waiting further

### Requirement: Checks that were not all read never pass

`pr_checks.py` SHALL exit 2 when it could not read every check run and commit status of the commit, unless one it did read already failed.

#### Scenario: More checks than one page

- **WHEN** the only failing check is on a later page of GitHub's answer
- **THEN** it exits 1 with `checks not green`

#### Scenario: A page is missing

- **WHEN** GitHub counts more checks than it returned, or refuses either list
- **THEN** it exits 2, not 0

#### Scenario: One failed read during the wait

- **WHEN** one read fails while it waits and the next one works
- **THEN** it goes on, and exits 2 only when two reads in a row fail
