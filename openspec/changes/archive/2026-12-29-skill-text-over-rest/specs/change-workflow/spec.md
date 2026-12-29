# Spec Delta

## MODIFIED Requirements

### Requirement: The run's report

A `/cla:spec-to-pr` run SHALL end with a report of each phase's outcome and every open issue, naming the `gh pr merge` command for the user to run, with the pull request's link, only when every phase passed and no review finding is left open, and SHALL add the review Suggestions it did not fix to the repo-root `TODO.md`.

#### Scenario: A finding left open

- **WHEN** a run ends with a Critical review finding still open
- **THEN** the report says the pull request is not ready to merge and names no merge command

#### Scenario: Ready to merge from a cloud session

- **WHEN** a run in a cloud session ends with every phase passed and no finding open
- **THEN** the report gives the `gh pr merge` command and the pull request's link, and merges nothing
