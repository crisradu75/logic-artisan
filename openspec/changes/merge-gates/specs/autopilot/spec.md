## MODIFIED Requirements

### Requirement: A pull request that changes no source is not held back by the test gate

`/cla:autopilot` SHALL merge a pull request that changes no source file, such as one that changes only documentation, once its review is clean and every other merge check passes, recording that its test gate was skipped because it changes no source, and SHALL treat as changing source a pull request whose changed files it cannot read, reads as none, or read after failing to fetch the default branch.

#### Scenario: A docs-only pull request with a clean review

- **WHEN** a pull request changes only documentation, its review is clean and its other merge checks pass
- **THEN** it is merged, and the end report shows its test gate as skipped for changing no source

#### Scenario: A change list that cannot be read

- **WHEN** the run cannot read which files a pull request changes, or reads none
- **THEN** the pull request is treated as changing source, so it merges only on a passing test gate

#### Scenario: A docs-only pull request with an open blocking finding

- **WHEN** a pull request changes only documentation and its review left a blocking finding unfixed
- **THEN** it stays open, because a skipped test gate does not stand in for a clean review

## ADDED Requirements

### Requirement: A pull request read after a failed fetch gets the full test run

`/cla:autopilot` SHALL run the full test suite as the merge gate of a pull request whenever it could not fetch the default branch before reading which files the pull request changes, rather than only the tests that read those files or none, and SHALL leave the pull request open when the repo names no test command.

#### Scenario: A failed fetch with targeted tests available

- **WHEN** the default branch cannot be fetched and the changed files read against the older copy of it have tests that read them
- **THEN** the full test suite runs as the gate, not only those tests

#### Scenario: A failed fetch with a docs-only list

- **WHEN** the default branch cannot be fetched and the changed files read against the older copy of it are all documentation
- **THEN** the pull request is treated as changing source and merges only if the full test suite passes

#### Scenario: A failed fetch in a repo with no test command

- **WHEN** the default branch cannot be fetched and the repo names no test command
- **THEN** the pull request is left open as having no test gate, never merged as if it passed
