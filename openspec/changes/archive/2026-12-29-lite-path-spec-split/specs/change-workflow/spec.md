## ADDED Requirements

### Requirement: A resume that cannot find the repository reports nothing about the change

When `/cla:spec-to-pr` checks how far a change has got and git cannot name the repository it runs in, the check SHALL stop with git's reason and report nothing about the change, rather than read the working directory as the repository.

#### Scenario: Run outside a repository

- **WHEN** the resume check runs in a folder git does not recognise as a repository
- **THEN** it exits with its could-not-run code, says git could not find the repository, and prints no phase state

### Requirement: Unproven requirements are reported without blocking the run

In a repo with OpenSpec specs, `/cla:lite-pr` SHALL run the spec proof checker once its tests and spec edits are written and again after its review fixes, and `/cla:spec-to-pr` SHALL also run it after each review fix commit, each reporting the problems found without stopping the run or blocking the merge.

#### Scenario: A lite-pr requirement left unproven

- **WHEN** a `/cla:lite-pr` change edits a requirement and the checker still reports it unproven
- **THEN** the pull request's checks line names the problem count and the pull request is still opened

#### Scenario: A review fix that leaves a requirement unproven

- **WHEN** a `/cla:spec-to-pr` review fix commit leaves a changed requirement with no proof
- **THEN** the run's report lists the checker's problem as an issue

## REMOVED Requirements

### Requirement: A small change without OpenSpec

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: A test already failing on the base is labelled, not fixed

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: A labelled failure ships only by a person's choice

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: One reported rerun for a failure with no code error

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: A search for duplicate work before building

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: Matched work is left untouched

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: The pull request says what was checked

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: A bug fix starts with its regression test

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: The pull request description describes the branch as it is

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: A duplicate match shares a concrete detail

**Reason**: moved to the lite-change-workflow spec

**Migration**: none; the behaviour is unchanged

### Requirement: The resume probe never guesses the repository

**Reason**: the heading named an internal step

**Migration**: restated as change-workflow / A resume that cannot find the repository reports nothing about the change; the behaviour is unchanged

### Requirement: The proof check runs after the tests and after review fixes

**Reason**: the heading named an internal step

**Migration**: restated as change-workflow / Unproven requirements are reported without blocking the run; the behaviour is unchanged
