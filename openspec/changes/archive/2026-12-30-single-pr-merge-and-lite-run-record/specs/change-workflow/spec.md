## ADDED Requirements

### Requirement: A single run merges only when asked

`/cla:lite-pr` and `/cla:spec-to-pr` SHALL leave their pull request open unless the user passed `--merge`, and with it SHALL, after the last phase, squash-merge only the pull request the run opened, into the repo's default branch, then delete its branch on GitHub, in place of naming a merge command.

#### Scenario: No flag

- **WHEN** a run without `--merge` ends with every phase passed
- **THEN** its pull request is open and nothing was merged

#### Scenario: A clean run with the flag

- **WHEN** a run with `--merge` ends clean, passes every check and the user confirms the merge
- **THEN** the pull request is merged and its branch on GitHub is deleted

### Requirement: A single merge needs a clean and checked run

A run with `--merge` SHALL leave the pull request open and say why when a phase warned or failed, a blocking finding is open or deferred, a rejected remedy is open, the full test gate did not pass on the pull request's current head, that head is not the commit the run last pushed, the pull request is a stacked child, its spec proof check fails in a repo with OpenSpec, or any of these could not be checked.

#### Scenario: Someone pushed meanwhile

- **WHEN** another person pushes to the branch after the run's last push
- **THEN** nothing is merged and the report says the head moved

#### Scenario: GitHub cannot be read

- **WHEN** GitHub does not answer the check of the pull request's state
- **THEN** nothing is merged and the report says the check could not run

#### Scenario: A review from an earlier session

- **WHEN** a resumed run finds its pull request review was done in an earlier session
- **THEN** nothing is merged, because that review's open findings are unknown

### Requirement: The user confirms a single merge

A run with `--merge` SHALL leave the guard's merge prompt for the user to answer, never pre-answering or avoiding it, and `--merge` given together with `--unattended` SHALL end the run before any phase with a line starting `Stopped: flags`.

#### Scenario: The user declines

- **WHEN** the user declines the merge prompt
- **THEN** the pull request stays open and the run does not ask again

#### Scenario: Both flags

- **WHEN** a run is given `--merge` and `--unattended`
- **THEN** it stops before planning or proposing anything and names the conflict

#### Scenario: The prompt is switched off

- **WHEN** `ALLOW_PR_MERGE` is already set in the session's environment
- **THEN** nothing is merged and the report says the variable is set

### Requirement: A single merge is reported only once confirmed

A run with `--merge` SHALL report its pull request as merged only when GitHub shows it merged into the default branch at the checked head, and otherwise SHALL say that it was not merged, not confirmed, or merged but not as the run checked it, with the reason and the link.

#### Scenario: A merge queue takes it

- **WHEN** the branch needs a merge queue and the pull request only joined it
- **THEN** the report says it is not merged yet and will merge later on its own

#### Scenario: It merged at another head

- **WHEN** GitHub shows the pull request merged at a head the run did not check
- **THEN** the report says it merged, but not as the run checked it, and never that it was not merged

## MODIFIED Requirements

### Requirement: Options for one change's run

`/cla:spec-to-pr` SHALL accept `--review-rounds N`, `--test-rounds N` and `--pr-rounds N` to cap the review before implementation, the test-fix rounds and the pull request review rounds, `--skip-review` to skip the pull request review, `--gate-on-push` or `--interactive` to pause before pushing, `--pr-base <branch>` to build on and target another branch, `--narrow` for narrower permissions, `--dry-run` to write nothing, `--merge` to merge, and `--unattended` to never wait for an answer.

#### Scenario: Skipping the pull request review

- **WHEN** a user runs `/cla:spec-to-pr` with `--pr-rounds 0`
- **THEN** no review round runs on the opened pull request

#### Scenario: A dry run

- **WHEN** a user runs `/cla:spec-to-pr` with `--dry-run`
- **THEN** every check runs and no commit, push, pull request or file edit is made

#### Scenario: An unattended run that would pause before pushing

- **WHEN** `/cla:spec-to-pr` is run with both `--unattended` and `--gate-on-push`
- **THEN** it stops before proposing anything and reports the conflicting flags

### Requirement: The run's report

A `/cla:spec-to-pr` run SHALL end with a report of each phase's outcome and every open issue, naming the `gh pr merge` command for the user to run, with the pull request's link, only when `--merge` was not passed, every phase passed and no review finding is left open, and SHALL add the review Suggestions it did not fix to the repo-root `TODO.md`.

#### Scenario: A finding left open

- **WHEN** a run ends with a Critical review finding still open
- **THEN** the report says the pull request is not ready to merge and names no merge command

#### Scenario: Ready to merge from a cloud session

- **WHEN** a run without `--merge` in a cloud session ends with every phase passed and no finding open
- **THEN** the report gives the `gh pr merge` command and the pull request's link, and merges nothing

### Requirement: A change becomes a risk-reviewed pull request

`/cla:spec-to-pr` SHALL take a description, an existing change name, or nothing (using the conversation) and carry it through its OpenSpec proposal, a review before implementation, implementation, tests, an opened pull request whose body states its risk, reason and reviewers, review fixes sized to that risk, a second review only after a fix that touches a protected area unless `--pr-rounds` is 1, and archiving its specs on the same pull request, merging only with `--merge` and never deploying.

#### Scenario: From a description

- **WHEN** a user runs `/cla:spec-to-pr` with a description of a change
- **THEN** a pull request is opened holding the change's code, tests and updated live specs
- **AND** its body states the risk level, the reason and the reviewers chosen
- **AND** without `--merge` it is left open for the user to merge

#### Scenario: The first review applied no fix touching a protected area

- **WHEN** the first review round applies fixes and none of them touches a protected area
- **THEN** no second round runs and the run ends

#### Scenario: The first review applied a fix touching a protected area

- **WHEN** the first review round applies a fix that touches a protected area, and `--pr-rounds` allows a second round
- **THEN** a second round reviews those fixes before the run ends

### Requirement: Unproven requirements are reported without blocking the run

In a repo with OpenSpec specs, `/cla:lite-pr` SHALL run the spec proof checker once its tests and spec edits are written and again after its review fixes, and `/cla:spec-to-pr` SHALL also run it after each review fix commit, each reporting the problems found without stopping the run or blocking any merge but its own `--merge`.

#### Scenario: A lite-pr requirement left unproven

- **WHEN** a `/cla:lite-pr` change edits a requirement and the checker still reports it unproven
- **THEN** the pull request's checks line names the problem count and the pull request is still opened

#### Scenario: A review fix that leaves a requirement unproven

- **WHEN** a `/cla:spec-to-pr` review fix commit leaves a changed requirement with no proof
- **THEN** the run's report lists the checker's problem as an issue
