# Spec Delta

## MODIFIED Requirements

### Requirement: A report opens an issue and changes nothing else

`/cla:report-upstream` SHALL open one issue from a body file giving the path, version, platform, what happens, why it belongs in core and a suggested fix, and end its output with the issue's URL, unless the session may not reach the target repository, and SHALL change no tracked file here or upstream.

#### Scenario: A confirmed core defect

- **WHEN** the checks pass, no duplicate exists and the user approves the draft
- **THEN** one issue is opened with those parts and its URL is the last line of output

## ADDED Requirements

### Requirement: A report that cannot be filed is printed

When GitHub refuses the session access to the target repository, `/cla:report-upstream` SHALL print the title and body, or the comment, for the user to post, with the target's link, and SHALL say that nothing was filed and whether the search for duplicates ran.

#### Scenario: A cloud session without the plugin's repository

- **WHEN** the skill runs in a cloud session the target repository is not attached to
- **THEN** the finished text and the link are printed, nothing is posted and no issue URL is claimed

#### Scenario: The search was refused as well

- **WHEN** the target's issues cannot be searched either
- **THEN** the output tells the user to look for a duplicate before posting

#### Scenario: Another failure

- **WHEN** the call fails for a reason other than refused access, such as a network error
- **THEN** the skill shows the error and stops, as for any failed call
