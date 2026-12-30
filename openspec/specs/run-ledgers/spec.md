# run-ledgers Specification

## Purpose

**Serves:** maintainers who read retro reports about past skill runs.

The run records skills append under a repo's `cla.io/retro/`, and the retro reports read from them.

## Requirements

### Requirement: Ledger files

Skills that record their runs SHALL append one JSON object per line to a ledger in the repo's `cla.io/retro/` directory, or in the directory `CLAUDE_RETRO_DIR` names, and a record that is not a single JSON object SHALL be refused, leaving the ledger unchanged.

#### Scenario: A run is recorded

- **WHEN** a skill records a run
- **THEN** the ledger gains exactly one line holding that run's JSON object

#### Scenario: A broken record

- **WHEN** a skill hands the writer something that is not a JSON object
- **THEN** the writer refuses it and the ledger is unchanged

### Requirement: The spec-to-pr run record

Each `/cla:spec-to-pr` run SHALL append one record to `cla.io/retro/spec-to-pr-runs.jsonl` giving its time, change and mode, the flags it was invoked with, how many times it escalated to `/cla:diagnose`, and, for each phase, its status, the reason for a warning or failure, and the rounds used, with the pull request review phase also giving the Critical and Important findings each round found.

#### Scenario: A run with two pull request review rounds

- **WHEN** a run's pull request review takes two rounds
- **THEN** its record lists both rounds in order with the findings each found

#### Scenario: A run invoked with flags

- **WHEN** a run is invoked with `--inherits` and `--pr-rounds 1`
- **THEN** its record lists both flag names, without their values

### Requirement: Handoff suggests a retro on repeated trouble

After recording its run, `/cla:spec-to-pr` SHALL print one line suggesting `/cla:spec-to-pr-retro` when, among the repo's last five run records, the test phase used its whole round cap in at least three, the pull request review phase ended at its round cap with a warning or failure in at least three, or one warning reason appears in at least two, and SHALL print nothing otherwise, never blocking the run.

#### Scenario: Revise keeps ending at its cap with a warning or failure

- **WHEN** the pull request review phase ended at its round cap with a warning or failure in three of the last five runs
- **THEN** Handoff prints one line naming that and suggesting the retro

#### Scenario: Revise reaches its cap cleanly

- **WHEN** the pull request review phase used its whole round cap in each of the last five runs and never warned or failed
- **THEN** Handoff prints nothing for it

#### Scenario: A quiet ledger

- **WHEN** no phase hit its cap in three of the last five runs and no warning reason repeats
- **THEN** Handoff prints nothing extra and the run ends as before

### Requirement: Summarising flag use and diagnose escalations

`/cla:spec-to-pr-retro` SHALL report, over the summarised runs whose records carry them, how many runs used each flag, and how many runs escalated to `/cla:diagnose` and how many times in all.

#### Scenario: Flags across runs

- **WHEN** three summarised runs record their flags, two of them `--inherits`, and a fourth record predates flags
- **THEN** the summary reports `--inherits` used in two of the three runs that recorded flags

#### Scenario: Diagnose escalations

- **WHEN** of three summarised runs one escalated twice, one once and one never
- **THEN** the summary reports two escalating runs and three escalations

### Requirement: The spec-to-pr run record rides its pull request

`/cla:spec-to-pr` SHALL commit its run record only on the branch of the pull request it opened, never on the base branch, and when it opened none SHALL leave the record uncommitted and say so in its report.

#### Scenario: A run that opened a pull request

- **WHEN** a run ends with its pull request open
- **THEN** its run record is committed on that pull request's branch

#### Scenario: A run that opened none

- **WHEN** a run ends without opening a pull request
- **THEN** its run record stays uncommitted and its report says so

### Requirement: Chain run notes stay local

`/cla:multi-lite` and `/cla:multi-pr` SHALL keep their run notes as local working state that no step adds, commits or pushes, and a resume that cannot find them SHALL fall back to the state of the pull requests on GitHub.

#### Scenario: A chain ends with a pull request open

- **WHEN** a chain finishes with some of its pull requests still open
- **THEN** its run notes stay uncommitted on the machine that ran it and no branch gets a notes commit

#### Scenario: Resuming where the notes are missing

- **WHEN** a chain is re-run on another machine, or after its notes file was deleted
- **THEN** it reads each change's state from GitHub instead

### Requirement: Summarising recent spec-to-pr runs and their second rounds

`/cla:spec-to-pr-retro [N]` SHALL summarise the last N runs of each spec-to-pr ledger, 10 by default, reading every repo the fleet file lists or, when the file is missing or none of its repos exists, only the repo's own ledger and saying so, naming each ledger read, counting an unreadable record as skipped, and reporting how many of those runs' changes had a second PR review round and how many found a Critical or Important finding there, in total and by what started that round.

#### Scenario: One unreadable record

- **WHEN** a ledger holds one record with a field of the wrong shape
- **THEN** the summary covers every other record and counts the skipped one

#### Scenario: No fleet on this machine

- **WHEN** the fleet file is missing or lists no repo that exists on the machine
- **THEN** the summary reads only the repo's own ledger and says why

#### Scenario: Second-round yield, in total and by what started the round

- **WHEN** three changes had a second pull request review round, two following a protected-area fix and finding something, one following a re-entry on still-open findings and finding nothing
- **THEN** the summary reports three such changes, two of which found one, and reports each kind apart so the empty kind is visible next to the one still finding defects

### Requirement: Counting review findings that set the code against the specs

A spec-to-pr run record SHALL count the code reviewer's findings that set the code against the specs and that triage kept, and the retro summary SHALL total that count over the runs that carry it, counting a record without it as unrecorded rather than as zero.

#### Scenario: A run whose review kept two spec findings

- **WHEN** a run's code reviewer reports two findings against the specs and triage keeps both
- **THEN** the run's record carries a count of two

#### Scenario: A record from before the count

- **WHEN** the summary reads a record that carries no such count
- **THEN** it reads the record and leaves it out of the runs that recorded the count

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
