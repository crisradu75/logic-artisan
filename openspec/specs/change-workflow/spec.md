# change-workflow Specification

## Purpose

**Serves:** maintainers who take one change from a description to an opened pull request.

What the plugin promises when one change goes from a description to a reviewed, tested, opened pull request, and the authoring rules its specs follow.

## Requirements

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

### Requirement: Resuming a partly done change

Running `/cla:spec-to-pr` again on a change it has partly done SHALL resume at the first phase not yet done, including for a change with no design.md.

#### Scenario: A change with no design.md

- **WHEN** a change's proposal, specs and tasks are written, it has no design.md, and nothing is implemented yet
- **THEN** the run resumes at implementation

#### Scenario: Tasks not written yet

- **WHEN** a change's tasks are not written
- **THEN** implementation does not start

### Requirement: The run's report

A `/cla:spec-to-pr` run SHALL end with a report of each phase's outcome and every open issue, naming the `gh pr merge` command for the user to run, with the pull request's link, only when `--merge` was not passed, every phase passed and no review finding is left open, and SHALL add the review Suggestions it did not fix to the repo-root `TODO.md`.

#### Scenario: A finding left open

- **WHEN** a run ends with a Critical review finding still open
- **THEN** the report says the pull request is not ready to merge and names no merge command

#### Scenario: Ready to merge from a cloud session

- **WHEN** a run without `--merge` in a cloud session ends with every phase passed and no finding open
- **THEN** the report gives the `gh pr merge` command and the pull request's link, and merges nothing

### Requirement: Reviewing a change before implementation

`/cla:review-change <change>` SHALL check an OpenSpec change's claims and its file and symbol references against the repo, grade each finding Critical, Important or Suggestion, and end with a READY, FIX FIRST or RETHINK verdict.

#### Scenario: A claim the code contradicts

- **WHEN** a change says it mirrors an existing function and the function does something else
- **THEN** the review reports where the claim is wrong and does not return READY while that finding is Critical or Important

### Requirement: Specs follow the repo's authoring rules

Skills that write or review an OpenSpec change SHALL apply the `rules:` block in the repo's `openspec/config.yaml`, which the plugin seeds from its shipped `rules:` block to keep specs to outcomes and interfaces in short requirements.

#### Scenario: A requirement describing internal steps

- **WHEN** a change adds a requirement that describes how a skill sequences its own steps
- **THEN** `/cla:review-change` reports it as a finding

#### Scenario: A repo edits its rules

- **WHEN** a repo changes a rule in its `openspec/config.yaml`
- **THEN** the next change authored by the plugin follows the changed rule

### Requirement: Each requirement names its proof

Each requirement a change adds or modifies SHALL be proven by a test carrying a `requirement: <spec> / <heading>` comment line, or by a tasks.md line `manual: <spec> / <heading>: <reason>`, and `/cla:review-change` SHALL report a requirement with neither as an Important finding.

#### Scenario: A requirement with no proof

- **WHEN** a change adds a requirement and its tasks name neither a test with the marker nor a `manual:` line
- **THEN** the review reports an Important finding naming the requirement

#### Scenario: A test task that names no marker

- **WHEN** a test task proves a requirement but does not name the marker its test will carry
- **THEN** the review reports a Suggestion, which does not block the verdict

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

### Requirement: A new branch is checked for collisions before it is made

Before a change's branch is made, the ship check's `preflight` SHALL exit 1 when a branch of that name exists locally, as a remote-tracking ref or on the remote, when a branch to be renamed is the default branch or the stacked parent or holds commits the branch it is cut from does not, or when a stacked parent has no upstream on the remote, and SHALL exit 2, never 0, when it cannot ask the remote.

#### Scenario: The branch is already on the remote

- **WHEN** `preflight` runs for `feature/x` and the remote already has a `feature/x` branch
- **THEN** it exits 1 and names the remote branch, and no branch is created

#### Scenario: The remote does not answer

- **WHEN** `preflight` runs and the remote cannot be reached
- **THEN** it exits 2, and the branch is not created on an unanswered question

#### Scenario: A stacked parent that was never pushed

- **WHEN** `preflight` runs with `--pr-base feature/parent` and that branch has no upstream
- **THEN** it exits 1 and names the missing upstream

### Requirement: A push is verified against the remote

After a push, the ship check's `pushed` SHALL exit 0 only when the checked-out branch is the one named, its head equals that branch's head on the remote, and its configured upstream is that branch on the remote, and SHALL print `push not verified` on its first line otherwise.

#### Scenario: The commit did not reach the remote

- **WHEN** `pushed` runs after a push that left the remote branch behind the local head
- **THEN** it exits 1 and its first line says `push not verified`

#### Scenario: The remote does not answer

- **WHEN** `pushed` runs and the remote cannot be reached
- **THEN** it exits 2 and its first line says `push not verified`

### Requirement: Measurement trailers are checked before a push

Before a push, the ship check's `trailers` SHALL exit 1 when the number of `Measured-by:` lines in the commit message differs from the number of `Measured-by` trailers git parses from it, and SHALL exit 0 when the two agree, including when both are zero.

#### Scenario: A blank line splits the trailer block

- **WHEN** a commit's two `Measured-by:` lines are separated from its attribution lines by a blank line
- **THEN** `trailers` exits 1

#### Scenario: A change with no measurement

- **WHEN** a commit message has no `Measured-by:` line
- **THEN** `trailers` exits 0

### Requirement: Task count alone does not buy the full review

`/cla:review-change` SHALL NOT give a change its multi-agent review for its number of tasks alone, unless the value of the proposal's `Budget:` line is exactly `protected`, whatever else the budget checker prints about that line, and its report SHALL say whether that line was read.

#### Scenario: Many tasks, no marker

- **WHEN** a change lists four files, touches one capability, makes few claims about existing code and has 30 tasks spread across the four files, and its proposal has no `Budget: protected` line
- **THEN** the review runs without dispatching reviewer agents, and its report says no marker was read

#### Scenario: The same change, marked protected

- **WHEN** the same change's proposal carries the line `Budget: protected`, in a repo whose config states a protected budget sentence or in one whose config states none
- **THEN** the review dispatches its three reviewers, and its report says the marker was read

#### Scenario: A Budget line the review cannot honour

- **WHEN** the proposal carries a `Budget:` line with any value other than `protected`
- **THEN** the review grades the change as unmarked and reports that line as an Important finding

### Requirement: One full gate on every run, naming its commit

When the repo's facts file has the line `Full gate: final-commit-only` and the run changes a file the tests build from, every `/cla:spec-to-pr` run SHALL run the full test gate once after archiving, whichever skill or prompt invoked it, and its report SHALL name the commit that run passed or failed on, or say that the gate did not run and why.

#### Scenario: Invoked by a chain

- **WHEN** `/cla:multi-pr` runs `/cla:spec-to-pr` on a change in a repo with that line
- **THEN** the full gate still runs after archiving, and the report names the commit it ran on and whether it passed, and for a failure the failing check and the first error

#### Scenario: Resumed after archiving

- **WHEN** a run that stopped after archiving, before or during its full gate, is resumed
- **THEN** the full gate runs before the report is written, or the report says the full gate did not run and why

#### Scenario: Nothing for the gate to test

- **WHEN** the run changes no file the tests build from, or the facts file names no test commands
- **THEN** no full gate runs after archiving, and the report says it was skipped and why, as a warning when source files changed

### Requirement: Base changes that overlap the pull request are merged in before review

After opening its pull request and before the first review round, when the pull request targets the repo's default branch, `/cla:spec-to-pr` SHALL fetch that branch and, only when a file changed there since the branch point is also changed by the pull request, SHALL merge that branch into the feature branch, run the tests for the touched area, and push, so the first review round reads the merged code.

#### Scenario: The base changed a file the pull request also changes

- **WHEN** a commit merged to the base after branching edits a file the pull request also edits
- **THEN** the base is merged into the feature branch, the touched area's tests run, and the first review round's diff is taken from the merged branch

#### Scenario: No overlap

- **WHEN** the base gained commits since branching but none touches a file the pull request changes
- **THEN** no merge is made, no commit is added, and the report says no overlapping base change was found

#### Scenario: Tests red after the merge

- **WHEN** the touched area's tests fail on the merged branch
- **THEN** the report names the failing test as a warning, no fix loop runs, and review still runs on the merged code

### Requirement: No base-drift merge lands without review

`/cla:spec-to-pr` SHALL check for and merge base changes only on a run whose first review round will run, and SHALL say in its report when the check was skipped because review was skipped.

#### Scenario: Review rounds set to zero

- **WHEN** the run is invoked with `--pr-rounds 0`
- **THEN** the base is neither fetched nor merged, and the report says base drift was not checked because review was skipped

#### Scenario: Review skipped by request

- **WHEN** the run is told to skip review
- **THEN** the base is neither fetched nor merged, and the report says base drift was not checked because review was skipped

#### Scenario: A stacked child

- **WHEN** the pull request targets a parent branch, not the default branch
- **THEN** nothing is fetched or merged, and the report says base drift was not checked: stacked child

### Requirement: The drift merge keeps history and stays on the run's own branch

The base-drift step SHALL only ever merge, never rebase, force-push or rewrite a commit; SHALL change no local or remote branch but the run's own feature branch; and on a conflict SHALL follow the plugin's conflict procedure, naming each side before resolving, with the report naming each conflicted file.

#### Scenario: A conflicting base change

- **WHEN** merging the base into the feature branch conflicts in one file
- **THEN** each side is named before the file is resolved, the resolution is committed as a merge, and the report names the file as a resolved conflict

#### Scenario: Another branch is left alone

- **WHEN** the drift step finishes, with or without a merge
- **THEN** every other local branch and every branch on the remote hold exactly the commits they held before, the feature branch's earlier commits are unchanged, and only the local copy of the remote base has moved, by the fetch

### Requirement: A base that could not be checked or merged is never reported as clean

When the base-drift step cannot fetch or compare the base, or its merge refuses to start or is aborted, `/cla:spec-to-pr` SHALL say in its report that base drift was not checked or not merged, and why, and continue to review, and SHALL never report the base as unchanged or merged on that run.

#### Scenario: The remote does not answer

- **WHEN** the fetch of the base fails
- **THEN** no merge is made, the run goes on to review, and the report says base drift was not checked and why

#### Scenario: The merge is made but not pushed

- **WHEN** the merge is made but the push fails or cannot be verified
- **THEN** the report says the base was merged locally, not pushed, and never that it was merged

#### Scenario: The merge cannot complete

- **WHEN** an overlap is found but the merge refuses to start, because an untracked file would be overwritten, or a hook rejects the merge commit
- **THEN** any half-made merge is undone, the feature branch keeps its earlier head, review runs on it, and the report says the overlapping base change was found but not merged, and why

### Requirement: Merged-in base commits are not counted as review rounds

When `/cla:spec-to-pr` resumes a change whose pull request targets the repo's default branch, its count of applied review rounds SHALL include only the feature branch's own review-fix commits, never commits a base-drift merge brought in, even when the local copy of the base branch is out of date.

#### Scenario: A base commit with a review-round subject

- **WHEN** a drift merge brought in a base commit whose subject is `fix: review round 1`, the local base branch predates it, and the feature branch has no review-fix commit of its own
- **THEN** the resumed run counts no review round applied and runs the first review round

#### Scenario: The branch's own round still counts

- **WHEN** the feature branch carries its own `fix: review round 1` commit and the local base branch is out of date
- **THEN** the resumed run counts one review round applied

### Requirement: A large change's build is never left half-done by one helper running out of context

When a change's tasks list has more than 40 subtasks, `/cla:spec-to-pr` SHALL end its build with every task done, or with a report naming each task still undone, and SHALL never leave the build half-finished because one helper ran out of context.

#### Scenario: A 60-subtask change in five groups

- **WHEN** a change has 60 subtasks under five numbered groups
- **THEN** the build is done in parts no single helper must hold at once, and the run ends with every task ticked or its report naming each unticked task

#### Scenario: Resumed partway through

- **WHEN** a run stopped partway through the build and is resumed
- **THEN** the build continues from the first unticked task, and no ticked task is redone

#### Scenario: A flat tasks list

- **WHEN** a change has 50 subtasks and its tasks list has no numbered groups
- **THEN** it is built as one part, and the run still ends with every task ticked or its report naming each unticked task

### Requirement: A protected change records its rejected alternatives

`/cla:spec-to-pr` SHALL ask that a change touching a protected area list its rejected alternatives in its design document, one line each, where `none considered` is a valid entry.

#### Scenario: A change touching a protected area

- **WHEN** the change touches a protected area
- **THEN** its design lists the rejected alternatives, one line each, or says `none considered`

### Requirement: A build that departs from the spec updates the spec

When the build departs from a requirement on purpose, `/cla:spec-to-pr` SHALL edit the change's delta spec in the same commit and re-run strict validation of the change.

#### Scenario: The build changes course

- **WHEN** the implementation departs from a requirement on purpose
- **THEN** the delta spec is edited in the same commit and the change is validated again

### Requirement: The pull request body is current after the review rounds

After the review fix rounds, `/cla:spec-to-pr` SHALL check that the pull request body still describes the branch and that its `Risk:` and `Checks:` clauses are current, updating only those clauses of the one-liner and keeping the rest of it, including any stacked-on and closing parts, as written, with no log of the review.

#### Scenario: A fix round changed the risk level

- **WHEN** a review fix round changed the risk level or the checks that ran
- **THEN** the `Risk:` and `Checks:` clauses say so and the rest of the body is unchanged

### Requirement: A helper that builds or fixes edits only its own files

A helper agent a workflow dispatches to build or fix SHALL change only the files its brief names as its own, and SHALL NOT revert, restore, reset, stash, switch or check out any file or branch, or commit or push unless its brief grants it.

#### Scenario: Another file holds uncommitted work

- **WHEN** a dispatched implement or fix helper finishes while a file outside its named files holds uncommitted edits
- **THEN** that file's uncommitted edits are unchanged

#### Scenario: The helper wants to undo its own edit

- **WHEN** a dispatched build or fix helper decides an edit it made was wrong
- **THEN** it edits the file back without restoring it from git, and the file's other uncommitted content survives

### Requirement: A helper that only reads changes nothing

A helper agent a workflow dispatches to review, gather facts or analyse SHALL change no file and no repository state.

#### Scenario: A fact-gathering helper

- **WHEN** a workflow dispatches a helper to check claims about the code
- **THEN** the working tree, the index and the current branch are the same after it returns as before

### Requirement: Flags are read only around the description

`/cla:spec-to-pr` SHALL read its flags only before or after the change name or description it is given, so a flag name inside a description stays part of the description, turns nothing on and is named in the run's first line, while a flag at the very start or end of the text counts as a flag.

#### Scenario: A description that names a flag

- **WHEN** a user runs `/cla:spec-to-pr add a --dry-run option to the export`
- **THEN** the description keeps `--dry-run`, the run is not a dry run, and its first line names `--dry-run` as kept as text

#### Scenario: A description ending in a flag name

- **WHEN** a user runs `/cla:spec-to-pr add a --dry-run`
- **THEN** `--dry-run` is read as a flag and the run is a dry run

#### Scenario: Flags after a change name

- **WHEN** a calling skill runs `/cla:spec-to-pr` with a change name followed by `--unattended --pr-rounds 1`
- **THEN** both flags take effect and the change name is read without them

### Requirement: A cause found by a test escalation reaches what ships

When a test-phase escalation to `/cla:diagnose` confirms a cause, `/cla:spec-to-pr` SHALL state that cause in the pull request body and `/cla:lite-pr` SHALL state it in the commit message, so the cause is readable after the session ends.

#### Scenario: A confirmed cause in a spec-to-pr run

- **WHEN** a `/cla:spec-to-pr` run's test escalation reports a confirmed cause
- **THEN** the opened pull request's body states that cause

### Requirement: A resume stops when GitHub cannot be checked

When `/cla:spec-to-pr` resumes a change and GitHub gives no clear answer about its pull request, the resume check SHALL exit with its could-not-run code, give the reason and print no phase state, and the run SHALL stop with that reason and start no phase.

#### Scenario: GitHub refuses or does not answer

- **WHEN** a change has an open pull request and GitHub answers the resume check with an error, such as a 403 or a 404, or `gh` is missing or passes its time limit
- **THEN** the run stops, says GitHub could not be checked and why, and opens no second pull request

#### Scenario: GitHub answers that there is none

- **WHEN** GitHub answers and the change's branch has no pull request
- **THEN** the check reports no open pull request and the run resumes at the first phase not yet done

#### Scenario: A checkout with no remote

- **WHEN** the checkout has no git remote
- **THEN** the check reports no open pull request and the run resumes

### Requirement: A resume finds only its own branch's pull request

The resume check SHALL report only a pull request whose head is the change's own branch in the repository that branch was pushed to, a fork included, and SHALL report the open one when that branch has had several.

#### Scenario: Other pull requests are open

- **WHEN** the change's branch has no pull request and other branches have open ones
- **THEN** the check reports no open pull request

#### Scenario: An answer for another branch

- **WHEN** GitHub's answer holds a pull request whose head is a different branch
- **THEN** the check treats GitHub as not checked and the run stops

#### Scenario: An earlier pull request was closed

- **WHEN** the branch has a closed pull request and a newer open one
- **THEN** the check reports the open one and its link

### Requirement: The test gate is skipped only for a change that is clearly docs

`/cla:lite-pr` and `/cla:spec-to-pr` SHALL decide whether a change skips the test gate by the same rule: every changed path is sent to the gate unless it is clearly docs, and a docs file that the gate checks or that the product loads is not clearly docs.

#### Scenario: A Markdown-only change the gate reads

- **WHEN** a change on either path edits only a Markdown file that a gate command or the test tree names, or one under a source folder
- **THEN** the test gate runs

#### Scenario: A file of an unknown kind

- **WHEN** a change edits a file whose suffix neither skill lists anywhere
- **THEN** the test gate runs

#### Scenario: A docs-only change nothing checks

- **WHEN** a change edits only docs files that no gate command, config or test names or selects and that the product does not load
- **THEN** the test gate is skipped and the report says the change is docs-only

### Requirement: A resume that cannot find the repository reports nothing about the change

When `/cla:spec-to-pr` checks how far a change has got and git cannot name the repository it runs in, the check SHALL stop with git's reason and report nothing about the change, rather than read the working directory as the repository.

#### Scenario: Run outside a repository

- **WHEN** the resume check runs in a folder git does not recognise as a repository
- **THEN** it exits with its could-not-run code, says git could not find the repository, and prints no phase state

### Requirement: Unproven requirements are reported without blocking the run

In a repo with OpenSpec specs, `/cla:lite-pr` SHALL run the spec proof checker once its tests and spec edits are written and again after its review fixes, and `/cla:spec-to-pr` SHALL also run it after each review fix commit, each reporting the problems found without stopping the run or blocking any merge but its own `--merge`.

#### Scenario: A lite-pr requirement left unproven

- **WHEN** a `/cla:lite-pr` change edits a requirement and the checker still reports it unproven
- **THEN** the pull request's checks line names the problem count and the pull request is still opened

#### Scenario: A review fix that leaves a requirement unproven

- **WHEN** a `/cla:spec-to-pr` review fix commit leaves a changed requirement with no proof
- **THEN** the run's report lists the checker's problem as an issue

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
