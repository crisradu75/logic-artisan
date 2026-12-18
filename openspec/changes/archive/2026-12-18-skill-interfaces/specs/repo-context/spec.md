## ADDED Requirements

### Requirement: Every skill applies its overlay

Every skill the plugin ships, other than the setup skill, SHALL apply the repo's overlay for it when one is present, within the limits that bind every overlay.

#### Scenario: An overlay for a skill that never read one

- **WHEN** a repo adds `cla.io/overlays/diagnose.md` with a rule for that skill
- **THEN** `/cla:diagnose` applies the rule on its next run
