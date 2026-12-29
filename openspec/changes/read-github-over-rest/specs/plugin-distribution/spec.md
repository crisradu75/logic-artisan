# Spec Delta

## ADDED Requirements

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
