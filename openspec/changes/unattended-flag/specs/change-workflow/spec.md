## ADDED Requirements

### Requirement: Flags are read only around the description

`/cla:spec-to-pr` SHALL read its flags only before or after the change name or description it is given, so a flag name inside a description stays part of the description, turns nothing on and is named in the run's first line, while a flag at the very start or end of the text counts as a flag.

#### Scenario: A description that names a flag

- **WHEN** a user runs `/cla:spec-to-pr add a --dry-run option to the export`
- **THEN** the description keeps `--dry-run`, the run is not a dry run, and its first line names `--dry-run` as kept as text

#### Scenario: A description ending in a flag name

- **WHEN** a user runs `/cla:spec-to-pr add a --dry-run`
- **THEN** `--dry-run` is read as a flag and the run is a dry run

#### Scenario: Flags after a change name

- **WHEN** a calling skill runs `/cla:spec-to-pr` with a change name followed by `--unattended --pr-rounds 1`
- **THEN** both flags take effect and the change name is read without them

### Requirement: A cause found by a test escalation reaches what ships

When a test-phase escalation to `/cla:diagnose` confirms a cause, `/cla:spec-to-pr` SHALL state that cause in the pull request body and `/cla:lite-pr` SHALL state it in the commit message, so the cause is readable after the session ends.

#### Scenario: A confirmed cause in a spec-to-pr run

- **WHEN** a `/cla:spec-to-pr` run's test escalation reports a confirmed cause
- **THEN** the opened pull request's body states that cause
