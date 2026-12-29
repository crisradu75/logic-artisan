# cla-setup Specification

## Purpose

**Serves:** maintainers who set up a repo to use the plugin.

What `/cla:cla-setup` creates, proposes and asks when it sets a repo up.

## Requirements

### Requirement: OpenSpec authoring rules on setup

`/cla:cla-setup` SHALL create `openspec/config.yaml` with the shipped `rules:` block when `openspec/` has no config, and otherwise SHALL list each shipped rule the existing config lacks, leaving that file unchanged unless the user agrees to update it.

#### Scenario: No config file

- **WHEN** `/cla:cla-setup` runs in a repo with `openspec/` and neither `openspec/config.yaml` nor `openspec/config.yml`
- **THEN** it creates `openspec/config.yaml` holding the shipped rules block

#### Scenario: An existing config.yaml or config.yml

- **WHEN** `/cla:cla-setup` runs in a repo whose `openspec/config.yaml` or `openspec/config.yml` exists
- **THEN** no new config file is created, the existing one is unchanged, and each shipped rule it lacks is listed as missing or outdated

#### Scenario: The user agrees to update the rules

- **WHEN** `/cla:cla-setup` has listed missing or outdated rules and the user agrees to update them
- **THEN** the listed rules are added to the existing config and the repo's own rules stay

### Requirement: Stakes and change budget on setup

`/cla:cla-setup` SHALL ask the owner for a short Stakes section of `cla.io/project-facts.md` (who uses the repo, what a bug costs, its protected areas) and offer a lean or a protected change budget from the answers, which the owner confirms or edits.

#### Scenario: A repo with a protected area

- **WHEN** the owner names a protected area or says the repo ships to other repos
- **THEN** setup offers the protected budget, and the seeded rules carry its numbers

#### Scenario: A repo with none

- **WHEN** the facts file says `- Change budget: lean`
- **THEN** the seeded rules carry the lean numbers, and the protected numbers stay as the sentence a change opts in to with `Budget: protected`

### Requirement: Retired ledgers on setup

`/cla:cla-setup` SHALL list each retired run ledger present in the repo's `cla.io/retro/` and delete them only on the user's explicit yes, leaving every other file there untouched.

#### Scenario: Retired ledgers present

- **WHEN** `/cla:cla-setup` runs where `cla.io/retro/` holds a retired ledger beside the live ones
- **THEN** it lists only the retired ledger and deletes nothing until the user agrees

#### Scenario: The user declines

- **WHEN** the user answers anything but yes
- **THEN** every listed ledger is kept and reported as kept

#### Scenario: The codify ledger

- **WHEN** `cla.io/retro/` holds the codify-learnings ledger
- **THEN** `/cla:cla-setup` lists it as a retired ledger

### Requirement: Repo facts and overlay rules on setup

`/cla:cla-setup` SHALL propose the repo's facts (install, build, test and dev commands, ports, workspace members, and paths) for `cla.io/project-facts.md` from its manifests, config and overlays, SHALL keep in each overlay every rule it states, with any path or command only that rule uses, moving only an incident's story to the lessons log, and SHALL write a file, delete an overlay left with no rule, or add a token-list entry only on the user's yes.

#### Scenario: A repo with no facts file

- **WHEN** `/cla:cla-setup` runs in a repo with no `cla.io/project-facts.md` and the user agrees to its proposal
- **THEN** it creates the file, filled from the repo's manifests and config

#### Scenario: A command kept in an overlay

- **WHEN** an overlay holds the repo's test command
- **THEN** `/cla:cla-setup` proposes moving it into `cla.io/project-facts.md` and changes neither file without the user's yes

#### Scenario: A rule inside a dated incident

- **WHEN** an overlay's dated incident states a rule for this repo
- **THEN** the proposal keeps that rule in the overlay in a line or two and moves only the story to the lessons log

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

### Requirement: Setup offers to refresh a stale push guard

`/cla:cla-setup` SHALL compare an existing `pre-push` hook with the one the plugin ships, SHALL offer to replace one that is an older or edited copy of the plugin's guard and replace it only on the user's yes, and SHALL leave any other hook, a symlinked one included, as it found it.

#### Scenario: The shipped guard is already installed

- **WHEN** the repo's `pre-push` hook matches the shipped one
- **THEN** setup reports it current and asks nothing

#### Scenario: A stale copy of the guard

- **WHEN** the repo's `pre-push` hook is an older copy of the plugin's guard
- **THEN** setup shows the difference and replaces the hook only after the user's yes

#### Scenario: A hook of the repo's own

- **WHEN** the repo's `pre-push` hook is not the plugin's guard
- **THEN** setup leaves it unchanged and tells the user to merge the guard in by hand

### Requirement: Setup asks the test-proof question once

In a repo with `openspec/` and no `Test proof granularity` line in `cla.io/project-facts.md`, `/cla:cla-setup` SHALL ask once whether tests prove each requirement or each scenario, recommending requirement, and SHALL write the answer as that one line only on the user's yes.

#### Scenario: No granularity line yet

- **WHEN** `/cla:cla-setup` runs in a repo with `openspec/` whose facts file has no `Test proof granularity` line
- **THEN** it asks the question with requirement recommended and writes the line only after the user's yes

#### Scenario: A line already present

- **WHEN** the facts file already holds a `Test proof granularity` line
- **THEN** `/cla:cla-setup` does not ask and keeps the line as written

### Requirement: Setup checks that its protected files were left alone

`/cla:cla-setup` SHALL record the repo's instruction files, Claude Code settings and own rules files, an existing feedback notes file, the machine-read local files, the terminology file and the overlays before it writes anything, and at the end SHALL report the run as not clean, naming each file, when one of them was changed, created or deleted without the user's yes, or SHALL say the check could not run.

#### Scenario: An instruction file changed during the run

- **WHEN** a setup run leaves `CLAUDE.md` different from how it was when the run started
- **THEN** the setup guard's `verify` exits 1 and names the file as changed, even when the user said yes to it, and setup does not call the run clean

#### Scenario: A change the user agreed to

- **WHEN** the user said yes to a reconcile of the terminology file and the run changed only that file
- **THEN** `verify` with that file passed as `--approved` exits 0 and names the approved change

#### Scenario: A file already edited before the run

- **WHEN** the owner had uncommitted edits in `CLAUDE.md` before the run and the run left it as it found it
- **THEN** `verify` exits 0, and a missing, corrupt or stale snapshot makes it exit 2, never 0

### Requirement: Setup creates no overlay and no terminology file

`/cla:cla-setup` SHALL report the run as not clean when an overlay or the terminology file exists at the end of the run that did not exist at its start, whatever the user agreed to.

#### Scenario: A new overlay

- **WHEN** a setup run writes `cla.io/overlays/spec-to-pr.md` where no such file existed before
- **THEN** the setup guard's `verify` exits 1 and names the overlay as created, with or without `--approved`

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
