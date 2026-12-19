## ADDED Requirements

### Requirement: A chain skips the merge test gate only for a pull request its fetched diff shows changes no source

Before `/cla:multi-lite` or `/cla:multi-pr` merges a pull request, it SHALL skip the full test gate only when the files the pull request changes, read from its whole diff against a freshly fetched default branch, include no source file, and SHALL otherwise require a green full gate on its head, counting the list as source when it cannot be read, is empty, or was read after the fetch failed.

#### Scenario: A docs-only pull request

- **WHEN** a pull request changes only documentation and the fetch and the diff both succeed
- **THEN** the full test gate is skipped, and the run notes record the gate as skipped for changing no source

#### Scenario: A source change on a clean checkout

- **WHEN** a pull request changes source and the checkout holds no uncommitted change when its merge is checked
- **THEN** it merges only on a green full gate on its head, run then or an earlier green run the chain may reuse, and a recorded red run leaves it open without running the gate again

#### Scenario: A failed fetch or an unreadable change list

- **WHEN** the default branch cannot be fetched, or the list of changed files cannot be read or is empty
- **THEN** the pull request is treated as changing source, so it merges only on a green full gate
- **AND** it is left open when the repo names no test command

### Requirement: A change chain merges only a prerequisite another change needs, at the head its review and gate covered

`/cla:multi-pr` SHALL merge a pull request only when merges were confirmed at the start and a later change needs it merged, its head is the commit its review and, unless it changes no source, its full test suite covered, or that commit followed only by the change's own closing commits touching only its TODO list and run log, and the host reports it merged, not queued; it SHALL leave every other pull request open and stop the chain when a needed merge cannot happen.

#### Scenario: A change later in the order

- **WHEN** one change depends on another in the batch, and the other's head is the commit its full test suite covered or that commit followed only by its own closing commits
- **THEN** the dependency is merged before the dependent starts

#### Scenario: An independent change

- **WHEN** a change that nothing later depends on, and that moves no shared environment state, is done
- **THEN** its pull request is left open for the user to merge

#### Scenario: Commits pushed after review

- **WHEN** a change a later change needs merged has a pull request head other than the one its review and full test suite covered, and a commit after that one is not its own closing commit or touches another file
- **THEN** it is not merged and no later change starts

## REMOVED Requirements

### Requirement: An OpenSpec change chain merges only a later change's prerequisite, on the head it checked

**Reason**: It required a head covered by the full test suite, which contradicts the gate skip for a pull request that changes no source; the rewrite with that exception would exceed the length limit.

**Migration**: Replaced by "A change chain merges only a prerequisite another change needs, at the head its review and gate covered", the same outcome with the no-source exception; tests carrying the old heading's marker move to the new heading.
