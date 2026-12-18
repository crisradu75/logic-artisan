## MODIFIED Requirements

### Requirement: Causes are ranked and written down before any edit

`/cla:diagnose` SHALL write three to five candidate causes, each with what would prove it wrong, ranked before any edit, SHALL let the user prune the list unless it was invoked with `--unattended`, and with that flag SHALL proceed on the top cause without asking and put the full list in its report.

#### Scenario: Run by a user

- **WHEN** a user starts the skill and answers its questions
- **THEN** the ranked causes are shown for the user to prune before the first test of one

#### Scenario: Run inside an unattended change run

- **WHEN** a calling skill invokes it with `--unattended`
- **THEN** the skill tests the top cause without asking and its report lists every ranked cause

#### Scenario: A caller that omits the flag

- **WHEN** another skill invokes it without `--unattended`
- **THEN** the ranked causes are shown for pruning, as for a user who started it
