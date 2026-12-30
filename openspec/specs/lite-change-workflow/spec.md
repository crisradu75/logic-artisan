# lite-change-workflow Specification

## Purpose

**Serves:** maintainers who take a small change to a pull request without OpenSpec.

What the plugin promises when a change takes the lite path from a description to a reviewed, tested, opened pull request.

## Requirements

### Requirement: A small change without OpenSpec

`/cla:lite-pr` SHALL take a change that touches no protected area or shipped behaviour from a description to an opened pull request with its docs and tests, one test pass (and another before a `--merge`) and one review round with a single fix round (two for a fix touching a protected area), writing no OpenSpec change and editing a live spec only when an outcome or interface changes.

#### Scenario: A small fix

- **WHEN** a user runs `/cla:lite-pr` with a one-line description of a small fix
- **THEN** a reviewed pull request with the fix and its test is opened, with no OpenSpec change directory

### Requirement: A test already failing on the base is labelled, not fixed

Before spending its one fix, `/cla:lite-pr` SHALL label a failing test `probably already failing on the base branch: <test>` when neither the test nor any code it reaches, directly or through other modules, shares a file with the change, and SHALL make no edit to fix a labelled test.

#### Scenario: A failing test unrelated to the change

- **WHEN** the gate fails on a test that, with all the code it reaches, shares no file with the change
- **THEN** the test is labelled as probably already failing on the base branch, and the one fix is not spent on it
- **AND** the uncommitted changes and every other branch are left exactly as they were, and no extra test run is made to establish the label

#### Scenario: A failing test the change touched

- **WHEN** the failing test, or code it reaches, is in a file the change added or edited
- **THEN** the test is not labelled, and the usual one fix applies to it

#### Scenario: A failure reached only indirectly, or not a test failure

- **WHEN** a test fails because it reaches changed code only through an untouched module, or the failure is a build or typecheck error
- **THEN** it is not labelled, and the usual one fix applies to it

### Requirement: A labelled failure ships only by a person's choice

When a failure carries that label, `/cla:lite-pr` SHALL ask a present user whether to open the pull request with `Known failing before this change: <test>, not fixed here` in its body, and when run with `--unattended` SHALL halt with the label as its reason, so a red gate never ships unattended.

#### Scenario: The user chooses to ship

- **WHEN** the user agrees to ship with a labelled failure
- **THEN** the pull request is opened, and its body says `Known failing before this change: <test>, not fixed here`

#### Scenario: The user declines

- **WHEN** the user declines to ship with a labelled failure
- **THEN** the test is handled as an unlabelled failure, and no pull request is opened while it is still red

#### Scenario: An unattended run

- **WHEN** a run started with `--unattended` has a labelled failure
- **THEN** the run halts without opening a pull request, and its reason names the labelled test

### Requirement: One reported rerun for a failure with no code error

When a failure's log shows no failed assertion, compiler error or test error and names an unreachable network or service, `/cla:lite-pr` SHALL rerun the failing check once with no edit, at most once per run and without using its one fix, and SHALL report the failure as a suspected flake.

#### Scenario: An unreachable service, then a green rerun

- **WHEN** the only error in the log is a refused connection to a service, and the rerun passes
- **THEN** the run goes on to open the pull request, and the pull request reports the suspected flake

#### Scenario: A real failure or a bare timeout

- **WHEN** the log shows a failed assertion, or shows only a timeout
- **THEN** no rerun happens, and the usual one fix applies

#### Scenario: The rerun is still red

- **WHEN** the rerun fails again
- **THEN** the one fix is still available, and no second rerun happens

### Requirement: A search for duplicate work before building

While planning, `/cla:lite-pr` SHALL search the repo's pull requests in every state and the base branch's recent commits for work matching the change, and on a likely match SHALL show it and wait for a present user's reply, or, when run with `--unattended`, continue and name the match in the pull request body.

#### Scenario: A likely match with the user present

- **WHEN** the search finds a merged pull request that made the same change
- **THEN** the match is shown, and implementation waits for the user's reply

#### Scenario: A likely match in an unattended run

- **WHEN** a run started with `--unattended` finds a likely match
- **THEN** the run continues, and the pull request body names the match

#### Scenario: No GitHub remote, or a failed search

- **WHEN** the repo has no GitHub remote, or the search cannot run
- **THEN** the run continues without halting, and its report says the search was skipped and why
- **AND** when a pull request is opened, its body says so too

### Requirement: Matched work is left untouched

`/cla:lite-pr` SHALL only read what its duplicate-work search finds, and SHALL never comment on, edit, label, close, merge, check out or push to a matched pull request or its branch.

#### Scenario: Another session's open pull request matches

- **WHEN** the search matches an open pull request this run did not open
- **THEN** that pull request and its branch are left exactly as they were, and the match is only shown or named

### Requirement: The pull request says what was checked

`/cla:lite-pr` SHALL put one `Checks:` line next to the `Risk:` line in the pull request body, naming the checks that ran, each check skipped with its reason, and any known-failing, suspected-flake, likely-duplicate or no-seam note.

#### Scenario: A docs-only change

- **WHEN** a change touches no source-affecting file, so the test gate is skipped
- **THEN** the `Checks:` line says the test gate was skipped because the change is docs-only

#### Scenario: A run with notes

- **WHEN** a run reran a suspected flake and found a likely duplicate
- **THEN** the `Checks:` line names both notes, and the `Risk:` line still appears next to it, unchanged

#### Scenario: A bug fix with no correct test seam

- **WHEN** a bug fix has no correct place for a regression test
- **THEN** the `Checks:` line carries the no-seam note `no regression test: no correct seam for <cause>`

### Requirement: A bug fix starts with its regression test

For a bug fix, `/cla:lite-pr` SHALL write the regression test and see it fail before it changes the code, and when no correct place for a test exists SHALL record `no regression test: no correct seam for <cause>` on the pull request's `Checks:` line and write no feedback file.

#### Scenario: A bug with a testable cause

- **WHEN** the change fixes a bug whose cause a test can reach
- **THEN** the test is written and seen failing before the fix

#### Scenario: A bug with no correct test seam

- **WHEN** no correct place for a test exists
- **THEN** the `Checks:` line says there is no regression test and why, and no file is written under the feedback folder

### Requirement: The pull request description describes the branch as it is

After a review fix round, `/cla:lite-pr` SHALL rewrite the pull request description to describe the branch as it now stands, with no log of the review, keeping the `Risk:` and `Checks:` lines in their formats.

#### Scenario: A review round applied fixes

- **WHEN** the review fix round has been pushed
- **THEN** the description describes the branch as it is now and holds no account of the review
- **AND** the `Risk:` line is still one line in its original format
- **AND** the `Checks:` line is still in its format, with its notes kept

### Requirement: A duplicate match shares a concrete detail

`/cla:lite-pr` SHALL count a search hit as a likely duplicate only when it shares a concrete detail with the change (a function name, error text or file path) and not only key words, and SHALL show a match to a present user to confirm.

#### Scenario: A hit sharing only key words

- **WHEN** a pull request matches the key words but shares no function name, error text or file path
- **THEN** it is not treated as a likely duplicate

### Requirement: A lite run reads its flags only around the description

`/cla:lite-pr` SHALL read `--merge` and `--unattended` only before or after the description it is given, so a flag name inside a description stays part of it, turns nothing on and is named in the run's first line.

#### Scenario: A flag after the description

- **WHEN** a user runs `/cla:lite-pr fix the typo in the header --merge`
- **THEN** the description is `fix the typo in the header` and the run merges its pull request if it ends clean and the user confirms

#### Scenario: A description that names a flag

- **WHEN** a user runs `/cla:lite-pr document the --merge flag in the readme`
- **THEN** the run merges nothing and its first line names `--merge` as kept as text
