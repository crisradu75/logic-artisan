## MODIFIED Requirements

### Requirement: A release refreshes the source repo's setup stamp

In the source repo, `/release` SHALL refresh the repo's own setup stamp to the released version in the release commit, and SHALL go on with the release, reporting why, when the stamp cannot be written.

#### Scenario: A release in a repo whose setup copies are current

- **WHEN** a release bumps the version and both of the repo's economy rules files hold the plugin's text
- **THEN** the release commit carries a setup stamp that records the new version, so runs after the release do not warn that the setup is stale

#### Scenario: The stamp cannot be written

- **WHEN** the stamp write reports `NOT written`
- **THEN** the stamp is left as it was, the release goes on, and the release report gives the reason
