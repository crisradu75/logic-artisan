## ADDED Requirements

### Requirement: A guard that could not run asks first

In Claude Code the guard hooks SHALL ask the user, naming the guard, when a guard that can block or ask, other than one that stays silent whenever its own check cannot run, fails to load or crashes on a call, and when the guards cannot be loaded at all.

#### Scenario: A blocking guard fails to load

- **WHEN** a guard that can block a shell command or a file edit fails to load
- **THEN** the user is asked before the call runs, and is told which guard did not check it

#### Scenario: The guards cannot be loaded

- **WHEN** the shared code every guard runs through fails to load
- **THEN** the user is asked before the call runs, and is told no guard checked it

#### Scenario: A guard that stays silent when it cannot check fails to load

- **WHEN** a guard that asks only when its own check could run, such as the broad `git add` guard, fails to load
- **THEN** the call runs without a prompt, and the agent is told a guard's check did not run

### Requirement: A warning guard that could not run is reported

The guard hooks SHALL tell the agent, without asking the user, when a guard that only warns fails to load or crashes on a call.

#### Scenario: A warning guard crashes

- **WHEN** a guard that only warns crashes on a call
- **THEN** the call runs, and the agent is told a guard's check did not run

### Requirement: A shortage of hook time drops only warnings

The guard hooks SHALL skip, when too little of the hook's time remains, only the guards that warn and the guards that stay silent whenever their own check cannot run, SHALL still run every guard that can block or ask, and SHALL not show a skip to the agent on a call that is allowed.

#### Scenario: A block with no time left

- **WHEN** a shell command or a file edit that a guard blocks arrives with no hook time left
- **THEN** the call is still blocked

#### Scenario: An ask with no time left

- **WHEN** a force-push arrives with no hook time left
- **THEN** the user is still asked

#### Scenario: A warning with no time left

- **WHEN** a call arrives with no hook time left and no guard blocks or asks
- **THEN** the warning guards are skipped, and the agent is shown nothing about the skip

### Requirement: Every guard warning reaches the agent

The guard hooks SHALL pass every warning a guard gives to the agent, on shell commands and file edits alike.

#### Scenario: A warning on an allowed shell command

- **WHEN** a guard warns about a shell command and no guard blocks it
- **THEN** the call runs and the agent is shown the warning

#### Scenario: A warning on an allowed file edit

- **WHEN** a guard warns about a file edit and no guard blocks it
- **THEN** the call runs and the agent is shown the warning

### Requirement: A block carries the earlier warnings and skips

When a guard blocks a shell command or a file edit, the guard hooks SHALL put the warnings earlier guards gave on that call, and the names of any guards skipped for lack of time, ahead of the reason for the block.

#### Scenario: A warning before a block

- **WHEN** one guard warns about a file edit and a later guard blocks it
- **THEN** the agent is shown the warning together with the reason for the block

#### Scenario: A skipped guard before a block

- **WHEN** a warning guard is skipped for lack of time and a later guard blocks the call
- **THEN** the block's message names the skipped guard
