# Spec Delta

## MODIFIED Requirements

### Requirement: A multi-line inline commit message or pull request body warns

The guard hooks SHALL warn, without blocking, when a `git commit` message, a `gh pr` or `gh issue` `create`, `edit`, `comment` or `review` body, or a pull request or issue body sent through `gh api`, is passed on the command line and holds a real newline or a `$(cat <<...)` heredoc, and SHALL point at a message file.

#### Scenario: A heredoc commit message

- **WHEN** an agent runs `git commit -m "$(cat <<'EOF' ... EOF)"` with a multi-line message
- **THEN** the commit goes ahead with a warning to write the message to a file and pass `git commit -F`

#### Scenario: A single-line message

- **WHEN** an agent runs `git commit -m "fix: one line"`
- **THEN** no warning is shown

#### Scenario: A multi-line body through the API

- **WHEN** an agent runs `gh api repos/o/r/pulls` with a `body` field that holds a real newline
- **THEN** the call goes ahead with a warning to write the body to a file and pass `-F body=@<file>`
