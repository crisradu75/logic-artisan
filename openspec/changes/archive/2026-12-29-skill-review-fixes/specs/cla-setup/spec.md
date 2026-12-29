## MODIFIED Requirements

### Requirement: Setting up a repo's cla.io tree and economy rules file

`/cla:cla-setup` SHALL create what is missing of a repo's `cla.io/` tree and the `.gitignore` line that keeps chain run notes untracked, SHALL write `.claude/rules/cla-economy.md` and `.claude/cla-orchestration.md` whole on every run and report each as `created`, `replaced` or `unchanged`, SHALL create no overlay, and SHALL change no other existing file without the user's yes except to append that line when no `.gitignore` in the repo ignores the notes and to refresh its setup stamp.

#### Scenario: A fresh repo

- **WHEN** `/cla:cla-setup` runs in a repo with no `cla.io/` directory, no `.gitignore` and neither rules file
- **THEN** it creates the directories, the empty ledger, the seeded files, both rules files and a `.gitignore` holding the run-notes line, and no overlay

#### Scenario: A repo already set up with a rules file that differs

- **WHEN** `/cla:cla-setup` runs where some of the tree exists, `.gitignore` already holds the run-notes line, and a rules file differs from the fresh text
- **THEN** it replaces that rules file and reports `replaced`, and every other existing file is left as it was

#### Scenario: Only this clone or machine ignores the notes

- **WHEN** the user's global git excludes or the clone's own exclude file ignores the run notes but no `.gitignore` in the repo does
- **THEN** `/cla:cla-setup` appends the line to `.gitignore` and leaves every other line as it was

### Requirement: Setup records the plugin version it ran from

`/cla:cla-setup` SHALL record in one stamp file the version of the plugin it ran from, once both economy rules files hold that plugin's text, SHALL report a stamp it found missing, unreadable or older and refresh it, and SHALL leave the stamp byte-identical on a re-run with the same version.

#### Scenario: A re-run on the same plugin version

- **WHEN** `/cla:cla-setup` runs again from the plugin version the stamp already records
- **THEN** it reports the stamp `unchanged` and its bytes are as they were

#### Scenario: A stamp from an older plugin

- **WHEN** the stamp records an older version than the running plugin's, compared number by number so that 2.10.0 is newer than 2.9.0
- **THEN** setup reports it stale, naming both versions, and rewrites it with the running version

#### Scenario: Setup cannot vouch for the copies or write safely

- **WHEN** either economy rules file is missing or does not hold the running plugin's text, the running plugin's version cannot be read, or the stamp or its folder is a symbolic link
- **THEN** setup reports the stamp `NOT written` with the reason and leaves whatever is there as it was

### Requirement: A run warns when the repo's setup is stale

`/cla:multi-pr`, `/cla:multi-lite` and `/cla:autopilot`, once at the start of a run, and `/cla:spec-to-pr` SHALL warn with a line telling the user to run `/cla:cla-setup` when the setup stamp is missing, unreadable or older than the running plugin, or when a rules file that setup writes is missing, and SHALL never stop the run for it.

#### Scenario: A chain in a repo set up by an older plugin, or never stamped

- **WHEN** a chain run starts where the stamp is missing or records an older version
- **THEN** the chain prints one warning at its start, ending with "run /cla:cla-setup", and goes on

#### Scenario: A stamp from a newer plugin

- **WHEN** the stamp records a newer version than the running plugin's and both rules files are present
- **THEN** no warning is printed

#### Scenario: The check cannot run

- **WHEN** the running plugin's manifest cannot be read or holds no numeric version
- **THEN** the run says the setup stamp was not checked, never that it is current, and goes on

## ADDED Requirements

### Requirement: Every session loads only the short rules file

The rules file that every session of a set-up repo loads, `.claude/rules/cla-economy.md`, SHALL hold only the rules every agent needs and tell an agent to read `.claude/cla-orchestration.md`, which nothing loads by itself, before it dispatches an agent, opens a pull request or sizes its review, or runs test suites across parallel agents.

#### Scenario: An agent that only does what it was handed

- **WHEN** an agent that dispatches nothing starts in a set-up repo
- **THEN** it loads model by task, the quality floor and the pointer, and not the orchestration cost rules, the review-sizing table or the implementer table

#### Scenario: An agent that orchestrates

- **WHEN** an agent is about to dispatch another agent
- **THEN** the loaded file names the second file, which holds the cost rules, the review-sizing table and the implementer table

### Requirement: Setup writes both rules files or says which it could not

When `/cla:cla-setup` cannot safely write either economy rules file, it SHALL report `NOT written` with the reason for each file it did not write, SHALL write nothing through or over a symbolic link, and SHALL never write a fresh short rules file when the file it points at could not be written.

#### Scenario: The second file is a symbolic link

- **WHEN** `.claude/cla-orchestration.md` is a symbolic link
- **THEN** the step fails naming it, the link and its target stay as they were, and the existing short rules file is left as it was and reported `NOT written`

#### Scenario: A write fails partway

- **WHEN** the second file is written and replacing the short rules file then fails
- **THEN** the step fails naming the short rules file, which stays whole as it was
