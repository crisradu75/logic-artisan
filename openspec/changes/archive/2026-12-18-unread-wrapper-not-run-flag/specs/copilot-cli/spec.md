## MODIFIED Requirements

### Requirement: Copilot hook failures have an explicit policy

Copilot CLI guard hooks SHALL deny a matched tool call when a guard fails to run or the guards cannot read all of what a shell wrapper in the command hands to another shell, except a command too long to scan at all, which asks, and documentation SHALL disclose that Copilot CLI hook timeouts fail open.

#### Scenario: A guard hook exits with an error

- **WHEN** a required guard cannot load or crashes while checking a tool call
- **THEN** Copilot denies the call rather than treating the check as approval

#### Scenario: A guard hook times out

- **WHEN** Copilot CLI times out a pre-tool guard hook
- **THEN** it continues with its normal permission flow and the documented limitation makes clear that the guard did not enforce the call

#### Scenario: A wrapped command the guards cannot fully read

- **WHEN** an agent runs a command whose shell wrapper nests deeper than the guards read, such as `bash -c` four levels down
- **THEN** Copilot denies the call with the reason that the guards did not check all of what the wrapper runs, where Claude Code asks
