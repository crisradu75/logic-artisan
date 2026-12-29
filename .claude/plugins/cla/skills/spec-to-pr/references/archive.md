# archive — materialize the specs and commit the archive to the PR

The Archive phase's procedure. It moves the change to `openspec/changes/archive/<YYYY-MM-DD>-<change-name>/`, updates `openspec/specs/<capability>/`, and commits both to the same PR so they merge with it. Why it archives while the PR is still open: `design-tradeoffs.md` "Archive".

## 1. Before archiving

**List the capabilities this change modifies now**, while the change dir still exists: `ls openspec/changes/<change-name>/specs/`, held for §3 (on a resume past the archive, list `openspec/changes/archive/<YYYY-MM-DD>-<change-name>/specs/` instead).

Fix what these find in this PR, in the same archive commit:

1. Run `openspec validate <change-name> --strict` and fix what it reports. It fails a MODIFIED block that drops a live scenario and a malformed delta. A MODIFIED heading the live spec does not have only prints an `Archive would refuse this delta` line and exits 0: treat that line as a failure too.
2. If the change retired a script or file, grep `openspec/specs/<capability>/spec.md` for the retired path and fix stale references now.
3. After any hand edit under `openspec/specs/`, run `openspec validate --specs`. A stray second `## Requirements` heading hides every requirement below it while the file still reads fine.
4. If the change retires a spec (`retire_capabilities: true` in its `.openspec.yaml`, or REMOVED blocks for every requirement of a spec), read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/retiring-specs.md` now. Its "Before archiving" traps (prose after the last scenario, bare `### Name` headings, `---` lines, a table in a requirement, a REMOVED heading that is not exact) make archive abort or leave the old text in place with exit 0, so read the archive output for `Warning` lines too.

## 2. Run the archive

Directly, not through `Skill(openspec-archive-change)`:
```
openspec archive <change-name> --yes
```
Post-check: `ls -d openspec/changes/archive/????-??-??-<change-name>/proposal.md` succeeds, `ls openspec/changes/<change-name>/proposal.md` fails. ✓ on both; ⚠ on either false, `openspec archive`'s stderr to the Handoff Issues section. Its unticked-task warning under `--yes` is expected, not blocking.

## 3. Commit the file moves and the spec sync

Stage **one `openspec/specs/<cap>/` per capability §1 listed** — a change can materialize more than one.

**Pre-commit git-state, live-spec and scope checks — all required:**
```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py --expect-branch <branch>
openspec validate --specs
git add openspec/changes/<change-name>/ openspec/changes/archive/<YYYY-MM-DD>-<change-name>/ openspec/specs/<cap1>/ [openspec/specs/<cap2>/ ...]
git diff --name-only --cached
```

**Reading `openspec validate --specs`** (this is the one statement of its outcomes; `multi-pr`'s pre-merge check points here). `--specs`, not `--strict`: archiving rewrites the live specs, which validating the change does not check; §1 already ran `--strict` on the change, and an older live requirement is rewritten only when a change touches it. The exit code alone conflates three outcomes:

- **`✗ spec/<cap>`** → the live set is broken. Halt and ask the user in plain text, or under `--unattended` end with `Stopped: archive — <the ✗ line>`; do not commit. Read the line before blaming this change — an earlier one may have left it.
- **Non-zero with no `✗` line** (`command not found`, `unknown option`) → a tooling fault, not a spec fault. Say so.
- **`No items found to validate.`** → nothing was checked; not a pass. Confirm the `Totals:` line names at least one item; where the repo does not use OpenSpec, say so once and skip.

**Stage the named path groups, never a broad `git add openspec/`** (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md` says why). If a capability's materialization touched spec assets beyond `spec.md`, add those files by name.

Every staged path in `git diff --name-only --cached` must match one of:
- `openspec/changes/<change-name>/...` (deletions — the change dir moves out)
- `openspec/changes/archive/YYYY-MM-DD-<change-name>/...` (additions)
- `openspec/specs/<cap>/spec.md` (materialization), for each capability
- `openspec/specs/<cap>/` other files the materialization touched

**Two-sided scope check:**
- **Over-staged** — any staged path outside that set (another change's dir, anything outside `openspec/`) → halt and ask the user in plain text, or under `--unattended` end with `Stopped: archive — <the stray path>`.
- **Under-staged** — every capability under the change's `specs/` must have its `openspec/specs/<cap>/spec.md` staged. A missing one archives the delta while its live spec is never materialized — silent drift a reject-outside-paths scan cannot see. Stage it and re-run the diff before committing.

**Commit the validated staged set as it stands — do not re-stage.** `openspec archive` already moved the change dir, so a `git add` naming its old path fails with `did not match any files` and takes the commit with it:

```
git commit -m "chore: archive <change-name>"
git push
```

A path you missed is added alone, by name, then the two-sided check runs again: a bare `openspec/` after the check re-sweeps the siblings it exists to catch.

**Push post-check (required),** because a 0-exit push is not enough: a `pre-push` hook can skip the commit and exit 0, the run can drift onto another branch, a detached HEAD can push to a non-PR ref. Two separate calls:
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" pushed --branch <branch>
```
Then read the PR's head: the `sha` of "Read a pull request" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`.
The script must exit 0: it checks that the current branch is `<branch>`, that `HEAD` equals the remote's `refs/heads/<branch>`, and that the branch's configured upstream is that branch on `origin`, and its first line names that sha. The PR's `sha` must equal it, compared in your own context: a commit on the remote branch is not yet proof it is in this PR. GitHub can take a few seconds to move the PR's head, so on a mismatch wait once with `python3 -c "import time; time.sleep(15)"` and read again. Any failing → Archive `⚠ proceeded with issues`, captured for Handoff, and a prominent warning in the report: "archive commit DID NOT REACH the PR — merging the PR will not include the archive". Never mark Archive `✓` on the local file moves or a 0-exit push alone.

The archive commit is not re-reviewed: Revise's cap is spent, and the archive is mechanical.
