# plugin-distribution Specification

## Purpose

**Serves:** repos that install the plugin and the maintainers who release it.

How a repo installs the `cla` plugin, what a release contains, and how releases are published.

## Requirements

### Requirement: Installing a pinned release

The plugin SHALL install into a repo with `claude plugin marketplace add crisradu75/logic-artisan` followed by `claude plugin install cla@cris-logic-artisan --scope project`, giving the release the marketplace pins to an exact `cla--v<version>` tag, and a newer release on `/plugin marketplace update`.

#### Scenario: A fresh install

- **WHEN** a repo runs the two install commands
- **THEN** the plugin's skills, agents and guard hooks are available in that repo's sessions
- **AND** the installed version is the one the pinned tag names

### Requirement: Required plugins install with it

Installing the plugin SHALL also install the plugins its manifest declares as dependencies, `pr-review-toolkit`, which its reviews of protected changes run, and `commit-commands`, from `claude-plugins-official`, in a Claude Code that has that marketplace added.

#### Scenario: A repo with neither plugin

- **WHEN** a repo without them installs the plugin
- **THEN** both are installed and enabled with it

### Requirement: Skills are invoked under the cla namespace

Every skill the plugin ships SHALL be invocable as `/cla:<skill>`, and the skills that open or merge pull requests unattended, or that are meant to be run deliberately, SHALL start only when invoked by name.

#### Scenario: Invoking a skill by name

- **WHEN** a user types `/cla:spec-to-pr` in a repo with the plugin installed
- **THEN** the spec-to-pr skill runs

#### Scenario: An unattended chain is not started from plain words

- **WHEN** a user asks in plain words to run every open change
- **THEN** `/cla:multi-pr` does not start until the user invokes it by name

### Requirement: Repo data stays in the repo

The plugin SHALL keep every repo-specific fact, setting and run record in the consuming repo's `cla.io/` directory and never write to its own installed files, and installing or updating the plugin SHALL leave `cla.io/` untouched.

#### Scenario: Updating the plugin

- **WHEN** a repo with a populated `cla.io/` updates the plugin to a newer release
- **THEN** every file under `cla.io/` is unchanged

### Requirement: What a release contains

A published release SHALL contain only what a consuming repo uses: the skills, agents, guard hooks, output styles, the scripts they run, and the plugin's manifests and README, with no tests.

#### Scenario: Listing an installed release

- **WHEN** the files of an installed release are listed
- **THEN** none of them is a test, a test configuration or a test fixture

### Requirement: Publishing a release

In the source repo, `/release` SHALL bump the version in the Claude plugin manifest, the Copilot plugin manifest, both marketplace catalogs and the release note in one commit and cut the matching `cla--v<version>` tag, only from a clean, up-to-date default branch with passing tests, refusing and naming every file when the plugin directory holds a file a consuming repo cannot use.

#### Scenario: A development file inside the plugin blocks the release

- **WHEN** a test file is tracked inside the plugin directory
- **THEN** `/release` stops, names every such file, and cuts no tag

#### Scenario: A published tag is never moved

- **WHEN** a published release needs a correction
- **THEN** the correction ships as a new version and the published tag stays where it is

#### Scenario: A manifest names a different version

- **WHEN** either manifest, either catalog or the release note names a version the others do not
- **THEN** the test suite fails

### Requirement: A catalog never names a missing tag

`/release` SHALL refuse to start while either marketplace catalog names a release tag the remote does not have, and SHALL NOT report a release as done until every catalog's tag is on the remote; a remote that cannot be asked SHALL count as a failure, never a pass.

#### Scenario: An earlier release was merged but never tagged

- **WHEN** `/release` starts and a catalog names a tag the remote does not have
- **THEN** it stops, names the catalog and the tag, and edits nothing

#### Scenario: The tag push did not reach the remote

- **WHEN** the release commit is merged and the new tag exists only in the local clone
- **THEN** `/release` reports the release as not done and names the missing tag

#### Scenario: The remote does not answer

- **WHEN** the remote cannot be reached while the tags are checked
- **THEN** the check fails as not checked, and the release is not reported done

### Requirement: A release is tagged before its catalogs name it

`/release` SHALL push the new tag on the release pull request's head commit and confirm the remote has it before merging that pull request with a merge commit, so the tagged commit is on the default branch, and SHALL restart as the next version, leaving the tag where it is, when the pull request needs another commit after the tag is pushed.

#### Scenario: The tag push fails

- **WHEN** the tag push to the remote is refused
- **THEN** the release pull request is not merged and the default branch's catalogs still name the previous tag

#### Scenario: The release merges

- **WHEN** the tag is on the remote and the release pull request is merged
- **THEN** the tagged commit is on the default branch

#### Scenario: The release pull request needs another commit

- **WHEN** the release pull request needs another commit after the tag was pushed
- **THEN** the tag stays where it is and the release starts again as the next version

### Requirement: The release tag can be published from a cloud session

`/release` SHALL need no step a Claude Code cloud session refuses, publishing the tag through a GitHub-side job that tags only the head commit of that version's release branch, and only when every version copy agrees, the version is higher than the default branch's, and nothing but the version, the release notes and the setup stamp changed.

#### Scenario: A release from a cloud session

- **WHEN** the owner approves a release in a cloud session
- **THEN** the tag is published and the release pull request merged without the owner's computer

#### Scenario: A release branch carries unreviewed work

- **WHEN** the release commit changes anything a release does not edit
- **THEN** the job names the file and publishes no tag

#### Scenario: The job is started twice

- **WHEN** the job runs again for a commit that already has its tag
- **THEN** it succeeds and the tag stays where it is

### Requirement: A shipped script never waits on git or gh without limit

Every script the plugin ships, other than the guard hooks, SHALL end each git or gh call it makes within a set time, and SHALL report a call that ran out of time or could not start as a check that could not run, never as a pass or an empty answer.

#### Scenario: Git does not answer

- **WHEN** a git call made by a shipped script does not finish within its time
- **THEN** the script stops waiting and reports that its check could not run, naming the call

#### Scenario: Git cannot start

- **WHEN** git is not installed or cannot be started
- **THEN** the script reports that its check could not run, and does not report a pass

### Requirement: A release refreshes the source repo's setup stamp

In the source repo, `/release` SHALL refresh the repo's own setup stamp to the released version in the release commit, and SHALL go on with the release, reporting why, when the stamp cannot be written.

#### Scenario: A release in a repo whose setup copies are current

- **WHEN** a release bumps the version and both of the repo's economy rules files hold the plugin's text
- **THEN** the release commit carries a setup stamp that records the new version, so runs after the release do not warn that the setup is stale

#### Scenario: The stamp cannot be written

- **WHEN** the stamp write reports `NOT written`
- **THEN** the stamp is left as it was, the release goes on, and the release report gives the reason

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

### Requirement: The plugin's GitHub checks work where only REST answers

The resume check, the chain check, the remote checks reader and the stacked pull request warning SHALL give the same answers in a session whose GitHub access refuses GraphQL as in one that allows it.

#### Scenario: A Claude Code cloud session

- **WHEN** a check runs where `gh pr` and `gh repo` are refused and `gh api` works
- **THEN** it answers from GitHub

#### Scenario: A sign-in reported as invalid

- **WHEN** `gh auth status` calls the sign-in invalid and `gh api` reads work
- **THEN** the check still answers from GitHub

### Requirement: GitHub is read on the repository and host gh resolves

The plugin's GitHub checks SHALL read the repository that `gh` itself resolves for the checkout, on that repository's host, unless the command being checked names another.

#### Scenario: A repository on another host

- **WHEN** the checkout's remote is on a GitHub Enterprise host and `gh` defaults to github.com
- **THEN** the check reads the Enterprise host

#### Scenario: A repository that moved to another owner

- **WHEN** the remote still names a repository's old owner and the change's branch has an open pull request
- **THEN** the resume check finds that pull request

#### Scenario: No repository to resolve

- **WHEN** the checkout has a git remote and `gh` cannot resolve a repository or its host
- **THEN** the check reports that it could not run, and never reads github.com instead

### Requirement: GitHub checks work through a gh.cmd shim on Windows

Where `gh` is a `.cmd` file, the plugin's GitHub checks SHALL work for ordinary branch names, and SHALL report a name holding a character `cmd.exe` runs as syntax as not checked, never run it.

#### Scenario: A lookup with several filters

- **WHEN** `gh` is `gh.cmd` and a check looks up a pull request by branch and state
- **THEN** no argument is refused and the check answers

#### Scenario: A branch name with an ampersand

- **WHEN** `gh` is `gh.cmd` and the branch is named `x&calc`
- **THEN** nothing after the `&` runs and the check reports that it could not run
