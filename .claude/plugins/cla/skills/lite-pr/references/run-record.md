# run-record — the record a lite-pr run leaves

Read at the Record phase. It appends one line to `cla.io/retro/lite-pr-runs.jsonl`, which
`/cla:spec-to-pr-retro` summarises, and commits it on the run's branch.

**Only a run whose pull request is open writes one.** A run that stopped before that writes none and commits none,
because an uncommitted ledger line on the base branch blocks the next `git pull` in a chain, or rides into the next run's commit.

## 1. Build it

Copy the lite-pr example in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`,
re-read now, not from memory. It says what `ts`, `started` and `tokens` hold. `change` is the branch name.
One phase entry each for Plan, Implement, Test, Ship and Review:

| Phase | `warn` when | `skip` when |
|---|---|---|
| Implement | spec validation checked nothing, or the spec proof check found a problem or did not run | |
| Test | the pull request ships a known failing test, or the change touches source and no commands are named | no changed path is source-affecting |
| Review | a blocking finding is still open or deferred, a fix has a surviving mutant, or a reviewer did not review or did not return | |

Anything else is `ok`. A `warn` carries a short `reason`, worded alike from run to run, because the
retro counts equal ones. Review's `findings_by_round` has one entry per review pass: `found` is the
blocking findings after triage, and a second pass carries `"trigger": "protected"`.

## 2. Append it

Pipe it to `python3 ${CLAUDE_PLUGIN_ROOT}/lib/log_run.py lite-pr-runs.jsonl`. **A refusal names every
field that is off: rebuild the record from the example, fix them all, and pipe it again, once.**
Refused again, or any other failure → the stderr line goes in the report and the run finishes.

## 3. Commit it

Skip this when nothing was appended, or when `CLAUDE_RETRO_DIR` is outside the repo. One command per call:

```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py --expect-branch <branch>
git add -- cla.io/retro/lite-pr-runs.jsonl
git commit -m "chore: lite-pr run log"
git push
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" pushed --branch <branch>
```

A non-zero `git_state.py` exit → stage and commit nothing. Run the push in the background as Ship does.
This is the run's last commit, after any `docs: TODO.md` one, and it is not reviewed.

**A bookkeeping failure never fails the run or changes a phase's status, because the pull request is already open and
reviewed.** The report says which part did not happen (not appended, not committed, not pushed) and
why, so a loose line in the checkout is one the user knows about.
