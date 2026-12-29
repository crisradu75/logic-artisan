## ADDED Requirements

### Requirement: A push from a clone with no pre-push hook is noted

The guard hooks SHALL tell the agent, without asking the user, when a `git push` is about to run from a clone that has no `pre-push` hook at all, and SHALL say nothing when a `pre-push` hook is present, whoever wrote it, or when git cannot say where the hook would be.

#### Scenario: A push from a clone without the hook

- **WHEN** an agent runs `git push origin feature/x` in a clone with no `pre-push` hook
- **THEN** the push runs with no prompt, and the agent is told that nothing refuses a push to the default branch or a tag rewrite, and how to install the hook

#### Scenario: A push from a clone with a hook

- **WHEN** an agent runs `git push origin feature/x` in a clone that has a `pre-push` hook
- **THEN** nothing is said

#### Scenario: A command that does not push

- **WHEN** an agent runs `git fetch origin` in a clone with no `pre-push` hook
- **THEN** nothing is said
