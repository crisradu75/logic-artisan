# skill-interfaces Specification

## Purpose
How the plugin's skills call each other: each skill another skill invokes states the flags it accepts, its mode and the report fields it emits in an `## Interface` section; a call runs attended unless the caller passes `--unattended`; and a chain reads a `Stopped:` line as a failure, never as done.

## Requirements

### Requirement: A skill another skill invokes states its interface

Each plugin skill that another plugin skill invokes SHALL carry one Interface section that lists the arguments and flags it accepts, whether it runs attended or unattended and how a caller chooses, and the report fields it emits for a caller to read.

#### Scenario: A caller reads a field from a sub-skill's report

- **WHEN** a chaining skill reads a field from the report of a skill it invoked
- **THEN** that field is listed in the invoked skill's Interface section

#### Scenario: A caller passes a flag

- **WHEN** a skill invokes another skill with a flag
- **THEN** that flag is listed in the invoked skill's Interface section

### Requirement: A skill runs attended unless its caller passes --unattended

A skill another skill invokes SHALL treat an invocation without `--unattended` as attended, so it may ask the user, and with `--unattended` SHALL never wait for an answer: each question its Interface section names is settled as that section states, or the run ends with a `Stopped:` line naming the point and the reason.

#### Scenario: A caller omits the flag

- **WHEN** a skill is invoked without `--unattended` and reaches a question
- **THEN** it asks, as it would ask a user who started it

#### Scenario: An unattended run reaches a stop

- **WHEN** a run of `/cla:spec-to-pr` with `--unattended` finds the live specs failing validation at Archive
- **THEN** it asks nothing and its report carries a `Stopped:` line naming Archive and the failing spec

### Requirement: An orchestrator that runs a skill unattended passes --unattended

`/cla:autopilot`, `/cla:multi-pr` and `/cla:multi-lite` SHALL pass `--unattended` to every skill they run, `/cla:spec-to-pr` SHALL pass it when it escalates a test failure to `/cla:diagnose`, and `/cla:lite-pr` SHALL pass it there when it was itself run with it.

#### Scenario: An item in an autopilot run

- **WHEN** `/cla:autopilot` runs an item through `/cla:spec-to-pr` or `/cla:lite-pr`
- **THEN** the invocation carries `--unattended`

### Requirement: A chain never counts a stopped run as done

`/cla:autopilot`, `/cla:multi-pr` and `/cla:multi-lite` SHALL treat a sub-skill run whose report carries a `Stopped:` line as failed or halted with that line's reason, never as done, and SHALL not merge its pull request.

#### Scenario: A sub-skill run that stopped

- **WHEN** a sub-skill run in a chain ends with a `Stopped:` line
- **THEN** the chain records that item as failed or halted with that reason and does not merge it

### Requirement: A chain does its own merging

`/cla:autopilot`, `/cla:multi-pr` and `/cla:multi-lite` SHALL never pass `--merge` to a skill they run, because a chain merges under the policy its user confirmed and after its own checks.

#### Scenario: An item in a chain

- **WHEN** a chain runs an item through `/cla:lite-pr` or `/cla:spec-to-pr`
- **THEN** the invocation carries no `--merge` and the sub-skill leaves its pull request open
