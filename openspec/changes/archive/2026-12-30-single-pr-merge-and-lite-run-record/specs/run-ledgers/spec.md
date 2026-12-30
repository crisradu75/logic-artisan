## REMOVED Requirements

### Requirement: Only checked spec-to-pr run records are written

**Reason**: the writer now accepts a second ledger, so the heading and the ledger its refusal names are out of date.

**Migration**: "Only checked run records are written" keeps every rule for both ledgers.

## ADDED Requirements

### Requirement: Only checked run records are written

The writer SHALL append only to the spec-to-pr and lite-pr ledgers, refusing any other ledger and any record whose fields or values do not match its ledger's shape, with one line that names the ledgers it accepts or every field that does not match, leaving the ledger unchanged; a skill whose record is refused SHALL correct it and try once more, then finish its run whether or not the record was written.

#### Scenario: Phases written as an object

- **WHEN** a record gives its phases as an object instead of a list
- **THEN** the writer refuses it with a line naming `phases`, and the ledger is unchanged

#### Scenario: The retired codify ledger

- **WHEN** a skill writes to the codify-learnings ledger
- **THEN** the writer refuses it with a line naming the two ledgers it accepts, and writes nothing

#### Scenario: A record refused twice

- **WHEN** a skill's corrected record is refused again
- **THEN** the skill reports that the record was not written and its run still finishes

### Requirement: The lite-pr run record

Each `/cla:lite-pr` run that opened a pull request SHALL append one record to `cla.io/retro/lite-pr-runs.jsonl` giving its end time, its branch, each phase's status with the reason for a warning or failure, and the blocking findings each review pass found.

#### Scenario: A run with an open finding

- **WHEN** a run ends with its pull request open and one blocking finding deferred
- **THEN** its record gives the review phase as a warning with the reason

#### Scenario: A run that stopped before its pull request

- **WHEN** a run stops on a failing test
- **THEN** it writes no record and leaves the ledger as it was

### Requirement: The lite-pr run record rides its pull request

`/cla:lite-pr` SHALL commit its run record only on the branch of the pull request it opened, as the run's last commit, and SHALL say in its report when the record was not written, committed or pushed, without failing the run.

#### Scenario: The record cannot be written

- **WHEN** the writer refuses the corrected record or cannot write the file
- **THEN** the pull request stays open and the report says the record was not written and why

### Requirement: A run record's duration comes from the clock

A run record MAY carry the start time read when the run began, and for one that does the writer SHALL add the whole wall minutes between start and end itself, SHALL refuse a start later than the end, and SHALL accept a record with no start time.

#### Scenario: A run of an hour and a half

- **WHEN** a record gives a start of 13:00 and an end of 14:30 the same day
- **THEN** the stored record carries 90 wall minutes

#### Scenario: A start after the end

- **WHEN** a record's start is later than its end
- **THEN** the writer refuses it with a line naming the start time

#### Scenario: A record from before the field

- **WHEN** a record carries no start time
- **THEN** it is written as before, with no duration

### Requirement: Token counts are recorded, never estimated

A run record MAY carry token counts by source, the run's dispatched agents and its main session, as whole numbers, and a source whose count is not available SHALL be left out rather than estimated.

#### Scenario: One agent reported no usage

- **WHEN** one of a run's agents reports no token usage
- **THEN** the record carries no count for the dispatched agents

### Requirement: Summarising run time and tokens

`/cla:spec-to-pr-retro` SHALL report the median wall minutes and the tokens by source of the summarised runs that recorded them, counting the runs that did not as unrecorded, and SHALL give the output it gave before for a repo whose records carry neither.

#### Scenario: Some runs recorded a duration

- **WHEN** two of three summarised runs recorded their wall minutes
- **THEN** the summary gives the median of the two and counts one run as unrecorded

#### Scenario: Only older records

- **WHEN** no record carries a duration or tokens and there is no lite record
- **THEN** the summary and the retro suggestion are the same as before these fields existed

### Requirement: Summarising lite-pr runs

`/cla:spec-to-pr-retro` SHALL give a short summary of the lite-pr ledger beside each spec-to-pr ledger it reads: how many runs, how many ended with a warned or failed phase, their median wall minutes and their tokens, counting lines it cannot read as skipped.

#### Scenario: Lines from the older lite ledger

- **WHEN** a lite ledger holds lines written before it was retired and two current records
- **THEN** the summary covers the two and counts the others as skipped
