## ADDED Requirements

### Requirement: A permission that can never match is not saved

`/cla:save-permissions` SHALL refuse to save any new entry of a form Claude Code's documentation says never matches a tool call, SHALL then write nothing, and SHALL name each such entry with the form that matches; a form the documentation leaves open SHALL NOT be refused.

#### Scenario: A write rule with a path

- **WHEN** the new entries include a write rule scoped to a folder
- **THEN** nothing is written and the skill names the entry and the edit rule to use instead

#### Scenario: A live entry beside it

- **WHEN** the new entries are one exact command and one path-scoped search rule
- **THEN** neither is written, so no grant is saved partly without the user knowing

### Requirement: Every save is checked against the saved file

`/cla:save-permissions` SHALL, after every write, read the saved settings file back and confirm each new entry is in its allowlist, and SHALL report the write as failed, naming the missing entries, when one is not.

#### Scenario: The file on disk lacks an entry

- **WHEN** the written file does not hold one of the new entries
- **THEN** the skill reports the save as failed and names that entry

### Requirement: Dead entries already saved are shown, not removed

`/cla:save-permissions` SHALL list each entry already in the allowlist that can never match, by the same rules as new entries, without writing the file, and SHALL remove one only on the user's yes.

#### Scenario: An old search rule in the file

- **WHEN** the allowlist already holds a path-scoped search rule
- **THEN** the skill lists it as dead with its replacement and leaves it in place unless the user says yes
