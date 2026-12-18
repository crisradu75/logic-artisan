# A red test gate: labelling, the one rerun, long logs (read when a test fails; "the one fix" is "Fix once, then escalate" and "the HALT" is "Halt on an unresolved failure", both in `SKILL.md`'s Test phase)

Read this when a **test** fails, before spending the one fix. It does not apply to a build or typecheck failure, which keeps "Fix once, then escalate" in `SKILL.md` as written.

## 1. The one rerun

When the log shows no failed assertion, no compiler error and no test error, and names an unreachable network or service (a refused connection, an unresolved host), rerun the failing check once with no edit. A timeout alone is no trigger. Do it at most once per run, before any label, and spend none of the one fix on it. Report it as a suspected flake. Green on the rerun: go on to Ship, and the `Checks:` line says so. Red again: the log is now the one the fix works from, the one fix is still available, and no second rerun happens.

## 2. The label

Judge by reading alone: no extra test run, no stash, no second worktree, no checkout of another branch. A failing test, and every file its code reaches through other modules, whether or not the test names them, is read against the changed paths from the Test phase's opening `git status --porcelain`. When none of those files is in the change, label it `probably already failing on the base branch: <test>`. If the test, or code it reaches even through an untouched module, is a file the change added or edited, there is no label. An untracked folder shows as one `??` path: count every file in it. Count config, fixtures, test data and dependency manifests the test run loads as reached code too. Judge against the change as it stands now, so a fix applied to another failure is included. Reading cannot see every path, so when unsure, leave it unlabelled. Make no edit to fix a labelled test.

## 3. When a failure is labelled

- **Attended:** ask whether to open the pull request with `Known failing before this change: <test>, not fixed here` in its body. Yes: continue to Ship with that line in the body. No: treat the test as an unlabelled failure, so it gets the one fix if that fix is still unspent, then the diagnose offer, then the HALT (no second fix).
- **Run with `--unattended`:** halt without opening a pull request, with `Stopped: known failing — <test>`, which names the labelled test. An unattended run never ships a red gate.

With a labelled and an unlabelled failure in one run, the one fix goes to the unlabelled one first, then the ask or the halt for the labelled one. A labelled test is not sent to `/cla:diagnose`; a red rerun of the unlabelled one returns to the one fix and its normal escalation (`diagnose-escalation.md`).

## 4. A long log

For a long log, read the first error and the final summary rather than the whole log.
