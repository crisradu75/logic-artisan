# Spec Delta

## MODIFIED Requirements

### Requirement: Deleting the base of a stacked pull request warns

The guard hooks SHALL warn, without blocking, when `gh pr merge --delete-branch`, or a separate `gh api` call that deletes a branch, would delete a branch that other open pull requests are based on.

#### Scenario: Merging the base of a stacked pull request

- **WHEN** an agent runs `gh pr merge --delete-branch` on a pull request whose branch another open pull request is based on
- **THEN** the merge goes ahead with a warning that the other pull request will be closed

#### Scenario: Deleting the branch through the API

- **WHEN** an agent runs `gh api -X DELETE repos/o/r/git/refs/heads/feature/x`, in any spelling the merge guard reads, and an open pull request is based on `feature/x`
- **THEN** the call goes ahead with the same warning, naming that pull request

#### Scenario: Another API call

- **WHEN** an agent reads a branch through `gh api`, or deletes a tag or a comment
- **THEN** no warning is shown

## ADDED Requirements

### Requirement: A stacked pull request check that could not run says so

When a command would delete a branch and the guard hooks cannot find out whether open pull requests are based on it, they SHALL say the stacked pull request check could not run and why, and SHALL let the command go ahead.

#### Scenario: GitHub cannot be read

- **WHEN** `gh` is missing, GitHub refuses or gives an unreadable answer, or the check passes its time limit of 8 seconds in all
- **THEN** the command goes ahead with a "could not check" warning giving the reason

#### Scenario: The branch cannot be told

- **WHEN** the deleted branch is written as a shell variable
- **THEN** the command goes ahead with a "could not check" warning

#### Scenario: Nothing is stacked

- **WHEN** GitHub answers that no open pull request is based on the branch
- **THEN** nothing is shown
