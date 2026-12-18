## ADDED Requirements

### Requirement: A shipped script never waits on git or gh without limit

Every script the plugin ships, other than the guard hooks, SHALL end each git or gh call it makes within a set time, and SHALL report a call that ran out of time or could not start as a check that could not run, never as a pass or an empty answer.

#### Scenario: Git does not answer

- **WHEN** a git call made by a shipped script does not finish within its time
- **THEN** the script stops waiting and reports that its check could not run, naming the call

#### Scenario: Git cannot start

- **WHEN** git is not installed or cannot be started
- **THEN** the script reports that its check could not run, and does not report a pass
