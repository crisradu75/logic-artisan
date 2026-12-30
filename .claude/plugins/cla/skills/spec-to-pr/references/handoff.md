# handoff — terminal report, PR-body mirror, TODO.md, run record

The Handoff phase's procedure. Why its gates are shaped as they are: `design-tradeoffs.md` "Handoff".

## 1. Emit the terminal report inline

From your working memory of each phase, as rendered Markdown in the assistant turn, where the user reads it; a report left in a file is easy to miss. Sections in this order, "(none)" under an empty one:

- First, only under `--unattended` when the run ended at a stop: its `Stopped: <point> — <reason>` line (`SKILL.md`, "Interface"); the sections below then cover the phases that ran.
- Header: `## <change-name> — workflow complete` (`… completed with issues` if any phase is `warn` or `fail`).
- PR URL + branch + mode + caps. When `<inherits>` was non-empty: one verdict line per supplied entry, `HONOURED` ones included, here ahead of the phase table, even on a resumed run that skipped Review.
- Phases table: one row per phase — glyph (`✓` / `⚠` / `✗` / `–`), phase name, the one-line summary you held for it.
- **The Test row names the full gate's commit** under `Full gate: final-commit-only`: `full gate: green on <sha>` or `full gate: red on <sha>` when the post-Archive run happened, else `full gate: skipped (<reason>)`, so a chain's merge step can read it. It is the `<sha>` the run passed or failed on, so it is written before this phase's own commits. The merge-line gating (§4) is unchanged.
- **The Test row carries each `confirmed cause:` line** a `/cla:diagnose` escalation reported, word for word, because Ship's subject-only commit has no room for it; §2 also puts it in the PR body, so it outlives this report.
- **The Revise row says what base drift did:** merged (with each resolved conflicted file), merged locally, not pushed, no overlapping change found, not checked (review skipped, a stacked child, or the fetch, compare or git state check failed, and why), or found but not merged (and why).
- Counts at a glance: the ✓/⚠/✗/– tally; Critical/Important/Suggestion remaining; failing test names, if any.
- Issues encountered: every `warn`/`fail` outcome from any phase, and each `Scope finding:` line an unattended scope-split ask produced. Also, always when they apply: a missing, unreadable or unknown-level `Risk:` line treated as high, and each Revise round whose fixes were not reviewed again. When `--skip-review` or `--pr-rounds 0` skipped the docs currency check (`revise.md`, "Docs currency"; where it applies), state that docs currency was not checked.
- **Deferred Known Issues:** every Critical/Important Revise finding triaged Deferred-Known-Issue, each with its one-line rationale, **split into three named subsections, always, even when empty:**

  ```
  **Blocked on a missing artifact** — cannot be resolved now; name the artifact.
  **Trigger condition not yet fired** — the case it guards has not arisen yet.
  **Skipped** — no reason above applies.
  ```

  The first two are legitimate holds; **a non-empty `Skipped` fails Handoff**, because it is a fix nobody did. Keep the headings verbatim so the check is a grep.
- **Rejected remedies, still open:** every Critical/Important finding a fix delegate rejected **citing the remedy** that the run did not close — one line each: the finding and the delegate's reason. Not a Deferred Known Issue (nobody chose to defer it) and not Suggestion residue: a live defect whose obvious fix was rejected. A finding closed by disproof does not appear here.
- Deferred to TODO.md: Suggestion-level residue, every finding the Stakes filter judged non-blocking, plus any cap-exhausted untriaged residue.
- Next steps for you (§4).

## 2. Keep the PR body current, then mirror the issues

**When a Revise fix round ran,** check that the PR body still describes the branch as it is now and that its `Risk:` and `Checks:` clauses are current, because the fix rounds may have changed both. Update only those two clauses within the one-liner (`Risk: <level> — <reason>; reviewers: <list>.`, the format `revise.md` reads). Keep the rest of the one-liner verbatim, including any "Stacked on #N." and "Closes openspec/changes/<name>/.", and add no log of the review.

**A `confirmed cause:` line from Test goes in the body too**, word for word, after the `Risk:` clause (one `Confirmed cause: <sentence>.` for each such line), because neither the subject-only commit nor this session's report reaches whoever reads the PR later. **Every body here is written to the fixed file below with the Write tool and sent from it, never inline,** because causes and issues are copied word for word and a backtick or `$` in one would run as a shell command.

**How it is sent:** "Change a pull request's description" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`. Read the current description first; if it cannot be read, leave it as it is and report the change you did not make in Issues. The fixed file is `temp/spec-to-pr-issues-<change-name>.md`, overwritten on a re-run.

With issues or rejected remedies, mirror them, "Rejected remedies, still open" first (one line per finding with the delegate's reason, the most severe thing the body carries):
- **Few short issues:** the file holds `[Stacked on #<parent>. ]Closes openspec/changes/<name>/. Checks: <the checks that ran>. Risk: <level> — <reason>; reviewers: <list>. Known issues: <comma-separated brief list>.`, only when there is no confirmed cause.
- **Long or multi-line, or any confirmed cause:** the file holds the one-liner as refreshed above, keeping its refreshed `Risk:` and `Checks:` clauses and any `Confirmed cause:` sentence, plus a `## Known issues` section, one bullet per issue.
- **No issues, a confirmed cause only:** the file holds the one-liner plus each `Confirmed cause:` sentence.

## 3. Persist to TODO.md

When there is ANY Deferred-Known-Issue, ANY rejected remedy still open, OR ANY Suggestion, append one section to the repo-root `TODO.md` (create it if absent):

```
## Deferred from PR #<N> (<change-name>) — <YYYY-MM-DD>

**Rejected remedies, still open** (findings whose proposed fix a delegate rejected with reasons; the defect is REAL and UNFIXED):
- [Critical] <issue> — remedy rejected because: <the delegate's reason>
- ...

**Deferred-Known-Issues** (Important PR-review findings the team consciously deferred):
- [Important] <issue> — rationale: <one line>
- ...

**Suggestions** (low-priority PR-review residue, plus every finding the Stakes filter judged non-blocking, suspected and pre-existing ones included; one line each, with its tags):
- [<original label: Critical, Important or Suggestion>][ suspected][ pre-existing] <path:line> <issue>
- ...
```

Stage + commit as `docs: TODO.md` and push to the feature branch. Skip only when all three lists are empty — a run whose only residue is rejected-open findings still writes the section. This lands after the archive commit and is not re-reviewed.

## 4. Next-steps gating

**With `--merge`:** on the "All ✓" arm print neither the question nor the command: say the merge step runs next (§7), or, when "Deferred Known Issues" holds any entry, that §7 will leave the PR open for it. On every other arm print what it says and no merge command.

Gated on the phase tally **and on "Rejected remedies, still open" being empty.** A non-empty one takes the **✗ branch** below even when every glyph is ✓, listing each open rejected finding with the delegate's reason in place of the failing phases, because its Revise glyph is only ⚠ and that branch would name a merge command over a live Critical.
- **All ✓ (a `–` counts as ✓ only for a phase with genuinely nothing to do, such as Test with no source-affecting paths; any other skip, such as Revise skipped by `--skip-review`, is shown as ⚠ and never gets a bare merge line; a declined push gate is ✗ aborted):** print `gh pr merge <#> --squash --delete-branch` and, on the next line, the PR's link, with no other preamble. Put the line "Merge <PR title> into <base branch>?" just above them. The command is for the user's own terminal; the link is there because a cloud session refuses that command, and it opens the page with the merge button. Never run it yourself, because merging is the user's call (with `--merge` they made it, and §7 is the only route). **Stacked child (`--pr-base` passed):** never a bare merge command — print "lands after its parent — retarget it to the base branch first, then merge parents first with merge commits" (steps: `branch-and-pr-base.md`, "Landing a stack").
- **Any ⚠:** print "**Review warnings before merging.**" FIRST, then each ⚠ phase's one-line summary indented, and only then, on new lines, the same merge command and the PR's link as the eventual step (a stacked child gets its landing note instead).
- **Any ✗:** print "**This PR is NOT ready to merge.**", list the failing phases, and do NOT name a merge command.

Leave out `openspec archive`: Archive already ran it.

## 5. Append the per-run record to the JSONL log

After the report, serialize the run as one JSON object and pipe it to `${CLAUDE_PLUGIN_ROOT}/lib/log_run.py` with `spec-to-pr-runs.jsonl` as its argument. **Build it from the example in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`, re-read now — not from memory.** `started` is the value "Mode detection" kept and `tokens.subagents` the sum of the token counts this run's agents reported (either is left out when it is not known, never estimated), `flags` comes from the invocation, `escalated_to_diagnose` from the count Test kept, `spec_mismatches` from the count Revise round 1 set (left out when Revise set none), `routing.revise_findings_by_tier` from each Revise agent's triage outcome, and Revise's `findings_by_round` from the entries written as each round closed — never reconstructed here.

**`log_run.py` refuses a record off the shape**, printing one line naming every field that is off. **Rebuild it from the example, fixing every field named, and pipe it again — once.** A refusal naming a round's `trigger` gets `"trigger": "unknown"` on that round: never guess `protected`, and never drop the round. Refused again, or any other failure (disk, permissions, the 4 KiB ceiling) → the stderr line goes in Issues and the run finishes, and its status stays as it was.

**Then, whether or not the append succeeded,** run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr-retro/scripts/spec_to_pr_aggregate.py --nudge` and print its output verbatim after the report (one line suggesting `/cla:spec-to-pr-retro`, or nothing). It never blocks and changes nothing about the run's status.

## 6. Commit the run-log line to the feature branch

The append leaves `cla.io/retro/spec-to-pr-runs.jsonl` modified. Commit it onto the feature branch so it merges with the PR instead of dangling, or being pushed to the base branch later.
- **Guard — feature branch only.** Do this ONLY when Ship opened a PR (HEAD is `<branch>`). If Ship was `skip` (still on `<base-branch>`, a branch collision, a declined gate), leave the append uncommitted and say so in Issues.
- **Skip when the log is out-of-repo** (`CLAUDE_RETRO_DIR` outside the repo): nothing tracked to stage.
- Verify git state, then stage the one path, commit and push:
  ```
  python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py --expect-branch <branch>
  git add -- cla.io/retro/spec-to-pr-runs.jsonl
  git commit -m "chore: spec-to-pr run log"
  git push
  git rev-parse HEAD
  ```
- With `--merge`, keep the full commit id the last command prints for §7. When this step was skipped or committed nothing, run that one command all the same: the last push is then the one before.
- It is the LAST commit of the run, after the archive and optional `docs: TODO.md` commits, and is not re-reviewed.
- **After the report, print one more line naming every commit or push of this phase that was skipped or failed:** §3's `docs: TODO.md` commit or push, §5's append, or this step's commit or push. The report has already printed, and a loose end left uncommitted is one the user should see now. Print nothing when all of them ran.

## 7. Merge, only with `--merge`

With the commit id §6 kept, follow `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/single-merge.md` from start to end. Its test of a clean run is "All ✓" in §4 and no blocking finding open or deferred: any entry under "Deferred Known Issues" leaves the PR open, even when Revise ended `ok`. Its `Merge:` line comes after everything else this phase prints. Without the flag, skip this section, because the user did not ask for a merge.
