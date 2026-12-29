## ADDED Requirements

### Requirement: A single run merges only when asked

`/cla:lite-pr` and `/cla:spec-to-pr` SHALL leave their pull request open unless the user passed `--merge`, and with it SHALL, after the last phase, squash-merge only the pull request the run opened, into the repo's default branch, then delete its branch on GitHub, in place of naming a merge command.

#### Scenario: No flag

- **WHEN** a run without `--merge` ends with every phase passed
- **THEN** its pull request is open and nothing was merged

#### Scenario: A clean run with the flag

- **WHEN** a run with `--merge` ends clean, passes every check and the user confirms the merge
- **THEN** the pull request is merged and its branch on GitHub is deleted

### Requirement: A single merge needs a clean and checked run

A run with `--merge` SHALL leave the pull request open and say why when a phase warned or failed, a blocking finding or rejected remedy is open, the full test gate did not pass on the pull request's current head, that head is not the commit the run last pushed, the pull request is a stacked child, its spec proof check fails in a repo with OpenSpec, or any of these could not be checked.

#### Scenario: Someone pushed meanwhile

- **WHEN** another person pushes to the branch after the run's last push
- **THEN** nothing is merged and the report says the head moved

#### Scenario: GitHub cannot be read

- **WHEN** GitHub does not answer the check of the pull request's state
- **THEN** nothing is merged and the report says the check could not run

#### Scenario: A review from an earlier session

- **WHEN** a resumed run finds its pull request review was done in an earlier session
- **THEN** nothing is merged, because that review's open findings are unknown

### Requirement: The user confirms a single merge

A run with `--merge` SHALL leave the guard's merge prompt for the user to answer, never pre-answering or avoiding it, and `--merge` given together with `--unattended` SHALL end the run before any phase with a line starting `Stopped: flags`.

#### Scenario: The user declines

- **WHEN** the user declines the merge prompt
- **THEN** the pull request stays open and the run does not ask again

#### Scenario: Both flags

- **WHEN** a run is given `--merge` and `--unattended`
- **THEN** it stops before planning or proposing anything and names the conflict

### Requirement: A single merge is reported only once confirmed

A run with `--merge` SHALL report its pull request as merged only when GitHub shows it merged into the default branch at the checked head, and otherwise SHALL say that it was not merged or not confirmed, with the reason and the link.

#### Scenario: A merge queue takes it

- **WHEN** the branch needs a merge queue and the pull request only joined it
- **THEN** the report says it is not merged yet and will merge later on its own
