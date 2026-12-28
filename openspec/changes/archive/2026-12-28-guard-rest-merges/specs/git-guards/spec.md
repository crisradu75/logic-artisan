# Spec Delta

## ADDED Requirements

### Requirement: A pull request merge through the GitHub API asks first

The guard hooks SHALL ask the user before a `gh api` call whose route or query, written in the command, merges a pull request, queues it to merge, or turns on its auto-merge.

#### Scenario: A merge by route

- **WHEN** an agent runs `gh api` with the method `PUT` on `repos/o/r/pulls/27/merge` or `repos/o/r/pulls/27/merge-async`
- **THEN** the user is asked before it runs

#### Scenario: Turning on auto-merge

- **WHEN** an agent runs `gh api -X PUT repos/o/r/pulls/27/ccr/auto_merge`
- **THEN** the user is asked before it runs

#### Scenario: A merge by GraphQL

- **WHEN** an agent runs `gh api graphql` with a query that calls `mergePullRequest`, `enablePullRequestAutoMerge` or `enqueuePullRequest`
- **THEN** the user is asked before it runs

### Requirement: An API merge asks however it is spelled

The guard hooks SHALL ask before an API merge in every spelling of the command that `gh` accepts for the method and a route written in the command, and when another shell runs it from quoted text.

#### Scenario: The method

- **WHEN** the method of an API merge is written `-X PUT`, `-XPUT`, `-X=PUT`, `-iXPUT`, `-iX PUT`, `--method PUT`, `--method=PUT`, quoted, in lower case or taken from a variable, before or after the route, or before the word `api`
- **THEN** the user is asked before it runs

#### Scenario: The route and the program

- **WHEN** the route is quoted, starts with a slash, is a full URL, or takes the repository or number from a variable or a `{owner}/{repo}` placeholder, or the program is `gh.exe`, or the call stands in backticks or is continued with PowerShell backticks, or a variable holds the route up to the pull request (`$PR_URL/merge`)
- **THEN** the user is asked before it runs

#### Scenario: A wrapped API merge

- **WHEN** an agent runs `bash -c "gh api -X PUT repos/o/r/pulls/27/merge"`
- **THEN** the user is asked before it runs

### Requirement: An API call that merges nothing raises no merge prompt

The guard hooks SHALL raise no merge prompt for a `gh api` call that only reads a merge route, turns auto-merge off, or mentions a merge in text it sends.

#### Scenario: Reading a merge route

- **WHEN** an agent runs `gh api repos/o/r/pulls/27/merge`, with no method or with `-X GET`
- **THEN** no prompt is shown

#### Scenario: Turning off auto-merge

- **WHEN** an agent runs `gh api -X DELETE repos/o/r/pulls/27/ccr/auto_merge`
- **THEN** no prompt is shown

#### Scenario: A body that mentions a merge

- **WHEN** an agent posts a comment through `gh api` whose body names `mergePullRequest` or `gh api -X PUT repos/o/r/pulls/27/merge`
- **THEN** no prompt is shown

### Requirement: The merge override covers an API merge

`ALLOW_PR_MERGE=1` SHALL drop the prompt for every API merge the guard hooks ask about, on the same terms as for `gh pr merge`, and SHALL drop no other prompt.

#### Scenario: An unattended run

- **WHEN** `ALLOW_PR_MERGE=1` is set in the environment, or typed directly before `gh api`, and an agent merges by route, turns on auto-merge or merges by GraphQL
- **THEN** the command runs with no prompt

#### Scenario: A second merge without the prefix

- **WHEN** an agent runs `ALLOW_PR_MERGE=1 gh api -X PUT repos/o/r/pulls/27/merge && gh api -X PUT repos/o/r/pulls/28/merge`
- **THEN** the user is asked before it runs

#### Scenario: A force-push in the same command

- **WHEN** `ALLOW_PR_MERGE=1` is set and one command holds an API merge and a force-push
- **THEN** the merge is not asked about and the force-push still is

### Requirement: A body sent through the GitHub API is read as a gh pr create body

The guard hooks SHALL raise no prompt for a merge or destructive command that a pull request or issue body sent through `gh api` only mentions, wherever they raise none for the same body under `gh pr create`, and SHALL still ask about a command the shell would run.

#### Scenario: A body that describes a force-push

- **WHEN** an agent opens a pull request through `gh api` with a `body="$(cat <<'EOF' ... EOF)"` that describes `git push --force`
- **THEN** no prompt is shown

#### Scenario: A command the shell runs inside the body

- **WHEN** a body sent through `gh api` holds `$(git push --force)` inside double quotes
- **THEN** the user is asked before it runs

#### Scenario: A real merge after the body

- **WHEN** a command sends such a body and then runs an API merge
- **THEN** the user is asked before it runs
