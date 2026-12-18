## MODIFIED Requirements

### Requirement: Setting up a repo's cla.io tree and economy rules file

`/cla:cla-setup` SHALL create whatever is missing of a repo's `cla.io/` tree and the `.gitignore` line that keeps chain run notes untracked, SHALL write `.claude/rules/cla-economy.md` whole on every run and report `created`, `replaced` (existing content differed) or `unchanged`, SHALL create no overlay, and SHALL change no other existing file without the user's yes except to append that line when no `.gitignore` in the repo ignores the notes and to refresh its setup stamp.

#### Scenario: A fresh repo

- **WHEN** `/cla:cla-setup` runs in a repo with no `cla.io/` directory, no `.gitignore` and no `.claude/rules/cla-economy.md`
- **THEN** it creates the directories, the empty ledger, the seeded files, the rules file and a `.gitignore` holding the run-notes line, and no overlay

#### Scenario: A repo already set up with a rules file that differs

- **WHEN** `/cla:cla-setup` runs where some of the tree exists, `.gitignore` already holds the run-notes line, and the rules file differs from the fresh text
- **THEN** it replaces the rules file and reports `replaced`, and every other existing file is left as it was

#### Scenario: Only this clone or machine ignores the notes

- **WHEN** the user's global git excludes or the clone's own exclude file ignores the run notes but no `.gitignore` in the repo does
- **THEN** `/cla:cla-setup` appends the line to `.gitignore` and leaves every other line as it was

## ADDED Requirements

### Requirement: Setup records the plugin version it ran from

`/cla:cla-setup` SHALL record in one stamp file the version of the plugin it ran from, once the economy rules file holds that plugin's text, SHALL report a stamp it found missing, unreadable or older and refresh it, and SHALL leave the stamp byte-identical on a re-run with the same version.

#### Scenario: A re-run on the same plugin version

- **WHEN** `/cla:cla-setup` runs again from the plugin version the stamp already records
- **THEN** it reports the stamp `unchanged` and its bytes are as they were

#### Scenario: A stamp from an older plugin

- **WHEN** the stamp records an older version than the running plugin's, compared number by number so that 2.10.0 is newer than 2.9.0
- **THEN** setup reports it stale, naming both versions, and rewrites it with the running version

#### Scenario: Setup cannot vouch for the copies or write safely

- **WHEN** the economy rules file step reports `NOT written`, the running plugin's version cannot be read, or the stamp or its folder is a symbolic link
- **THEN** setup reports the stamp `NOT written` with the reason and leaves whatever is there as it was

### Requirement: A run warns when the repo's setup is stale

`/cla:multi-pr`, `/cla:multi-lite` and `/cla:autopilot`, once at the start of a run, and `/cla:spec-to-pr` SHALL warn with a line telling the user to run `/cla:cla-setup` when the setup stamp is missing, unreadable or older than the running plugin, and SHALL never stop the run for it.

#### Scenario: A chain in a repo set up by an older plugin, or never stamped

- **WHEN** a chain run starts where the stamp is missing or records an older version
- **THEN** the chain prints one warning at its start, ending with "run /cla:cla-setup", and goes on

#### Scenario: A stamp from a newer plugin

- **WHEN** the stamp records a newer version than the running plugin's
- **THEN** no warning is printed

#### Scenario: The check cannot run

- **WHEN** the running plugin's manifest cannot be read or holds no numeric version
- **THEN** the run says the setup stamp was not checked, never that it is current, and goes on
