## MODIFIED Requirements

### Requirement: Only new permissions are listed

`/cla:save-permissions` SHALL list the tool permissions granted in the conversation that the project's local settings do not already allow, and when there are none SHALL say so and write nothing, after showing any entry already saved that can never match, unless the user accepts a replacement for one.

#### Scenario: Nothing new

- **WHEN** every granted permission is already in the allowlist
- **THEN** the skill says so and the settings file is not written

### Requirement: A permission that can never match is not saved

`/cla:save-permissions` SHALL refuse to save any new entry of a form that Claude Code's documentation, or a recorded test of Claude Code, shows never matches a tool call, SHALL then write nothing, and SHALL name each such entry with the form that matches; a form neither settles SHALL NOT be refused.

#### Scenario: A write rule with a path

- **WHEN** the new entries include a write rule scoped to a folder
- **THEN** nothing is written and the skill names the entry and the edit rule to use instead

#### Scenario: A live entry beside it

- **WHEN** the new entries are one exact command and one path-scoped search rule
- **THEN** neither is written, so no grant is saved partly without the user knowing

#### Scenario: A rule for a whole compound command

- **WHEN** a new command rule joins two commands with an unquoted `&&`
- **THEN** nothing is written and the skill names one rule per command to use instead
