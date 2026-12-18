## ADDED Requirements

### Requirement: A helper that builds or fixes edits only its own files

A helper agent a workflow dispatches to build or fix SHALL change only the files its brief names as its own, and SHALL NOT revert, restore, reset, stash, switch or check out any file or branch, or commit or push unless its brief grants it.

#### Scenario: Another file holds uncommitted work

- **WHEN** a dispatched implement or fix helper finishes while a file outside its named files holds uncommitted edits
- **THEN** that file's uncommitted edits are unchanged

#### Scenario: The helper wants to undo its own edit

- **WHEN** a dispatched build or fix helper decides an edit it made was wrong
- **THEN** it edits the file back without restoring it from git, and the file's other uncommitted content survives

### Requirement: A helper that only reads changes nothing

A helper agent a workflow dispatches to review, gather facts or analyse SHALL change no file and no repository state.

#### Scenario: A fact-gathering helper

- **WHEN** a workflow dispatches a helper to check claims about the code
- **THEN** the working tree, the index and the current branch are the same after it returns as before
