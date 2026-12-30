## ADDED Requirements

### Requirement: A lite run reads its flags only around the description

`/cla:lite-pr` SHALL read `--merge` and `--unattended` only before or after the description it is given, so a flag name inside a description stays part of it, turns nothing on and is named in the run's first line.

#### Scenario: A flag after the description

- **WHEN** a user runs `/cla:lite-pr fix the typo in the header --merge`
- **THEN** the description is `fix the typo in the header` and the run merges its pull request if it ends clean and the user confirms

#### Scenario: A description that names a flag

- **WHEN** a user runs `/cla:lite-pr document the --merge flag in the readme`
- **THEN** the run merges nothing and its first line names `--merge` as kept as text

## MODIFIED Requirements

### Requirement: A small change without OpenSpec

`/cla:lite-pr` SHALL take a change that touches no protected area or shipped behaviour from a description to an opened pull request with its docs and tests, one test pass (and another before a `--merge`) and one review round with a single fix round (two for a fix touching a protected area), writing no OpenSpec change and editing a live spec only when an outcome or interface changes.

#### Scenario: A small fix

- **WHEN** a user runs `/cla:lite-pr` with a one-line description of a small fix
- **THEN** a reviewed pull request with the fix and its test is opened, with no OpenSpec change directory
