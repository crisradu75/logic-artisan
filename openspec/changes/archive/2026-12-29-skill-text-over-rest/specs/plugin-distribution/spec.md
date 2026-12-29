# Spec Delta

## ADDED Requirements

### Requirement: Every skill's GitHub steps work where only REST answers

Every step of a shipped skill that reads or changes something on GitHub SHALL work in a session whose GitHub access refuses GraphQL, on each repository that session may reach, as it does in one that allows it.

#### Scenario: A change shipped from a cloud session

- **WHEN** a user runs `/cla:spec-to-pr` or `/cla:lite-pr` in a Claude Code cloud session
- **THEN** the pull request is opened, and its description is updated after the review

#### Scenario: A checkpoint in a cloud session

- **WHEN** a user runs `/cla:checkpoint` in a cloud session with a pull request open
- **THEN** the briefing lists that pull request from GitHub

#### Scenario: A sign-in reported as invalid

- **WHEN** `gh auth status` calls the sign-in invalid and `gh api` works
- **THEN** the skill goes on

### Requirement: A skill changes only the repository and host gh resolves

A skill SHALL open, edit and merge pull requests only in the repository `gh` resolves for the checkout, on that repository's host, and SHALL send nothing when `gh` resolves none.

#### Scenario: A GitHub Enterprise checkout

- **WHEN** the checkout's remote is on an Enterprise host and `gh` defaults to github.com
- **THEN** the pull request opens on the Enterprise host and no text is sent to github.com

#### Scenario: A branch pushed to a fork

- **WHEN** `gh` resolves the upstream repository and the branch was pushed to a fork
- **THEN** the pull request opens in the upstream repository from the fork's branch

#### Scenario: No repository to resolve

- **WHEN** `gh` cannot say which repository the checkout belongs to
- **THEN** the step reports that and sends nothing

### Requirement: Text a skill sends to GitHub arrives as written

A pull request description, issue or comment a skill sends SHALL appear on GitHub exactly as the skill wrote it, and no part of it SHALL run as a command.

#### Scenario: A description holding code

- **WHEN** a description holds backticks, `$(...)`, quotes and several lines
- **THEN** GitHub shows the same text and nothing in it was run

#### Scenario: A description that cannot be read before an edit

- **WHEN** a skill must change one part of a description and cannot read the current text
- **THEN** it leaves the description as it is and reports the change it did not make

### Requirement: A GitHub lookup that fails is never reported as nothing found

When a skill looks up a pull request or issue and GitHub gives no clear answer, the skill SHALL say it could not check and why, and SHALL NOT act as if none exists.

#### Scenario: A missing pull request in a small-change chain

- **WHEN** `/cla:multi-lite` asks for a branch's pull request and GitHub answers with an error
- **THEN** the change is reported as `pull request check inconclusive`, not as having none

#### Scenario: Another branch's pull request comes back

- **WHEN** the answer holds only pull requests from other branches
- **THEN** none of them is taken for this branch's own

#### Scenario: A checkpoint that cannot read GitHub

- **WHEN** `/cla:checkpoint` cannot list the open pull requests
- **THEN** the briefing says so and why, and takes the open branches from git

### Requirement: A GitHub write whose answer was lost is not repeated blindly

When a call that opens a pull request or issue, or posts a comment, ends without a clear answer, the skill SHALL look for what it may have created before any second attempt, and SHALL NOT try again when it cannot look.

#### Scenario: A pull request opened but the answer lost

- **WHEN** the call that opens a pull request times out after GitHub opened it
- **THEN** the skill finds and uses that pull request and opens no second one

#### Scenario: An issue that may have been posted

- **WHEN** the call that opens an upstream issue times out and the target's issues cannot be read
- **THEN** the skill says the issue may have been posted, and posts nothing more

## MODIFIED Requirements

### Requirement: Required plugins install with it

Installing the plugin SHALL also install the plugins its manifest declares as dependencies, `pr-review-toolkit`, which its reviews of protected changes run, and `commit-commands`, from `claude-plugins-official`, in a Claude Code that has that marketplace added.

#### Scenario: A repo with neither plugin

- **WHEN** a repo without them installs the plugin
- **THEN** both are installed and enabled with it
