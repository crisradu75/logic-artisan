# small-change-chains Specification

## Purpose

**Serves:** maintainers who run a batch of lite changes from one doc.

What the plugin promises when `/cla:multi-lite` runs and merges a batch of lite changes from one doc without a person in the loop.

## Requirements

### Requirement: Running a batch of small changes

`/cla:multi-lite [doc]` SHALL take every lite change (one touching no protected area or behaviour shipped to other repos) a decisions or feedback doc describes, by default the newest under `cla.io/decisions/`, confirm the order and the merge policy once at the start, and run `/cla:lite-pr` on each in dependency order.

#### Scenario: A feedback doc with several small fixes

- **WHEN** a user runs `/cla:multi-lite` on a doc listing several small fixes and confirms the plan
- **THEN** each fix gets its own pull request, in dependency order, with no further question

### Requirement: What a small-change chain merges

`/cla:multi-lite` SHALL merge a pull request only under the merge policy confirmed for that run, which is `merge-dependencies-only` when the invocation pre-confirms the plan without naming one, and only when its review left no blocking finding open, counting any finding it cannot recount as open, the exact commit being merged has no uncommitted changes and, unless it changes no source, its full test suite passed on that commit, and the host reports it merged rather than queued.

#### Scenario: A fix committed after the tests ran

- **WHEN** a review fix was committed after a candidate's test run
- **THEN** the full suite runs again on that commit before any merge, and a failure leaves the pull request open with its reason

#### Scenario: A queued merge

- **WHEN** the host accepts the merge command but reports the pull request still open or queued
- **THEN** the candidate is not counted as merged and the changes that depend on it are skipped

#### Scenario: A pre-confirmed run that names no policy

- **WHEN** the invocation pre-confirms the plan and names no merge policy
- **THEN** only the changes a later change needs merged are merged
- **AND** the report says which policy applied and why

### Requirement: A failed small change skips its dependents

`/cla:multi-lite` SHALL skip a failed change and every change that depends on it, continue with the changes that do not, and report each skipped change with its reason, counting as failed a change whose run ends without opening a pull request even when its report names no stop, once the host confirms it has no pull request for the run's branch, and leaving one the host has unmerged and open.

#### Scenario: A failed small change

- **WHEN** one change in a `/cla:multi-lite` chain fails its tests
- **THEN** it and its dependents are skipped with a reason and the independent changes still run

#### Scenario: A run that opens no pull request

- **WHEN** a change's run ends without a pull request and without saying it stopped, such as after a failed push
- **THEN** the change is reported as failed with no pull request opened, its dependents are skipped, and the independent changes still run

#### Scenario: A pull request missing from the report

- **WHEN** a change's run reports no pull request and no stop, but the host has one for its branch
- **THEN** that pull request is reported as left open, it is not merged, and its dependents are skipped

### Requirement: A resumed small-change chain merges only the head it checked

When `/cla:multi-lite` resumes an interrupted run, it SHALL merge a pull request only when its head is the commit its local run notes recorded as covered by its review and, unless it changes no source, its full test suite, and SHALL leave every other open pull request, including one found without those notes, open with its reason for the user.

#### Scenario: Commits pushed while the run was stopped

- **WHEN** a run resumes and a candidate's pull request head differs from the head the run recorded
- **THEN** the pull request is left open as moved since review and is not merged

#### Scenario: No local run notes

- **WHEN** a run resumes without its notes file and finds a candidate's open pull request on GitHub
- **THEN** the pull request is left open as unverifiable and is not merged

### Requirement: A small change runs only after the changes it depends on merged

Before a `/cla:multi-lite` candidate with dependencies runs, the chain check's `deps` SHALL exit 0 only when the run notes record every dependency as merged with a merge commit the base holds, and SHALL exit 1 naming each dependency that is not, so the candidate is skipped.

#### Scenario: A dependency left open

- **WHEN** a candidate depends on one whose pull request the run left open
- **THEN** `deps` exits 1 naming that dependency and the candidate does not run

#### Scenario: A merge commit the base does not hold

- **WHEN** a dependency is recorded as merged but its merge commit is not in the base
- **THEN** `deps` exits 1 naming that dependency

### Requirement: A small-change pull request that conflicts with the base is left open, not rebased

`/cla:multi-lite` SHALL leave open a pull request that conflicts with the default branch when its merge is checked, with the conflict as its reason, SHALL NOT rebase it or resolve the conflict with a merge commit, and SHALL skip the changes that need it merged.

#### Scenario: A conflicting pull request

- **WHEN** a pull request conflicts with the default branch when its merge is checked
- **THEN** it stays open with the conflict as its reason, and its branch is neither rebased nor given a merge commit

#### Scenario: A change that depends on a conflicting pull request

- **WHEN** a later change depends on a pull request left open because it conflicts
- **THEN** that change is skipped with a reason
