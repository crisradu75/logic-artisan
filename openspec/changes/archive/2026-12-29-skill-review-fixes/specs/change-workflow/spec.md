## ADDED Requirements

### Requirement: The test gate is skipped only for a change that is clearly docs

`/cla:lite-pr` and `/cla:spec-to-pr` SHALL decide whether a change skips the test gate by the same rule: every changed path is sent to the gate unless it is clearly docs, and a docs file that the gate checks or that the product loads is not clearly docs.

#### Scenario: A Markdown-only change the gate reads

- **WHEN** a change on either path edits only a Markdown file that a gate command or the test tree names, or one under a source folder
- **THEN** the test gate runs

#### Scenario: A file of an unknown kind

- **WHEN** a change edits a file whose suffix neither skill lists anywhere
- **THEN** the test gate runs

#### Scenario: A docs-only change nothing checks

- **WHEN** a change edits only docs files that no gate command, config or test names or selects and that the product does not load
- **THEN** the test gate is skipped and the report says the change is docs-only
