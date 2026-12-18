## MODIFIED Requirements

### Requirement: Options for one change's run

`/cla:spec-to-pr` SHALL accept `--review-rounds N`, `--test-rounds N` and `--pr-rounds N` to cap the review before implementation, the test-fix rounds and the pull request review rounds, `--skip-review` to skip the pull request review, `--gate-on-push` or `--interactive` to pause before pushing, `--pr-base <branch>` to build on and open against another branch, `--narrow` for narrower permission rules, `--dry-run` to write nothing, and `--unattended` to never wait for an answer.

#### Scenario: Skipping the pull request review

- **WHEN** a user runs `/cla:spec-to-pr` with `--pr-rounds 0`
- **THEN** no review round runs on the opened pull request

#### Scenario: A dry run

- **WHEN** a user runs `/cla:spec-to-pr` with `--dry-run`
- **THEN** every check runs and no commit, push, pull request or file edit is made

#### Scenario: An unattended run that would pause before pushing

- **WHEN** `/cla:spec-to-pr` is run with both `--unattended` and `--gate-on-push`
- **THEN** it stops before proposing anything and reports the conflicting flags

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
