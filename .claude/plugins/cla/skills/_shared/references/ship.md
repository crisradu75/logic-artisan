# ship — commit, push, open PR

The Ship phase's procedure. **Run inline**: stage, commit, push and open the PR yourself, one base command per Bash call so the allowlist matches, because handing the commit to another skill costs turns and writes commit and PR text nobody reads.

## 1. Branch preflight

Run the check, then act on its exit code and first line (it names the mode: `on-branch`, `create` or `rename`):
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" preflight --branch <branch> --base <base-branch>
```
**In a stacked chain** (`--pr-base` passed) add `--pr-base <pr-base>` and keep `--base` as the repo's default branch, because passing the parent as `--base` would let it approve renaming the default branch; step 4 then passes `--base <pr-base>`. First match wins:

- **Exit 2, any mode** → the remote or git could not answer. Never create a branch on an unanswered question: `warn`, and **Ship, Revise and Archive all become `skip`** (no PR will open).
- **Exit 1 with a `no-upstream`, `upstream-missing` or `upstream-not-remote` line** → STOP and surface it: the parent is not on the remote, so the child's PR base would not resolve.
- **`OK preflight on-branch`** → skip the checkout; stage directly.
- **`create`**: exit 0 → `git pull` (so the branch is not cut from a stale base), then `git checkout -b <branch>`. Exit 1 → the branch already exists: `warn`, name `<branch>-<today's date>` to rerun with, and Ship, Revise and Archive become `skip`. If the only line is `remote-tracking`, name `git fetch --prune origin` as the fix before a rerun.
- **`rename`**: only a fresh branch with nothing on it yet is renamed: the check requires zero commits ahead of the branch it is cut from (`<pr-base>` when stacked, else `<base-branch>`; `origin/<cut-from>..HEAD` empty), so no commits are lost or carried into this PR. Exit 0 → `git branch -m <branch>` and continue as on-branch. Exit 1 → fail loudly, on any of its refusals: commits ahead of the cut-from branch, a HEAD that does not contain it (`not-cut-from`), a detached HEAD (`detached`, no branch to rename), or the default branch or the parent itself (`on-base`), which is never renamed. `ship_check.py`'s `preflight` docstring lists them.

**Branch name.** Use `<branch>`. A change name long enough to read awkwardly in `git log --oneline` may be shortened to a form that keeps a recognizable hint of the change. Do not pause to confirm a branch name.

## 2. Pre-commit git-state check

```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py --expect-branch <branch>
```
Exit 0 → proceed. Exit 2 (in-progress git op) or 3 (wrong branch) → halt and surface. Resolving it: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md`.

## 2a. Pre-staging hygiene — debug tags, then scratch artifacts

**`grep -rn "\[DEBUG-" <the paths about to be staged>` must return nothing; remove any tagged line before staging.** It is `/cla:diagnose`'s instrumentation tag, which only an interrupted run leaks this far. The pattern also lives in `${CLAUDE_PLUGIN_ROOT}/skills/diagnose/SKILL.md` Phase 6 and in the guard hook `${CLAUDE_PLUGIN_ROOT}/hooks/ask-staged-debug-tag.py`; a rename must touch all three, or this grep searches for a string nothing writes.

Then scan the untracked (`??`) entries of `git status --porcelain` for a stray scratch artifact: a background agent's tool-redirect bug can write a mangled, extension-bearing filename into the repo root instead of the scratchpad. It sits at the repo root (no `/` in the path) AND contains a substring characteristic of a scratch/temp-dir path. Read its first lines to confirm (typically a `git diff` dump), then `rm "<path>"` before staging rather than folding it into the commit. Run the scan even when Implement's delegate reported success, since the delegate is what writes such a file.

## 2b. Every measurement this change asserts names the command that produced it

For each measurement the change asserts — a count, a coverage figure, "measured", "verified", "zero X", any number offered as fact, in the diff or in the message — one trailer line goes at the end of the commit message:

```
Measured-by: <the exact command, runnable as written> — <the claim it produced>
```

The command is a real invocation a reader can re-run, not "the test suite". A claim you cannot pair with a runnable command has two exits, both edits: **run the command now, or delete the claim** and restate it as the reasoning it is ("expected", "by inspection"). A change asserting no measurement carries no trailer — never `Measured-by: none`, which certifies a check nobody ran.

**A measurement holds only for the tree and conditions that produced it.** A pair asserting sameness — "unchanged", "same counts", "no regression" — must come from one tree, and the trailer must name it. A number measured earlier, or on one platform or shell, is not current or general: run it again, or name the conditions. A before/after delta names both trees.

**The trigger is a claim this change asserts, not a check that ran.** The standing pre-PR gates (the suite, the linters, the conformance scripts) earn no trailer; their outcome goes in the PR body's `Checks:` line. The PR body follows the same rule: a measurement added to it names its command, or is not asserted there.

## 3. Stage, commit, push

Stage named paths only (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md` says why): the change directory and each source directory the change touched (from `git status --porcelain` or the tasks.md file list), e.g. in a monorepo:
```
git add openspec/changes/<change-name>/ apps/<app>/src/ packages/<package>/src/
git commit -m "feat: <change-name>"
git push -u origin <branch>
```
Add any other legitimately touched file by name on the same line — a stylesheet, a smoke script, a config file, root `TODO.md`, or for a `.claude/`-meta change the harness files it edited **inside this repo** (never a path in the installed plugin tree, a version-keyed cache an update replaces).

**A message with trailers goes in a file** outside the working tree (the session scratchpad), committed with `git commit -F <file>` in place of the `-m` line above, because a multi-line `-m` does not match the permission allowlist and `guard-bash-text` warns about it. The trailers are the message's last paragraph, and the session-attribution lines go directly under the last `Measured-by:` line, with no blank line:

```
feat: <change-name>

Measured-by: <command> — <claim>
Measured-by: <command> — <claim>
Co-Authored-By: <name> <<email>>
Claude-Session: <session URL>
```

When the change asserts no measurement, the `-m` line above is enough. **Git parses trailers from the last paragraph only, and every line in it must be `key: value`.** One line without that shape, or a blank line, drops every trailer — the usual offender is a bare `Closes #199`: write `Closes: #199`, or put it (and any body) in its own paragraph above the trailers.

**Check that it parsed, before you push.** The `Measured-by:` lines you wrote and the trailers git's parser sees must agree:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" trailers
```

Exit 0 passes, `0` and `0` included. Exit 1 means the block is split: `git commit --amend` before pushing. Exit 2 means it could not read the commit: fix that before pushing. Nothing else reports a split block — `git log --grep` still finds it.

**Run the push with `run_in_background`, once the trailer check above agrees.** The `git push` line in the block at the top of this step is that push. A pre-push hook can run for minutes. The harness moves a foreground Bash call past 120 s to the background, and that call returns no exit code. Wait for the completion notice, then read the exit code.

**Then check the remote head**, once the push has exited 0:

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" pushed --branch <branch>
```

It requires the current branch to be `<branch>`, `HEAD` to equal the remote's `refs/heads/<branch>`, and the branch's configured upstream to be that branch on `origin`. The push exiting non-zero or with no exit code, or this check exiting anything but 0: report `push not verified` and STOP before step 4. Do not retry the push blindly; a rejected or half-run hook needs a look first.

## 4. Open the PR

Use "Resolve the repository" and then "Open a pull request" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`, with `<base>` = `<base-branch>` and the title `feat: <change-name>`. The body file holds one line, with no Markdown header:
```
Closes openspec/changes/<change-name>/. Checks: build + lint passed. Risk: <level> — <reason>; reviewers: <list>.
```

**Stacked chains only** (`--pr-base` passed) — two things change. `<base>` is `<pr-base>`, because against the default branch the PR would show the whole parent chain in its diff. And the body names the parent, whose number "Find a branch's pull request" gives for `<pr-base>` with `-f state=open`; when that lookup could not check or finds none, open the PR with `Stacked on <pr-base>.` in place of the number and record a Handoff Issue:

```
Stacked on #<parent-PR-number>. Closes openspec/changes/<change-name>/. Checks: build + lint passed. Risk: <level> — <reason>; reviewers: <list>.
```

The `Checks:` clause names the checks Test actually ran (`build + lint + test passed.`, `build + lint passed.`, `skipped (docs-only).`). The `Risk:` clause is your call from the diff: the level, the signal behind it, and the reviewers the review-sizing table gives for it. The table is "Review sizing by risk" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`. Unsure means high. Revise round 1 reads this clause. No Summary section, no Test-plan checklist.

**Post-check:** the answer names a number and `state` `open` → ✓; hold the number and the link for Handoff. A call that failed, or whose answer was lost and could not be looked up → ⚠, and Revise becomes `skip` (no PR to review).
