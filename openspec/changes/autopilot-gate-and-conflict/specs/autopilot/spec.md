## ADDED Requirements

### Requirement: A pull request that changes no source is not held back by the test gate

`/cla:autopilot` SHALL merge a pull request that changes no source file, such as one that changes only documentation, once its review is clean and every other merge check passes, recording that its test gate was skipped because it changes no source, and SHALL treat a pull request whose changed files it cannot read, or reads as none, as changing source.

#### Scenario: A docs-only pull request with a clean review

- **WHEN** a pull request changes only documentation, its review is clean and its other merge checks pass
- **THEN** it is merged, and the end report shows its test gate as skipped for changing no source

#### Scenario: A change list that cannot be read

- **WHEN** the run cannot read which files a pull request changes, or reads none
- **THEN** the pull request is treated as changing source, so it merges only on a passing test gate

#### Scenario: A docs-only pull request with an open blocking finding

- **WHEN** a pull request changes only documentation and its review left a blocking finding unfixed
- **THEN** it stays open, because a skipped test gate does not stand in for a clean review

### Requirement: A pull request that conflicts with the base is left open, not rebased

`/cla:autopilot` SHALL leave open a pull request that conflicts with the default branch when its merge is checked, with the conflict as the reason in its row, SHALL NOT rebase it or resolve the conflict with a merge commit, and SHALL skip the items that depend on it.

#### Scenario: A conflicting pull request

- **WHEN** a pull request conflicts with the default branch when its merge is checked
- **THEN** it stays open with the conflict as its reason, and its branch is neither rebased nor given a merge commit

#### Scenario: An item that depends on a conflicting pull request

- **WHEN** a later item depends on a pull request left open because it conflicts
- **THEN** that item is skipped with a reason
