## MODIFIED Requirements

### Requirement: A permission that can never match is not saved

`/cla:save-permissions` SHALL refuse to save any new entry of a form Claude Code's documentation says never matches a tool call, SHALL then write nothing, and SHALL name each such entry with the form that matches; a form the documentation leaves open SHALL NOT be refused.

#### Scenario: A write rule with a path

- **WHEN** the new entries include a write rule scoped to a folder
- **THEN** nothing is written and the skill names the entry and the edit rule to use instead

#### Scenario: A live entry beside it

- **WHEN** the new entries are one exact command and one path-scoped search rule
- **THEN** neither is written, so no grant is saved partly without the user knowing

#### Scenario: A rule for a whole compound command

- **WHEN** a new command rule joins two commands with an unquoted `&&`
- **THEN** nothing is written and the skill names one rule per command to use instead
