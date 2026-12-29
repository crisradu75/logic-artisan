## ADDED Requirements

### Requirement: A lite run reads its flags only around the description

`/cla:lite-pr` SHALL read `--merge` and `--unattended` only before or after the description it is given, so a flag name inside a description stays part of it, turns nothing on and is named in the run's first line.

#### Scenario: A flag after the description

- **WHEN** a user runs `/cla:lite-pr fix the typo in the header --merge`
- **THEN** the description is `fix the typo in the header` and the run merges its pull request if it ends clean and the user confirms

#### Scenario: A description that names a flag

- **WHEN** a user runs `/cla:lite-pr document the --merge flag in the readme`
- **THEN** the run merges nothing and its first line names `--merge` as kept as text
