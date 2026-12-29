# Spec Delta

## ADDED Requirements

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
