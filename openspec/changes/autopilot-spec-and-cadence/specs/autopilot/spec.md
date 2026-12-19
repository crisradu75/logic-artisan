## ADDED Requirements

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

`/cla:autopilot` SHALL skip, with a one-line reason, a check that cannot plausibly catch more than it costs, and SHALL not repeat a review a sub-skill already did or a full test run already green on the same commit, without ever dropping the one review or the passing test gate a merge needs.

#### Scenario: A pull request a sub-skill reviewed

- **WHEN** the sub-skill that opened a pull request already reviewed it
- **THEN** the run does not review it again before merging

#### Scenario: A full run already green on the commit

- **WHEN** a full test run already passed on a commit in this run
- **THEN** the run does not run it again on that same commit

#### Scenario: A check a merge needs

- **WHEN** the review or the test gate a merge needs looks costly
- **THEN** it still runs, and the pull request does not merge without it
