## MODIFIED Requirements

### Requirement: A write outside the checkout through .. asks first

The guard hooks SHALL ask the user, naming the path, before a shell command whose write redirect, file a command creates, changes or deletes by name, or copy, move or link destination starts with `..` and resolves outside the checkout that holds the working directory, in shell or PowerShell form, and SHALL stay silent for `cd ..`, a `..` path in any other argument, and a `..` path that stays inside the checkout.

#### Scenario: Copying a file next to the checkout

- **WHEN** an agent runs `cp notes.md ../notes.md.bak` from the root of a checkout
- **THEN** the user is asked before it runs, and is told to write to the session scratchpad instead

#### Scenario: Reading from outside the checkout

- **WHEN** an agent runs `cp ../shared/config.json config.json`
- **THEN** no prompt is shown

#### Scenario: A parent directory inside the checkout

- **WHEN** an agent working in a subdirectory of a checkout runs `echo x > ../out.txt`
- **THEN** no prompt is shown
