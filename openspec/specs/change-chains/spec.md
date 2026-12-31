# change-chains Specification

## Purpose

**Serves:** maintainers who run a batch of changes from one decisions doc.

What the plugin promises when a batch of changes from one decisions doc is proposed, run and merged without a person in the loop.

## Requirements

### Requirement: Proposing a batch of changes

`/cla:multi-spec [decisions-file]` SHALL turn a decisions file, by default the newest under `cla.io/decisions/`, into a batch of OpenSpec change proposals, one for each change that touches a protected area or behaviour shipped to other repos, committed one change at a time, reviewed together and opened as one pull request, without implementing them. When no change touches a protected area or shipped behaviour, no pull request opens.

#### Scenario: A decisions file with three decisions

- **WHEN** a user runs `/cla:multi-spec` on a decisions file describing three changes that each touch a protected area or behaviour shipped to other repos
- **THEN** one pull request opens holding three reviewed change proposals and no implementation

#### Scenario: A change that touches no protected area

- **WHEN** a user runs `/cla:multi-spec` on a decisions file where a change touches no protected area and no behaviour shipped to other repos
- **THEN** no proposal is written for it, and the report lists it as a `lite-pr` item with its scope, its decision ids and a one-line reason, and no pull request opens when every change is such a one

### Requirement: Running a batch of OpenSpec changes in dependency order

`/cla:multi-pr [change ...]` SHALL run each named change, or every open change when none is named, through `/cla:spec-to-pr` in dependency order, fixing every blocking finding (`_shared/references/blocking-findings.md`) before a change counts as done and recording unfixed Suggestions and non-blocking findings in `TODO.md` unless the user chose to fix them too.

#### Scenario: A change with only Suggestions left

- **WHEN** a change's review leaves only Suggestions and the user did not choose to fix them
- **THEN** the change counts as done and its Suggestions are recorded in `TODO.md`

#### Scenario: A change that depends on another

- **WHEN** one change in the batch depends on another
- **THEN** the change it depends on runs first

#### Scenario: Resuming before a change's findings were fixed

- **WHEN** a resumed chain cannot show that a change's blocking findings were fixed, and a later change needs it merged
- **THEN** it is not merged and no later change starts

### Requirement: A failed OpenSpec change stops the chain

`/cla:multi-pr` SHALL stop before any later change when a change fails to open or archive its pull request or leaves the live specs failing validation, and SHALL report each change in the batch as shipped, halted with its reason, or never attempted.

#### Scenario: A pull request that never opens

- **WHEN** a change in a `/cla:multi-pr` chain fails to open its pull request
- **THEN** no later change starts
- **AND** the report names each change in the batch as shipped, halted with its reason, or never attempted

### Requirement: Shared environment state merges first

A change that migrates a shared environment, seeds shared data or provisions shared infrastructure SHALL be merged before the next change in its chain starts, even when nothing depends on its code, and when it cannot be merged every later change SHALL be skipped.

#### Scenario: A migration with no code dependents

- **WHEN** a chain holds a change that applies a database migration and nothing depends on its code
- **THEN** it is merged before the next change starts

### Requirement: A later change is held to what an earlier one owes it

When an earlier change in a `/cla:multi-pr` chain adds a field or behaviour for a later change, the later change's review SHALL report each such obligation the later change ignores, the later change SHALL not count as ready while one is ignored, and a resumed chain that cannot read those obligations SHALL stop before starting the later change.

#### Scenario: A field the later change ignores

- **WHEN** a later change's artifacts never mention a field an earlier change added for it
- **THEN** its review reports the ignored obligation and the change is not ready

#### Scenario: Resuming without the run notes

- **WHEN** a chain is resumed where its run notes are missing and a change still to run comes after another change in the chain
- **THEN** the chain stops before that change and says how to go on

### Requirement: A later change's code references are rechecked after earlier merges

Before a later change in a `/cla:multi-pr` chain runs, the chain SHALL recheck each file-and-line reference in its tasks and design against the tree the earlier merges produced, SHALL correct each reference whose lines only moved, and SHALL hand each reference whose lines are gone or now ambiguous to that change's review to answer.

#### Scenario: Cited lines that moved

- **WHEN** an earlier merge moved the lines a later change cites
- **THEN** the later change's references point at the new lines before its review starts

#### Scenario: Cited lines that were removed

- **WHEN** an earlier merge removed the lines a later change cites
- **THEN** the later change's review must answer for that reference and does not count it as fixed while it still points at nothing

### Requirement: An unattended chain keeps running

A chain confirmed at its start SHALL keep running without the user until every change is done, skipped or stopped with a reported reason, asking the user only about a blocker it cannot resolve itself.

#### Scenario: Between two changes

- **WHEN** one change finishes and another is still to run
- **THEN** the chain starts the next change without waiting for the user

### Requirement: A chain checks a pull request's head before it merges it

Before a chain merges a pull request, the chain check's `before-merge` SHALL exit 1 with the reason the chain records when the run notes hold no head for it, it is not on the branch the run recorded or comes from a fork, it targets another base, it is not open, its head or the remote branch differs from the recorded head, or the checkout is on another commit or has uncommitted changes, and SHALL exit 2, never 0, when it cannot ask the host or the remote.

#### Scenario: Commits pushed after the head was recorded

- **WHEN** the remote branch holds a commit the run notes did not record as the head
- **THEN** `before-merge` exits 1 with `head moved` and the pull request is not merged

#### Scenario: A pull request the chain did not open

- **WHEN** the run notes name a pull request whose branch is not the one the run recorded
- **THEN** `before-merge` exits 1 with `not opened by this chain`

#### Scenario: The host cannot be asked

- **WHEN** `gh` is missing or fails
- **THEN** `before-merge` exits 2 and the pull request is not merged

### Requirement: A chain counts a merge only when the host reports it merged

After a chain's merge command, the chain check's `after-merge` SHALL exit 0 and name the merge commit only when the host reports the pull request merged into the base at the recorded head, SHALL exit 1 with `queued: merges later outside this run` when an automatic merge is pending or it joined a merge queue, and with another reason in every other case it could check, and SHALL exit 2 when it could not check or the host names no merge commit.

#### Scenario: Auto-merge turned on instead of a merge

- **WHEN** the merge command exits 0 but the pull request is still open with auto-merge pending
- **THEN** `after-merge` exits 1 with `queued: merges later outside this run` and the item does not count as merged

#### Scenario: Someone else merged other commits

- **WHEN** the pull request is merged but at a head other than the one the run notes recorded
- **THEN** `after-merge` exits 1 with `merged at a head this run did not check` and the item does not count as merged

#### Scenario: The pull request joined a merge queue

- **WHEN** the saved merge answer says `enqueued`, or leads to a result that does, and the pull request is still open
- **THEN** `after-merge` exits 1 with `queued: merges later outside this run` and the item does not count as merged

### Requirement: A chain's own fix becomes the recorded head only once it is committed and pushed

After a chain commits and pushes its own fix, the chain check's `fix-pushed` SHALL exit 0, naming the commit to record as the new head, only when a commit was made past the recorded head, nothing outside the run notes is uncommitted and the remote branch holds that commit, and SHALL exit 1 with `fix not committed` or `push not verified` otherwise.

#### Scenario: A hook rejected the commit

- **WHEN** the fix's commit was refused, so the checkout is still on the recorded head
- **THEN** `fix-pushed` exits 1 with `fix not committed` and the recorded head is unchanged

#### Scenario: The push did not land

- **WHEN** the fix was committed but the remote branch does not hold it
- **THEN** `fix-pushed` exits 1 with `push not verified`

### Requirement: A resumed chain acts only on its own pull request at the recorded head

When a chain resumes an item whose pull request it recorded, the chain check's `resume` SHALL exit 0 only when that pull request is open on the recorded head or already merged into the base at that head, and SHALL exit 1 with the reason otherwise, such as `head moved since review`, `head unverifiable (ledger lost)`, `PR closed without merging`, `recorded PR not found` or `not opened by this chain`.

#### Scenario: Commits pushed while the run was stopped

- **WHEN** a resumed item's pull request head differs from the head the run notes recorded
- **THEN** `resume` exits 1 with `head moved since review` and the item is neither handed back nor merged

#### Scenario: Merged while the run was stopped

- **WHEN** a resumed item's pull request was merged into the base at the recorded head in the meantime
- **THEN** `resume` exits 0 and names the merge commit for the run notes

### Requirement: An author checks its change's size before reporting it done

During `/cla:multi-spec`, each change's author SHALL check the change against the whole-change budget and the word limits that `rules.proposal` and `rules.design` in the repo's `openspec/config.yaml` state, counting proposal.md without its `## Open questions` and `## Risks noted` sections, and SHALL cut what is over, never an open question, before it reports the change done.

#### Scenario: A proposal over its word limit

- **WHEN** an author's proposal counts 520 words outside its `## Open questions` and `## Risks noted` sections, and `rules.proposal` says about 400
- **THEN** the author cuts the proposal until `wc -w` outside those two sections gives 400 or fewer, before it reports the change done

#### Scenario: One word over

- **WHEN** a proposal counts 401 words outside those two sections and `rules.proposal` says about 400
- **THEN** the author treats it as over and cuts it, because any count above the config's figure is over

#### Scenario: An open question is not cut to fit

- **WHEN** a proposal fits its limit only if one of its open questions is cut
- **THEN** the question stays, and the report names the overrun

### Requirement: An overrun that could not be cut is reported and the batch goes on

An author SHALL name in its report whatever overrun it could not cut, and `/cla:multi-spec` SHALL carry that into the batch report and pull request and go on to the next change.

#### Scenario: Protected requirements over the budget

- **WHEN** a change's requirements that guard a protected area alone exceed the requirement budget
- **THEN** every one of them stays, the report and the pull request name the overrun, and the next change is authored

#### Scenario: A budget that could not be checked

- **WHEN** the budget checker cannot run on the change
- **THEN** the report says the budget was not checked, and never that the change fits

### Requirement: A chain skips the merge test gate only for a pull request its fetched diff shows changes no source

Before `/cla:multi-lite` or `/cla:multi-pr` merges a pull request, it SHALL skip the full test gate only when the files the pull request changes, read from its whole diff against a freshly fetched default branch, include no source file, and SHALL otherwise require a green full gate on its head, counting the list as source when it cannot be read, is empty, or was read after the fetch failed.

#### Scenario: A docs-only pull request

- **WHEN** a pull request changes only documentation and the fetch and the diff both succeed
- **THEN** the full test gate is skipped, and the run notes record the gate as skipped for changing no source

#### Scenario: A source change on a clean checkout

- **WHEN** a pull request changes source and the checkout holds no uncommitted change when its merge is checked
- **THEN** it merges only on a green full gate on its head, run then or an earlier green run the chain may reuse, and a recorded red run leaves it open without running the gate again

#### Scenario: A failed fetch or an unreadable change list

- **WHEN** the default branch cannot be fetched, or the list of changed files cannot be read or is empty
- **THEN** the pull request is treated as changing source, so it merges only on a green full gate
- **AND** it is left open when the repo names no test command

### Requirement: A chain warns about a missing spec proof and still merges

Before each merge, in a repo with an `openspec/` folder, a chain SHALL check that a test or a manual note proves each changed requirement. A problem it finds, or a check that could not run, SHALL be shown, recorded with the item and listed in the final report, and SHALL NOT hold the merge back.

#### Scenario: A requirement has no proof

- **WHEN** the check before a merge finds a changed requirement that nothing proves
- **THEN** the merge goes on and the final report names the problem

#### Scenario: The check could not run

- **WHEN** the check fails before it reads the specs
- **THEN** the merge goes on and the final report says the specs were not checked, never that they are clean

#### Scenario: A repo without OpenSpec

- **WHEN** the repo has no `openspec/` folder
- **THEN** the check is skipped and nothing is reported

### Requirement: A change chain merges only a prerequisite another change needs, at the head its review and gate covered

`/cla:multi-pr` SHALL merge a pull request only when merges were confirmed at the start and a later change needs it merged, its head is the commit its review and, unless it changes no source, its full test suite covered, or that commit followed only by the change's own closing commits touching only its TODO list and run log, and the host reports it merged, not queued; it SHALL leave every other pull request open and stop the chain when a needed merge cannot happen.

#### Scenario: A change later in the order

- **WHEN** one change depends on another in the batch, and the other's head is the commit its full test suite covered or that commit followed only by its own closing commits
- **THEN** the dependency is merged before the dependent starts

#### Scenario: An independent change

- **WHEN** a change that nothing later depends on, and that moves no shared environment state, is done
- **THEN** its pull request is left open for the user to merge

#### Scenario: Commits pushed after review

- **WHEN** a change a later change needs merged has a pull request head other than the one its review and full test suite covered, and a commit after that one is not its own closing commit or touches another file
- **THEN** it is not merged and no later change starts

### Requirement: A chain does not merge a pull request GitHub holds back

Just before each merge a chain SHALL read the pull request's merge state from GitHub, SHALL leave the pull request open with the reason when that state is blocked on a branch that requires no merge queue, or is behind, conflicting, a draft or failing its checks, and SHALL treat a state it cannot read or does not know as a reason not to merge.

#### Scenario: Blocked by branch protection

- **WHEN** GitHub reports the state `blocked`, the base requires no merge queue, and the signed-in user could bypass the rule
- **THEN** no merge call is made and the reason is `blocked by branch protection`

#### Scenario: Behind a base that must be up to date

- **WHEN** GitHub reports the state `behind`
- **THEN** no merge call is made and the reason says the branch is behind its base

#### Scenario: GitHub has not worked it out yet

- **WHEN** the state is `unknown` in two reads 15 seconds apart
- **THEN** no merge call is made and the reason is `mergeability unknown`

### Requirement: A chain merges only the commit it checked

Every merge call a chain makes SHALL carry the recorded head, so that GitHub refuses the merge when the branch has moved.

#### Scenario: A push between the checks and the merge

- **WHEN** someone pushes a commit after the chain's checks and before its merge call
- **THEN** GitHub refuses the merge and the pull request stays open with that reason

### Requirement: A chain merges only after the remote checks finish without a failure

Before a chain merges a pull request, `pr_checks.py` SHALL have exited 0 for the recorded head, and any other result SHALL leave the pull request open with the reason that command gives.

#### Scenario: A check still running after the wait

- **WHEN** a remote check is still running after 15 minutes
- **THEN** the pull request stays open with `checks still pending`

#### Scenario: Checks that could not be read

- **WHEN** `pr_checks.py` exits 2
- **THEN** the pull request stays open with `checks not readable` and the command's first line

### Requirement: A chain uses the merge queue a branch requires

Where the base branch requires a merge queue, a chain SHALL ask GitHub, through `merge-async`, to add the pull request to that queue and never to merge it directly; elsewhere it SHALL merge directly; and it SHALL NOT merge when it cannot tell which applies.

#### Scenario: A queue is required

- **WHEN** the base branch requires a merge queue and GitHub accepts the call
- **THEN** the pull request is reported as `queued: merges later outside this run` and does not count as merged

#### Scenario: No queue is required

- **WHEN** the base branch requires none
- **THEN** the pull request is squash-merged at once, and counts as merged when `after-merge` confirms it

#### Scenario: The branch's rules cannot be read

- **WHEN** GitHub gives no clear answer about the base branch's rules
- **THEN** no merge call is made and the reason says the merge queue could not be checked

### Requirement: A refused merge ends merging for the run

When GitHub refuses a merge call, plain or `merge-async`, with HTTP 403 for a reason other than a rate limit, a chain SHALL make no other merge call in that run, and SHALL report GitHub's reason and each pull request left open because of it.

#### Scenario: A cloud session that may not merge

- **WHEN** the first merge call answers HTTP 403 and three more changes are ready to merge
- **THEN** none of the three is tried, and each is reported as `merge refused earlier in the run`

#### Scenario: The queue call is refused

- **WHEN** `merge-async` answers HTTP 403
- **THEN** the run makes no further merge call, the plain one included, and says why

#### Scenario: A problem with one pull request

- **WHEN** a merge call, plain or `merge-async`, fails because the head moved or that pull request conflicts
- **THEN** that one stays open with its reason and later merges are still tried

### Requirement: A merge call whose answer was lost is not repeated

When the answer to a merge call was lost and the merge cannot be confirmed, a chain SHALL NOT make the call again, and SHALL report that the pull request may have merged or may still merge.

#### Scenario: A lost answer

- **WHEN** the answer to a merge call was lost and the merge cannot be confirmed
- **THEN** the call is not repeated, and the report asks the user to look at the pull request

### Requirement: A chain deletes a merged branch only once the merge is confirmed

A chain SHALL delete a pull request's remote branch only once a check has confirmed the merge at the recorded head, and a failed deletion SHALL NOT change the item's merged status.

#### Scenario: A queued pull request

- **WHEN** the pull request joined a merge queue or its merge is not confirmed
- **THEN** its branch is not deleted

#### Scenario: A run that stopped between the merge and the deletion

- **WHEN** a resumed run finds the change merged at its recorded head and its branch still on GitHub
- **THEN** the branch is deleted under the same conditions

#### Scenario: A session that may not delete branches

- **WHEN** GitHub refuses the deletion
- **THEN** the change still counts as merged and the run goes on

### Requirement: A chain keeps a merged branch others still use

A chain SHALL keep a merged branch that holds a commit newer than the merged head, or that an open pull request is based on, and SHALL name it in the final report.

#### Scenario: An open pull request based on the merged branch

- **WHEN** an open pull request has the merged branch as its base, or that cannot be checked
- **THEN** the branch is kept and the report names it

#### Scenario: A commit pushed after the merge

- **WHEN** the remote branch holds a commit newer than the merged head
- **THEN** the branch is kept and the report names it

### Requirement: A chain's report names the branches it leaves behind

A chain's final report SHALL name each merged change's branch that still exists on GitHub or in the local clone, with the command that removes it, and SHALL NOT force-delete one.

#### Scenario: A local branch left after a merge

- **WHEN** `/cla:multi-lite` merged a change and its local branch is still there
- **THEN** the report lists that branch with the command to delete it

#### Scenario: A remote branch left in a cloud session

- **WHEN** GitHub refused to delete a merged branch
- **THEN** the report names it with the pull request's link and the command to delete it

### Requirement: An unclear answer from GitHub is never a chain verdict

When GitHub's answer does not settle what the chain check asked, the chain check SHALL exit 2 and say what it could not check, unless another check already found a problem.

#### Scenario: A 404 that may mean no access

- **WHEN** GitHub answers 404 for the recorded pull request and the repository's pull requests cannot be read either
- **THEN** the chain check exits 2, not 1 with `recorded PR not found`

#### Scenario: A 404 in a readable repository

- **WHEN** GitHub answers 404 for the recorded pull request and lists the repository's pull requests
- **THEN** `before-merge` and `resume` exit 1 with `recorded PR not found`

#### Scenario: A deleted fork

- **WHEN** GitHub no longer names the repository the pull request's head branch is in
- **THEN** the chain check exits 2 and the pull request is not merged

### Requirement: A background merge is followed to its result

Given the saved answer of an asynchronous merge call by `--merge-response <file>`, the chain check's `after-merge` SHALL wait up to 90 seconds for a merge still pending, and SHALL exit 0 only when the pull request itself then reads as merged.

#### Scenario: The merge finishes while it waits

- **WHEN** the saved answer is `pending` and the pull request merges at the recorded head within the limit
- **THEN** `after-merge` exits 0 and names the merge commit

#### Scenario: The merge fails or stays pending

- **WHEN** the pull request is unmerged and the merge ends `failed`, or is still pending at the limit
- **THEN** `after-merge` exits 1 with `merge not confirmed (state OPEN)` or `merge not confirmed (still pending)`, and prints GitHub's failure message when there is one

#### Scenario: The answer cannot be read

- **WHEN** the pull request is unmerged, and the file is missing or holds no merge result, or GitHub no longer has that merge request
- **THEN** `after-merge` exits 2

### Requirement: One command gives the verdict on a commit's remote checks

`pr_checks.py --commit <sha>` SHALL exit 0 only when every check run and commit status GitHub holds for that commit has finished as passed, skipped or neutral, and SHALL exit 1 with `checks not green` as soon as one has finished any other way.

#### Scenario: A failure among passes

- **WHEN** one check run failed and the others passed or are still running
- **THEN** it exits 1 with `checks not green` and names the failed check

#### Scenario: Only a commit status failed

- **WHEN** every check run passed and one commit status is `failure` or `error`
- **THEN** it exits 1 with `checks not green`

#### Scenario: A result it does not know

- **WHEN** a check run finished with a result outside GitHub's published list
- **THEN** it exits 1 with `checks not green`

### Requirement: A commit with no checks is not held up

`pr_checks.py` SHALL exit 0 and say no checks were reported when GitHub holds no check run and no commit status for the commit in two reads 60 seconds apart, whatever `--wait` says.

#### Scenario: A repository without CI

- **WHEN** GitHub reports the combined status `pending` with a count of 0 and lists no check run, in both reads
- **THEN** it exits 0 and says no checks were reported

#### Scenario: Checks register late

- **WHEN** the first read finds nothing and the second finds a running check
- **THEN** it goes on as for any running check

### Requirement: Waiting for checks ends

`pr_checks.py` SHALL wait for unfinished checks for at most the seconds given by `--wait`, 900 by default, and SHALL then exit 1 with `checks still pending`.

#### Scenario: A check that never finishes

- **WHEN** a check is still running when the wait ends
- **THEN** it exits 1 with `checks still pending` and names the check

#### Scenario: Checks finish during the wait

- **WHEN** every check passes before the wait ends
- **THEN** it exits 0 without waiting further

### Requirement: Checks that were not all read never pass

`pr_checks.py` SHALL exit 2 when it could not read every check run and commit status of the commit, unless one it did read already failed.

#### Scenario: More checks than one page

- **WHEN** the only failing check is on a later page of GitHub's answer
- **THEN** it exits 1 with `checks not green`

#### Scenario: A page is missing

- **WHEN** GitHub counts more checks than it returned, or refuses either list
- **THEN** it exits 2, not 0

#### Scenario: One failed read during the wait

- **WHEN** one read fails while it waits and the next one works
- **THEN** it goes on, and exits 2 only when two reads in a row fail
