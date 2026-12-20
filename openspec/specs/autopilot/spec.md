# autopilot Specification

## Purpose

**Serves:** maintainers who hand a whole plan to `/cla:autopilot` and leave it to run.

What the plugin promises when `/cla:autopilot` takes a scope to done and merges pull requests with nobody watching.

## Requirements

### Requirement: Every foreseeable question is asked before any work

`/cla:autopilot` SHALL ask, in one opening message before any item starts, every question it can foresee: the plan with each item's route and dependencies, each clarification or unconfirmed assumption with a recommended option, each permission or tool the run needs, and a yes or no for each irreversible or costly step other than a release or deploy; after that message it SHALL stop only when going on could destroy or corrupt work.

#### Scenario: A plan that leaves a design choice open

- **WHEN** a user runs `/cla:autopilot` on a plan whose items leave a design choice open
- **THEN** the choice is asked, with a recommended option, in the opening message before any item starts

#### Scenario: A question that comes up mid-run

- **WHEN** an item raises a question after the opening message and going on cannot destroy or corrupt work
- **THEN** the run does not stop for it and the question is listed in the end report

### Requirement: Merging needs a yes for this run

`/cla:autopilot` SHALL merge pull requests only after the user says yes to merging at the opening gate of that run, a yes that covers that run only, and SHALL show the opening gate even when the invocation asks for no questions.

#### Scenario: An invocation that says not to ask

- **WHEN** a user starts `/cla:autopilot` saying not to ask anything
- **THEN** the opening gate still runs and asks for the merge yes before any item starts

### Requirement: A choice nobody covered is settled without stopping

`/cla:autopilot` SHALL settle a reversible choice the opening gate did not cover with its recommended option and record it, and SHALL skip, with the items that depend on it, any irreversible or costly step the user did not approve at the opening gate, asking about it at the end.

#### Scenario: A reversible choice

- **WHEN** an item meets a reversible choice nobody covered
- **THEN** the recommended option is taken and the end report lists it as a decision taken without asking

#### Scenario: An unapproved irreversible step

- **WHEN** an item needs a step that deletes data, spends money or force-pushes, and the opening gate did not approve that exact step
- **THEN** the item and its dependents are skipped and the step is asked about in the end report

### Requirement: Each item takes the route its risk calls for

`/cla:autopilot` SHALL send an item that touches a protected area or behaviour shipped to other repos through `/cla:spec-to-pr`, a trivial edit such as a typo, a doc line or a version string through a direct edit on a branch and pull request, its own or that of a related item that has not run yet, and every other item through `/cla:lite-pr`, unless the user states a route.

#### Scenario: A change to a protected area

- **WHEN** an item changes a protected area of the repo
- **THEN** it runs through `/cla:spec-to-pr`

#### Scenario: A typo

- **WHEN** an item only fixes a typo
- **THEN** it is made on a branch and opened as a pull request, never pushed straight to the default branch

#### Scenario: A route the user states

- **WHEN** the user names a route for an item
- **THEN** that route is used whatever the item touches

### Requirement: A pull request with an open blocking finding or an unfinished review is never merged

`/cla:autopilot` SHALL leave open, with its reason, every pull request whose review left a blocking finding unfixed, or which a reviewer that it or a sub-skill dispatched did not review, and SHALL review once before merging any pull request that no sub-skill reviewed.

#### Scenario: A blocking finding still open after the fix rounds

- **WHEN** a pull request's review leaves a blocking finding that its fix rounds did not fix
- **THEN** the pull request stays open with the finding as its reason

#### Scenario: A reviewer that did not review

- **WHEN** a dispatched reviewer still returns without reviewing the diff after its retry, or does not return
- **THEN** the pull request counts as unreviewed and stays open

#### Scenario: A direct edit

- **WHEN** a trivial edit's pull request was opened by `/cla:autopilot` itself
- **THEN** it gets one review pass before it can merge

### Requirement: A pull request that changes source merges only on a passing test gate

`/cla:autopilot` SHALL never merge a pull request that changes source unless the test gate its diff calls for passed on the exact commit being merged with no uncommitted changes; a gate that is red, or that could not run because the repo names no test command, is not a pass.

#### Scenario: A red gate

- **WHEN** the test gate fails on a pull request's head
- **THEN** the pull request is not merged

#### Scenario: No test command for a source change

- **WHEN** a pull request changes source and the repo names no test command
- **THEN** it is left open as having no test gate, never merged as if it passed

#### Scenario: A protected area

- **WHEN** a pull request changes source in a protected area and the repo names its test commands
- **THEN** its gate is a full test run, not only the tests that read the changed files

### Requirement: A moved head is never merged

`/cla:autopilot` SHALL merge a pull request only at the head commit its review and test gate covered, and SHALL leave open, with its reason, one whose head has moved since then or cannot be checked against that commit.

#### Scenario: A commit pushed after review

- **WHEN** someone pushes to a pull request's branch after its review and test gate
- **THEN** the pull request is left open as moved since review and is not merged

### Requirement: Dependents of an unmerged item are skipped

`/cla:autopilot` SHALL skip every item that depends on an item that did not merge, and every later item once an unmerged pull request changes shared environment state such as a migration, shared seed data or a provisioning step, or its changes could not be checked, and SHALL still run the items that need neither.

#### Scenario: A failed item

- **WHEN** one item's pull request is not merged
- **THEN** the items that depend on it are skipped with a reason and the independent items still run

#### Scenario: An unmerged migration the plan did not mention

- **WHEN** a pull request left open adds a migration though the plan said it moved no shared state
- **THEN** every later item is skipped

### Requirement: The run never releases or deploys

`/cla:autopilot` SHALL never release or deploy, even when the user approved it at the opening gate, and SHALL list each release or deploy the scope names as not done in its end report.

#### Scenario: A scope that ends with a release

- **WHEN** the scope's last step is publishing a release
- **THEN** the opening gate says the release is excluded from the run, and the end report lists it as not done instead of reporting plain done

#### Scenario: A deploy approved at the gate

- **WHEN** the user says yes to a deploy at the opening gate
- **THEN** the run still does not deploy and lists the deploy for the user

### Requirement: A stopped run resumes from its run notes

`/cla:autopilot` SHALL keep local run notes as it goes and, when started again on an unfinished scope, SHALL show the recorded answers and confirm them once, continue at the first unfinished item, and leave open every pull request whose head it cannot match to a recorded head.

#### Scenario: A run resumed in a new session

- **WHEN** a stopped run is started again in a new session with its notes present
- **THEN** its recorded answers are confirmed once and work continues at the first unfinished item, without redoing merged ones

#### Scenario: Commits pushed while the run was stopped

- **WHEN** a pull request's head differs from the head its notes recorded
- **THEN** the pull request is left open as moved since review

#### Scenario: Lost run notes

- **WHEN** the notes file is lost and open pull requests from the run are found on the host
- **THEN** they are left open, because no recorded head shows what was reviewed

### Requirement: The run cleans up only what it created

`/cla:autopilot` SHALL remove at the end only the worktrees and branches it created whose pull requests merged, and SHALL leave those of open pull requests and everything it did not create.

#### Scenario: One merged and one open pull request

- **WHEN** a run ends with one of its pull requests merged and another left open
- **THEN** only the merged one's worktree and branch are removed, and branches the run did not create are untouched

### Requirement: The end report says what is done and what is not

`/cla:autopilot` SHALL end with a report that first says done or not done, then lists each item as merged with its pull request or not merged with why, the result of a final full test run on the updated default branch, every decision taken without asking, deferred findings, left-over branches, and the open questions with irreversible steps first.

#### Scenario: A red final run

- **WHEN** the final full test run stays red after its follow-up fix
- **THEN** the report opens by saying the run is not done

#### Scenario: No test command

- **WHEN** the repo names no test command
- **THEN** the report says no final run happened, never that it passed

### Requirement: A pull request that changes no source is not held back by the test gate

`/cla:autopilot` SHALL merge a pull request that changes no source file, such as one that changes only documentation, once its review is clean and every other merge check passes, recording that its test gate was skipped because it changes no source, and SHALL treat as changing source a pull request whose changed files it cannot read, reads as none, or read after failing to fetch the default branch, or that changes a documentation file its gate setup names or a gate tool checks.

#### Scenario: A docs-only pull request with a clean review

- **WHEN** a pull request changes only documentation, its review is clean and its other merge checks pass
- **THEN** it is merged, and the end report shows its test gate as skipped for changing no source

#### Scenario: A change list that cannot be read

- **WHEN** the run cannot read which files a pull request changes, or reads none
- **THEN** the pull request is treated as changing source, so it merges only on a passing test gate

#### Scenario: A docs-only pull request with an open blocking finding

- **WHEN** a pull request changes only documentation and its review left a blocking finding unfixed
- **THEN** it stays open, because a skipped test gate does not stand in for a clean review

### Requirement: A pull request that conflicts with the base is left open, not rebased

`/cla:autopilot` SHALL leave open a pull request that conflicts with the default branch when its merge is checked, with the conflict as the reason in its row, SHALL NOT rebase it or resolve the conflict with a merge commit, and SHALL skip the items that depend on it.

#### Scenario: A conflicting pull request

- **WHEN** a pull request conflicts with the default branch when its merge is checked
- **THEN** it stays open with the conflict as its reason, and its branch is neither rebased nor given a merge commit

#### Scenario: An item that depends on a conflicting pull request

- **WHEN** a later item depends on a pull request left open because it conflicts
- **THEN** that item is skipped with a reason

### Requirement: A pull request read after a failed fetch gets the full test run

`/cla:autopilot` SHALL run the full test suite as the merge gate of a pull request whenever it could not fetch the default branch before reading which files the pull request changes, rather than only the tests that read those files or none, and SHALL leave the pull request open when the repo names no test command.

#### Scenario: A failed fetch with targeted tests available

- **WHEN** the default branch cannot be fetched and the changed files read against the older copy of it have tests that read them
- **THEN** the full test suite runs as the gate, not only those tests

#### Scenario: A failed fetch with a docs-only list

- **WHEN** the default branch cannot be fetched and the changed files read against the older copy of it are all documentation
- **THEN** the pull request is treated as changing source and merges only if the full test suite passes

#### Scenario: A failed fetch in a repo with no test command

- **WHEN** the default branch cannot be fetched and the repo names no test command
- **THEN** the pull request is left open as having no test gate, never merged as if it passed

### Requirement: A pull request queued to merge later does not count as merged

`/cla:autopilot` SHALL count a pull request as merged only once the host shows it merged, and SHALL treat one the host only queued, or set to merge on its own later, as not merged, saying in the end report that it will merge on its own.

#### Scenario: A merge that only joins a queue

- **WHEN** the host accepts the merge but only adds the pull request to a merge queue
- **THEN** the item counts as not merged, the items that depend on it are skipped, and the end report says it will merge on its own

### Requirement: Nothing unrelated is added to a reviewed branch

`/cla:autopilot` SHALL add no unrelated change to a branch once that branch has been reviewed, so a trivial edit rides only with a related item that has not run yet.

#### Scenario: A trivial edit after the related item was reviewed

- **WHEN** a trivial edit comes up after the related item's branch has been reviewed
- **THEN** it goes on a branch and pull request of its own, not onto the reviewed branch

### Requirement: The run does not start while its notes could be committed

`/cla:autopilot` SHALL stop before asking anything, and tell the user to run `/cla:cla-setup` first, when the repo does not ignore its run notes file.

#### Scenario: Run notes the repo would track

- **WHEN** a user starts `/cla:autopilot` in a repo that does not ignore its run notes
- **THEN** the run stops before the opening gate and names `/cla:cla-setup` as the next step

### Requirement: A sub-skill that stops fails its item

`/cla:autopilot` SHALL mark an item failed, with the sub-skill's stop as the reason, and leave its pull request unmerged, whenever the sub-skill doing that item stops where an attended run would have asked.

#### Scenario: A test that was already failing

- **WHEN** the sub-skill doing an item stops on a test that was failing before its change
- **THEN** the item is failed with that stop as its reason and its pull request is not merged

#### Scenario: A spec that fails validation at archive time

- **WHEN** the sub-skill doing an item stops because its spec still fails validation when it is archived
- **THEN** the item is failed with that stop as its reason and its pull request is not merged

### Requirement: A run that reports no pull request fails its item

`/cla:autopilot` SHALL mark an item failed with no pull request opened when its run ends with neither a pull request nor a stop, after asking the host whether a pull request exists for the run's branch, and SHALL leave any pull request found that way unmerged with its reason.

#### Scenario: A failed push

- **WHEN** an item's run ends without a pull request and without saying it stopped, and the host has none for its branch
- **THEN** the item is failed with no pull request opened, and the items that depend on it are skipped

#### Scenario: A pull request missing from the report

- **WHEN** an item's run reports no pull request, but the host has one for its branch
- **THEN** that pull request is recorded and left open, and the items that depend on it are skipped

### Requirement: A merge the host refuses stops merging for the session

`/cla:autopilot` SHALL, when the host refuses to run a merge command, leave that pull request and every later one in the same session unmerged with the refusal as the reason, try no other way to merge, and try merging again in a new session.

#### Scenario: A refused merge

- **WHEN** the host refuses to run the merge command for one item
- **THEN** that item and every later merge in the session are left open with the refusal named

#### Scenario: A resumed run after a refusal

- **WHEN** a run stopped by a refused merge is resumed in a new session
- **THEN** the new session tries merging again

### Requirement: Progress is reported at least once an hour

`/cla:autopilot` SHALL, at least once an hour while the run lasts, report what is done, what is in progress and what is left, with an approximate percent complete and an estimate of the wall-clock time remaining, and SHALL leave no report timer running once the run ends.

#### Scenario: A run that lasts several hours

- **WHEN** a run is still working an hour after its last progress report
- **THEN** it reports what is done, in progress and left, with a percent complete and the time left

#### Scenario: A run that ends

- **WHEN** the run ends
- **THEN** no progress timer is left to wake the session

### Requirement: Checks are neither repeated nor oversized

`/cla:autopilot` SHALL skip, with a one-line reason, an extra check that cannot plausibly catch more than it costs, and SHALL not repeat a review a sub-skill already did or a full test run already green on the same commit, without ever dropping a check a merge needs.

#### Scenario: A pull request a sub-skill reviewed

- **WHEN** the sub-skill that opened a pull request already reviewed it
- **THEN** the run does not review it again before merging

#### Scenario: A full run already green on the commit

- **WHEN** a full test run already passed on a commit in this run
- **THEN** the run does not run it again on that same commit

#### Scenario: A check a merge needs

- **WHEN** the review or the test gate a merge needs looks costly
- **THEN** it still runs, and the pull request does not merge without it
