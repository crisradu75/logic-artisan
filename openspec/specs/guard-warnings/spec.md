# guard-warnings Specification

## Purpose

**Serves:** maintainers whose agents run commands and writes in a repo that installs the plugin.

The risky actions the plugin warns about without blocking them, and the local count of how often a guard asks or warns.

## Requirements

### Requirement: A much shorter rewrite of a tracked file warns

The guard hooks SHALL warn, without blocking, when a write replaces a tracked file with a much shorter one.

#### Scenario: A file is rewritten much shorter

- **WHEN** an agent writes a tracked file with far less content than it had
- **THEN** the write goes through with a warning asking what was dropped

### Requirement: Deleting the base of a stacked pull request warns

The guard hooks SHALL warn, without blocking, when `gh pr merge --delete-branch`, or a separate `gh api` call that deletes a branch, would delete a branch that other open pull requests are based on.

#### Scenario: Merging the base of a stacked pull request

- **WHEN** an agent runs `gh pr merge --delete-branch` on a pull request whose branch another open pull request is based on
- **THEN** the merge goes ahead with a warning that the other pull request will be closed

#### Scenario: Deleting the branch through the API

- **WHEN** an agent runs `gh api -X DELETE repos/o/r/git/refs/heads/feature/x`, in any spelling the merge guard reads, and an open pull request is based on `feature/x`
- **THEN** the call goes ahead with the same warning, naming that pull request

#### Scenario: Another API call

- **WHEN** an agent reads a branch through `gh api`, or deletes a tag or a comment
- **THEN** no warning is shown

### Requirement: A commit that may include a stray scratch file warns

The guard hooks SHALL warn, without blocking, when a commit may pick up a stray scratch file in the repo root.

#### Scenario: A scratch file sits untracked in the repo root

- **WHEN** an agent stages or commits while an untracked file with a scratch-like name sits in the repo root
- **THEN** the command goes ahead with a warning naming the file

### Requirement: A dated comment warns

The guard hooks SHALL warn, without blocking, when a write adds a Python or shell comment that carries a date.

#### Scenario: A comment with a date

- **WHEN** an agent writes a Python or shell file with a comment that holds a date
- **THEN** the write goes through with a warning quoting the comment

#### Scenario: A comment line millions of characters long

- **WHEN** an agent writes a Python file with a single comment line of millions of `#` characters
- **THEN** the check finishes within seconds, before the hook's time limit, and the write goes through

### Requirement: A heredoc holding an escape the shell would change warns

The guard hooks SHALL warn, without blocking, when a shell command's heredoc holds a backslash escape that the shell would change before the program reads it.

#### Scenario: A backslash n in a heredoc

- **WHEN** an agent runs a command whose heredoc writes `\n` inside a string
- **THEN** the command runs with a warning naming the escape

### Requirement: A subagent dispatch without a model warns

The guard hooks SHALL warn, without blocking, when an agent dispatches a subagent without naming the model it runs on.

#### Scenario: A dispatch with no model

- **WHEN** an agent dispatches a subagent and passes no model
- **THEN** the subagent starts, and the agent is warned that it runs on an unplanned model

#### Scenario: A dispatch that names its model

- **WHEN** an agent dispatches a subagent and names its model
- **THEN** no warning is shown

### Requirement: A subagent prompt holding diff text warns

The guard hooks SHALL warn, without blocking, when a subagent's prompt holds pasted diff text, a line starting `diff --git `, rather than the path of a diff file.

#### Scenario: Diff text pasted into a prompt

- **WHEN** an agent dispatches a subagent whose prompt holds a pasted diff
- **THEN** the subagent starts, and the agent is told to pass a diff file's path instead

#### Scenario: A prompt that names a diff file

- **WHEN** the prompt names the absolute path of a diff file and mentions the diff header only in a sentence
- **THEN** no warning is shown

### Requirement: A review brief that says no area is protected warns

The guard hooks SHALL warn, without blocking, when a subagent's prompt fills its protected-areas slot with `(none recorded)`.

#### Scenario: The protected-areas slot left as none recorded

- **WHEN** an agent dispatches a review whose brief reads "touches a protected area ((none recorded))"
- **THEN** the review starts, and the agent is told to fill the slot with the protected areas or the default-list line

#### Scenario: Another slot left as none recorded

- **WHEN** a brief fills its protected-areas slot and says `(none recorded)` only for a formula set
- **THEN** no warning is shown

### Requirement: A doc sweep reply without its footer warns

The guard hooks SHALL warn, without blocking, when a documentation sweeper's completed reply holds no line starting `Scanned:`, and SHALL NOT judge whether the footer's counts are true.

#### Scenario: A sweep reply with no footer

- **WHEN** a documentation sweeper returns "No stale references found." with no `Scanned:` line
- **THEN** the agent sees the reply with a warning that the sweep cannot be told apart from one that searched nothing

#### Scenario: A sweep still running in the background

- **WHEN** the sweeper was launched in the background and has not replied yet
- **THEN** no warning is shown

### Requirement: A fix reply without its fact-corrections field warns

The guard hooks SHALL warn, without blocking, when a subagent whose brief names `Fact corrections:` replies without that field, and SHALL NOT judge whether the field's content is true.

#### Scenario: The field is missing

- **WHEN** a brief asks for `Fact corrections:` and the reply ends without it
- **THEN** the agent sees the reply with a warning that a missing field is not `(none)`

#### Scenario: The field is present

- **WHEN** the reply holds `Fact corrections: (none)`
- **THEN** no warning is shown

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

### Requirement: A merge commit that drops lines the other side added warns

The guard hooks SHALL warn, without blocking, when a commit that concludes a merge would leave out lines the merged-in side added since the merge base, naming each such file and some of its lost lines.

#### Scenario: One side taken whole

- **WHEN** an agent resolves a conflict by taking its own side of a file whole and commits the merge
- **THEN** the commit goes ahead with a warning naming the file and the other side's lines it lacks

#### Scenario: Both sides kept

- **WHEN** the resolution keeps every line the other side added
- **THEN** no warning is shown

#### Scenario: A line replaced on purpose

- **WHEN** the resolution replaces a line the other side added with a different one
- **THEN** the commit goes ahead with a warning naming that line and asking for a deliberate drop to be stated in the commit message

### Requirement: An ask or a warning is counted locally

When a guard asks or warns and the repo the session started in has a `cla.io/` folder, the guard hooks SHALL add one line to a local log there holding the time and the guard's name, and no command text.

#### Scenario: A guard asks

- **WHEN** an agent runs a command a guard asks about
- **THEN** the log gains a line with the time and that guard's name, and nothing of the command

### Requirement: The firing log stays out of git

The guard hooks SHALL keep the firing log where git ignores it without the repo changing its own ignore rules, and SHALL create nothing in a repo that has no `cla.io/` folder.

#### Scenario: Status after a warning

- **WHEN** a guard has warned in a repo that has a `cla.io/` folder
- **THEN** git status shows no new file

### Requirement: A logging failure changes no decision

A guard's block, ask or warning SHALL be the same whether or not the firing log can be written.

#### Scenario: The log cannot be written

- **WHEN** something else sits where the log belongs and a guard asks
- **THEN** the user is asked exactly as they would have been

#### Scenario: The log stalls

- **WHEN** writing the log does not return
- **THEN** the guard gives up on the write and its answer still reaches the user

### Requirement: A stacked pull request check that could not run says so

When a command would delete a branch and the guard hooks cannot find out whether open pull requests are based on it, they SHALL say the stacked pull request check could not run and why, and SHALL let the command go ahead.

#### Scenario: GitHub cannot be read

- **WHEN** `gh` is missing, GitHub refuses or gives an unreadable answer, or the check passes its time limit of 8 seconds in all
- **THEN** the command goes ahead with a "could not check" warning giving the reason

#### Scenario: The branch cannot be told

- **WHEN** the deleted branch is written as a shell variable
- **THEN** the command goes ahead with a "could not check" warning

#### Scenario: Nothing is stacked

- **WHEN** GitHub answers that no open pull request is based on the branch
- **THEN** nothing is shown
