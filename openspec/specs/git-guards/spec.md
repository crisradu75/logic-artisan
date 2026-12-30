# git-guards Specification

## Purpose

**Serves:** maintainers whose agents run git commands and pushes in a repo that installs the plugin.

When a git command asks first, and when a push to the default branch, or one that deletes or moves a tag on the remote, is refused.

## Requirements

### Requirement: A force-push, hard reset or forced branch delete asks first

The guard hooks SHALL ask the user before a force-push, a hard reset, or a forced branch delete.

#### Scenario: A force-push

- **WHEN** an agent runs `git push --force`
- **THEN** the user is asked before it runs

#### Scenario: A hard reset

- **WHEN** an agent runs `git reset --hard`
- **THEN** the user is asked before it runs

#### Scenario: A forced branch delete

- **WHEN** an agent runs `git branch -D feature/x`
- **THEN** the user is asked before it runs

### Requirement: A pull request merge asks first

The guard hooks SHALL ask the user before `gh pr merge`, and setting `ALLOW_PR_MERGE=1` SHALL drop only this prompt.

#### Scenario: A merge

- **WHEN** an agent runs `gh pr merge 27 --squash`
- **THEN** the user is asked before it runs

#### Scenario: The merge-only override

- **WHEN** `ALLOW_PR_MERGE=1` is set and the same command also holds a force-push
- **THEN** the merge is not asked about and the force-push still is

### Requirement: Discarding uncommitted work asks first

The guard hooks SHALL ask the user before a checkout, restore, forced switch (`switch -f`) or clean that would discard uncommitted work in the directory it runs in, moved by its `git -C`; under `--git-dir`, `--work-tree`, `GIT_DIR` or `GIT_WORK_TREE` they SHALL check the current directory instead. A redirection or a comment SHALL NOT count as a path, and they SHALL ask when they cannot tell where a redirection's target ends.

#### Scenario: A checkout over a modified file

- **WHEN** an agent runs `git checkout <path>` on a path with uncommitted changes
- **THEN** the user is asked before it runs

#### Scenario: A clean in another repository

- **WHEN** an agent runs `git -C ../other clean -fd 2>/dev/null` and only `../other` holds untracked files
- **THEN** the user is asked before it runs

#### Scenario: A checkout on a clean tree

- **WHEN** an agent runs `git checkout <path>` with no uncommitted changes to lose
- **THEN** no prompt is shown

### Requirement: A stash during an unfinished merge asks first

The guard hooks SHALL ask the user before a `git stash` that saves work while a merge, cherry-pick or revert is in progress.

#### Scenario: A stash in the middle of a merge

- **WHEN** an agent runs `git stash` while a merge is in progress
- **THEN** the user is asked before it runs

#### Scenario: A stash with nothing in progress

- **WHEN** an agent runs `git stash` and no merge, cherry-pick or revert is in progress
- **THEN** no prompt is shown

### Requirement: One override silences every git prompt

Setting `ALLOW_DESTRUCTIVE_GIT=1` SHALL drop every prompt the guard hooks raise before a destructive git command, the pull request merge prompt included.

#### Scenario: The broad override

- **WHEN** `ALLOW_DESTRUCTIVE_GIT=1` is set and an agent runs `git push --force`
- **THEN** the command runs with no prompt

### Requirement: A push that skips the pre-push guard asks first

The guard hooks SHALL ask the user before a `git push` that skips the `pre-push` guard, by `--no-verify`, a different `core.hooksPath`, or `ALLOW_PUSH_TO_MAIN=1` or `ALLOW_TAG_REWRITE=1` typed into the command, in shell or PowerShell `$env:` form.

#### Scenario: A push with no-verify

- **WHEN** an agent runs `git push --no-verify origin main`
- **THEN** the user is asked before it runs

#### Scenario: An ordinary push

- **WHEN** an agent runs `git push origin feature/x`
- **THEN** no prompt about the pre-push guard is shown

#### Scenario: A push carrying the tag override

- **WHEN** an agent runs `ALLOW_TAG_REWRITE=1 git push origin :refs/tags/v1` or `$env:ALLOW_TAG_REWRITE='1'; git push origin v1`
- **THEN** the user is asked before it runs

### Requirement: Direct pushes to main are refused

The plugin SHALL ship a git `pre-push` hook that, once copied into a clone's `.git/hooks/`, refuses any push that updates or deletes `main` or `master` on the remote, from any tool and however the push names its commit, unless `ALLOW_PUSH_TO_MAIN=1` is set; a deletion git does not report to the hook, as in a mirror push, is outside what it can refuse.

#### Scenario: Pushing to main

- **WHEN** a push from a clone with the hook installed would update the remote's `main`
- **THEN** git refuses the push and suggests a branch and a pull request

#### Scenario: A commit named by words of its message

- **WHEN** a push from a clone with the hook installed is `git push origin 'HEAD^{/fix the bug}:refs/heads/main'`
- **THEN** git refuses the push and the remote's `main` stays where it was

#### Scenario: An emergency override

- **WHEN** the push is run with `ALLOW_PUSH_TO_MAIN=1`
- **THEN** the push goes through

### Requirement: A push the hook cannot read is refused

The `pre-push` hook SHALL refuse a push, saying that it cannot read it, when what git reports for a ref lacks an object name or a full remote ref.

#### Scenario: A report with a missing field

- **WHEN** the hook is handed a line that ends after the remote ref
- **THEN** the push is refused, whichever branch it targets

### Requirement: A push to the remote's own default branch is refused

The `pre-push` hook SHALL also refuse a push that updates or deletes the branch the remote names as its default, whatever its name, unless `ALLOW_PUSH_TO_MAIN=1` is set; a deletion git does not report to the hook, as in a mirror push, is outside what it can refuse.

#### Scenario: A default branch that is not main

- **WHEN** the remote's default branch is `develop` and a push would update it
- **THEN** git refuses the push

#### Scenario: A remote with no recorded default

- **WHEN** the remote has no recorded default branch and a push would update `develop`
- **THEN** the push goes through, while a push to `main` is still refused

### Requirement: A broad git add that would stage untracked files asks first

The guard hooks SHALL ask the user before a `git add` of the current directory, the repo root or a bare `openspec/` (`-A`, `--all`, `.`, `:/` or `*`) when it would stage untracked files, naming up to ten of them, and SHALL stay silent when it would stage none or cannot check.

#### Scenario: A broad add over an untracked file

- **WHEN** an agent runs `git add -A` and an untracked file `notes.tmp` is in the tree
- **THEN** the user is asked before it runs, and the prompt names `notes.tmp`

#### Scenario: A broad add over tracked changes only

- **WHEN** an agent runs `git add .` and the only changes are to tracked files
- **THEN** no prompt is shown

#### Scenario: An add of named paths

- **WHEN** an agent runs `git add -A src/app.py` or `git add -u`
- **THEN** no prompt is shown

### Requirement: A rebase of pushed commits asks first

The guard hooks SHALL ask the user before a `git rebase` that would rewrite a commit already on a remote-tracking branch, and SHALL stay silent for a rebase of local-only commits, for continuing, skipping or aborting a rebase under way, and when git refuses the check.

#### Scenario: A rebase of a pushed branch onto main

- **WHEN** an agent runs `git rebase main` on a branch whose commits are on `origin/feat`
- **THEN** the user is asked before it runs

#### Scenario: A rebase of local commits

- **WHEN** an agent runs `git rebase origin/feat` and only unpushed commits would move
- **THEN** no prompt is shown

#### Scenario: Continuing a rebase

- **WHEN** an agent runs `git rebase --continue`
- **THEN** no prompt is shown

### Requirement: A branch reset that would orphan commits asks first

The guard hooks SHALL ask the user before `git switch -C` or `git checkout -B` resets an existing branch holding commits that no other branch, tag, remote-tracking branch or the start point reaches, and SHALL stay silent when the branch is new or nothing would be orphaned.

#### Scenario: A reset of a branch with a commit nowhere else

- **WHEN** an agent runs `git switch -C topic` and `topic` holds a commit no other ref reaches
- **THEN** the user is asked before it runs

#### Scenario: Creating a branch

- **WHEN** an agent runs `git switch -C topic` and no branch `topic` exists
- **THEN** no prompt is shown

### Requirement: A merging branch change over staged work asks first

The guard hooks SHALL ask the user before a `git switch` or `git checkout` with `-m`, `--merge` or `--conflict` while changes are staged, and SHALL stay silent when nothing is staged.

#### Scenario: A merging switch with a staged change

- **WHEN** an agent runs `git switch -m main` with a staged change
- **THEN** the user is asked before it runs

#### Scenario: A merging switch with unstaged changes only

- **WHEN** an agent runs `git switch -m main` and its changes are unstaged
- **THEN** no prompt is shown

### Requirement: A git check that could not run asks first

The guard hooks SHALL ask the user, saying that the check could not run and why, before a rebase, a `git pull` that rebases or may rebase, a branch reset, a merging branch change, a checkout, restore, `switch -f` or clean that can discard work, or a `git stash` that saves, when git cannot be started, does not answer in time or would run in a directory they cannot find. They SHALL stay silent for a rebase, pull or branch change under `--git-dir`, `--work-tree`, `GIT_DIR` or `GIT_WORK_TREE`.

#### Scenario: A rebase on a machine too slow to check

- **WHEN** an agent runs `git rebase main` and the guard's git calls run out of time
- **THEN** the user is asked before it runs, and is told the check could not run and why

#### Scenario: A directory the guard cannot find

- **WHEN** an agent runs `git -C "$REPO" rebase main`
- **THEN** the user is asked before it runs, and is told which directory the guard could not find

#### Scenario: A command that needs no check

- **WHEN** an agent runs `git rebase --continue` and git does not answer in time
- **THEN** no prompt is shown

### Requirement: A directory only the shell can work out asks first

The guard hooks SHALL ask the user, saying that the check could not run, before a git command they need to check whose `git -C` directory holds a shell variable, a command substitution, a leading `~`, an unquoted glob or, on Windows, a cmd `%NAME%` or loop variable such as `%i`.

#### Scenario: A directory only the shell can work out

- **WHEN** an agent runs `git -C repo*/.. clean -fd`, or on Windows `git -C "%REPO%/.." clean -fd`
- **THEN** the user is asked before it runs, whatever the guard's own directory holds

#### Scenario: A quoted glob character

- **WHEN** an agent runs `git -C "app[1]" checkout main`, and that directory exists with nothing to lose
- **THEN** no prompt is shown

### Requirement: A file named by a drive path is checked where it points

On Windows, the guard hooks SHALL check a file that a checkout, restore or clean names as `/c/<path>` or `/cygdrive/c/<path>`, for any drive letter, on the drive it stands for when it does not exist as written, and SHALL ask the user, saying that the check could not run and why, when it does not exist there either.

#### Scenario: A modified file by drive path

- **WHEN** an agent on Windows runs `git checkout -- /c/repo/f.txt` in `C:/repo`, and `C:/repo/f.txt` has uncommitted changes
- **THEN** the user is asked before it runs

#### Scenario: A file by drive path that maps nowhere

- **WHEN** an agent on Windows runs `git restore /c/repo/gone.txt` and there is no `C:/repo/gone.txt`
- **THEN** the user is asked, and is told the path could not be found

### Requirement: A file under another Git Bash mount asks first

On Windows, the guard hooks SHALL ask the user, saying that the check could not run and why, before a checkout, restore or clean of a file named by any other path that starts with `/` and does not exist as written.

#### Scenario: A file under /tmp

- **WHEN** an agent on Windows runs `git checkout -- /tmp/repo/f.txt` and that path does not exist as written
- **THEN** the user is asked, and is told the path could not be found

### Requirement: A Git Bash drive path is checked where it points

On Windows, the guard hooks SHALL check a `git -C /c/<path>`, `/c` or `/cygdrive/c/<path>`, for any drive letter, in the drive directory it stands for, when the path is no directory as written and that drive directory exists, and SHALL otherwise treat it as written.

#### Scenario: A harmless command by drive path

- **WHEN** an agent on Windows runs `git -C /c/repo checkout main`, and `C:/repo` exists with no uncommitted changes to lose
- **THEN** no prompt is shown

#### Scenario: A rebase by drive path

- **WHEN** an agent on Windows runs `git -C /c/repo rebase main`, and the branch checked out in `C:/repo` has commits on `origin/feat`
- **THEN** the user is asked before it runs, because the commits are pushed

#### Scenario: A drive path that maps nowhere

- **WHEN** an agent on Windows runs `git -C /z/repo rebase main` and there is no `Z:/repo`
- **THEN** the user is asked, and is told the directory could not be found

### Requirement: A rebasing pull of pushed commits asks first

The guard hooks SHALL ask the user before a `git pull` that rebases, by its own option or by the repository's settings, when the commits it would rewrite include one already on a remote-tracking branch, and SHALL stay silent for a pull that merges, one that moves only local commits, and when git refuses the check.

#### Scenario: Pulling main into a pushed branch with rebase

- **WHEN** an agent runs `git pull --rebase origin main` on a branch whose commits are on `origin/feat`
- **THEN** the user is asked before it runs

#### Scenario: Pulling a branch's own upstream with rebase

- **WHEN** an agent runs `git pull --rebase` and only unpushed commits would move
- **THEN** no prompt is shown

#### Scenario: A merging pull

- **WHEN** an agent runs `git pull --no-rebase origin main`
- **THEN** no prompt is shown

### Requirement: A commit message carrying Measured-by none is refused

The guard hooks SHALL refuse a `git commit` whose message holds a `Measured-by: none` trailer, and SHALL stay silent for a line that only mentions it.

#### Scenario: A none trailer

- **WHEN** an agent commits with a `Measured-by: none` trailer
- **THEN** the commit is refused

#### Scenario: A line that mentions the trailer

- **WHEN** a message says "never Measured-by: none" mid-line
- **THEN** no prompt is shown

### Requirement: An empty review-round commit is refused

The guard hooks SHALL refuse `git commit --allow-empty` with a review-round subject, and SHALL only warn on any other `--allow-empty`.

#### Scenario: An empty review-round commit

- **WHEN** an agent runs `git commit --allow-empty -m "fix: review round 2"`
- **THEN** the commit is refused

#### Scenario: Another empty commit

- **WHEN** an agent runs `git commit --allow-empty -m "chore: init"`
- **THEN** a warning is shown and the commit runs

### Requirement: A commit that would add a debug tag asks first

The guard hooks SHALL ask before a `git commit` that would add a line holding a `/cla:diagnose` debug tag, and SHALL stay silent when no such line is added or the check cannot run.

#### Scenario: A staged debug tag

- **WHEN** an agent commits a staged diff that adds a line with a debug tag
- **THEN** the user is asked before it runs

#### Scenario: No tag added

- **WHEN** the staged diff adds no debug tag
- **THEN** no prompt is shown

### Requirement: A destructive git command run through a shell wrapper asks first

The guard hooks SHALL ask the user before a git command they would ask about when that command is handed to another shell as text, by `bash -c`, `sh -c`, `zsh -c`, `eval`, `pwsh -Command`, `Invoke-Expression` or `cmd /c`, and SHALL stay silent when the wrapped command is one they would not ask about. A redirection that follows the wrapped command SHALL NOT count as part of it.

#### Scenario: A force-push inside bash -c

- **WHEN** an agent runs `bash -c "git push -f origin x"`
- **THEN** the user is asked before it runs

#### Scenario: A wrapped clean with a redirection after it

- **WHEN** an agent runs `bash -c "git clean -fd" > out.log` in a repository that holds untracked files
- **THEN** the user is asked before it runs

#### Scenario: A harmless wrapped command

- **WHEN** an agent runs `bash -c "git status"` or `eval "$(ssh-agent)"`
- **THEN** no prompt is shown

### Requirement: A quote inside text does not hide the command after it

The guard hooks SHALL check a command that follows an apostrophe or an escaped quote standing as plain text, in a double-quoted string, an `$'...'` string, a comment, a heredoc, a PowerShell here-string or outside quotes, or a string inside a quoted `$(...)`, as they check it without that quote, and SHALL NOT treat text that stays inside quotes as a command because of it.

#### Scenario: A merge after a comment with an apostrophe

- **WHEN** an agent runs `gh pr comment 27 --body "It's ready" && gh pr merge 27 --subject 'x'`
- **THEN** the user is asked before it runs

#### Scenario: A force-push inside a quoted substitution

- **WHEN** an agent runs `out="$(cd "$HOME" && git push --force origin x)"`
- **THEN** the user is asked before it runs

#### Scenario: A message that names a force-push

- **WHEN** an agent runs `git commit -m "don't git push --force" && echo 'x'`
- **THEN** no prompt is shown

### Requirement: A git subcommand or flag from an unresolved expansion asks first

The guard hooks SHALL read a git subcommand, or a push, reset or branch option, that is quoted, or that a variable assigned a plain value in the same command supplies, as its value, and SHALL ask the user when the subcommand, an option whose literal start is `-`, or an unquoted option of a push, reset or branch before its first operand comes from an expansion they cannot resolve.

#### Scenario: A subcommand from a variable

- **WHEN** an agent runs `X=push; git $X -f origin x`, or `git $SUB -f origin x` where nothing in the command sets `SUB`
- **THEN** the user is asked before it runs

#### Scenario: A quoted or partly expanded force flag

- **WHEN** an agent runs `git push "-f" origin x`, or `git push --force$X origin x` where nothing in the command sets `X`
- **THEN** the user is asked before it runs

#### Scenario: A branch name from a variable

- **WHEN** an agent runs `git push origin "$BRANCH"`
- **THEN** no prompt is shown

### Requirement: A long command is read within the guard's time

The guard hooks SHALL finish reading any command up to the dispatcher's scan limit well inside the hook handler's timeout, and SHALL ask the user when a command needs more reading than they allow, rather than run into the timeout, which lets the call run unchecked.

#### Scenario: A long run of shell wrappers

- **WHEN** an agent runs a command of hundreds of thousands of characters of repeated `eval` words followed by `git push -f origin x`
- **THEN** the user is asked before it runs, within two seconds of the guard's processing time

### Requirement: A mirror push asks first

The guard hooks SHALL ask the user before a `git push --mirror`, which can delete remote branches and tags that the `pre-push` guard is never asked about, and SHALL NOT ask about `--mirror` on any other git command.

#### Scenario: A mirror push

- **WHEN** an agent runs `git push --mirror origin` or `bash -c "git push --mirror"`
- **THEN** the user is asked before it runs

#### Scenario: A mirror clone

- **WHEN** an agent runs `git clone --mirror https://example.com/x.git`
- **THEN** no prompt is shown

### Requirement: A push that deletes or moves a tag on the remote is refused

The `pre-push` hook SHALL refuse a push that deletes a tag on the remote or points a tag the remote already has at a different object, naming the `ALLOW_TAG_REWRITE=1` override in its message, SHALL let a push that creates a new tag through, and setting `ALLOW_TAG_REWRITE=1` SHALL lift only this refusal; a deletion git does not report to the hook, as in a mirror push, is outside what it can refuse.

#### Scenario: Deleting a tag

- **WHEN** a push from a clone with the hook installed would delete a tag on the remote
- **THEN** git refuses the push and the message names `ALLOW_TAG_REWRITE=1`

#### Scenario: Moving a tag

- **WHEN** a forced push would point a tag the remote already has at another commit or tag object
- **THEN** git refuses the push and the remote tag stays where it was, also when the commit is named by words of its message

#### Scenario: A new tag

- **WHEN** a push creates a tag the remote does not have
- **THEN** the push goes through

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
