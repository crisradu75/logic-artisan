# Spec Delta

## ADDED Requirements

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
