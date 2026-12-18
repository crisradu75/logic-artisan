# repo-context Specification

## Purpose

**Serves:** the plugin's skills and the maintainers who rely on a repo's facts and records.

Where a repo keeps the facts and records the plugin's skills read and write, and the skills and checkers that maintain them.

## Requirements

### Requirement: Internal terminology

A skill that settles a naming question SHALL record it in `cla.io/terminology.md` within the same session, as an entry `**Term**: what it IS. _Avoid_: alias-1, alias-2`, and no skill SHALL read or change a glossary the repo keeps for external or business terms.

#### Scenario: A name is settled

- **WHEN** a session settles what an internal thing is called
- **THEN** `cla.io/terminology.md` holds the entry before the session ends, creating the file if needed

### Requirement: Checking recorded paths

The plugin SHALL ship a checker a consuming repo runs as `python3 <path>` that names the file, line and path of every repo path in `cla.io/project-facts.md` or an overlay that no longer exists, exiting 0 when none is stale, 1 when some are, and 2 when it cannot run.

#### Scenario: A renamed directory

- **WHEN** the facts file names a path under a top-level directory that was since renamed or removed, committed or only staged
- **THEN** the checker reports that file, line and path and exits 1

#### Scenario: A path that was never in this repo

- **WHEN** the facts file names a path whose first part was never a top-level directory of this repo, such as another repo's folder or an owner and name pair
- **THEN** the checker does not report it, and if git cannot give the repo's history it says so on stderr and checks as before

#### Scenario: A machine-local file

- **WHEN** the facts file names a machine-local file such as a local settings file that git does not track and that is absent from this clone
- **THEN** the checker does not report it

### Requirement: Optional per-skill overlays

A skill SHALL read the repo's commands, paths, ports, install steps and env files from `cla.io/project-facts.md`, except a path or command only one of its overlay's rules uses, SHALL treat its overlay `cla.io/overlays/<skill>.md` and any `*.local.md` file it reads as optional repo-specific settings, and SHALL run to completion on its generic procedure when they are absent.

#### Scenario: No overlay

- **WHEN** a skill runs in a repo with no overlay for it
- **THEN** it completes using its generic procedure and the facts file

#### Scenario: An overlay that is present

- **WHEN** a skill runs in a repo whose overlay sets a value for it
- **THEN** the skill uses that value

#### Scenario: A fact left in an old overlay

- **WHEN** the facts file lacks a fact a skill needs and that skill's overlay exists
- **THEN** the skill tells the user to run `/cla:cla-setup` to move it

### Requirement: An overlay cannot relax a stop, a protected-area rule or a field another skill reads

A skill SHALL apply its overlay `cla.io/overlays/<skill>.md` only to add rules or narrow its own, SHALL follow its own rule when an overlay line would relax a stop, a protected-area rule or a report field another skill reads, and SHALL tell the user which overlay line it did not apply.

#### Scenario: An overlay line removes a stop

- **WHEN** an overlay line tells a skill to skip a stop the skill itself requires
- **THEN** the skill stops as its own rule says and names the overlay line it did not apply

#### Scenario: An overlay changes the wording of a report

- **WHEN** an overlay changes the order or wording of a report in a way no other skill reads
- **THEN** the skill applies it

#### Scenario: An overlay changes a report field another skill reads

- **WHEN** an overlay line renames, drops or reorders a report field another skill reads, such as the `Risk:` line of a pull request body
- **THEN** the skill keeps the field as its own rule words it and names the overlay line it did not apply

### Requirement: Every skill applies its overlay

Every skill the plugin ships, other than the setup skill, SHALL apply the repo's overlay for it when one is present, within the limits that bind every overlay.

#### Scenario: An overlay for a skill that never read one

- **WHEN** a repo adds `cla.io/overlays/diagnose.md` with a rule for that skill
- **THEN** `/cla:diagnose` applies the rule on its next run
