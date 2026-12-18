## ADDED Requirements

### Requirement: The resume probe never guesses the repository

When `/cla:spec-to-pr` checks how far a change has got and git cannot name the repository it runs in, the check SHALL stop with git's reason and report nothing about the change, rather than read the working directory as the repository.

#### Scenario: Run outside a repository

- **WHEN** the resume check runs in a folder git does not recognise as a repository
- **THEN** it exits with its could-not-run code, says git could not find the repository, and prints no phase state
