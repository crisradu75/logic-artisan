## ADDED Requirements

### Requirement: A chain does its own merging

`/cla:autopilot`, `/cla:multi-pr` and `/cla:multi-lite` SHALL never pass `--merge` to a skill they run, because a chain merges under the policy its user confirmed and after its own checks.

#### Scenario: An item in a chain

- **WHEN** a chain runs an item through `/cla:lite-pr` or `/cla:spec-to-pr`
- **THEN** the invocation carries no `--merge` and the sub-skill leaves its pull request open
