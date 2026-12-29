---
name: spec-to-pr-retro
description: "Review recent /cla:spec-to-pr runs across the fleet's spec-to-pr ledgers (warn reasons, round-cap exhaustion, per-agent Revise yield, ask answers, flag use, diagnose escalations, Revise round-2 yield, time and tokens), sum up the lite-pr ones, and propose edits to the orchestrator. Run with /cla:spec-to-pr-retro."
argument-hint: "[N (last N runs per ledger, default 10)]"
# Slash-command only (a periodic retro over many runs): keeps this description out of the
# always-loaded skill listing. Nothing invokes it programmatically.
disable-model-invocation: true
---

# /cla:spec-to-pr-retro

Run it when Handoff prints a retro nudge, after about five new `/cla:spec-to-pr` runs, or when the loop feels off. For one run, read that run's record instead.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Read

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr-retro/scripts/spec_to_pr_aggregate.py --limit <N>
```

`<N>` is `$ARGUMENTS`, or `10`. It reads every repo root in `cla.io/fleet.local.md` (absolute paths, per machine). When that file is missing or none of its roots exist here, it reads this repo's ledger and `source` says `local`. `--log <path>...` names ledgers instead. Beside each spec-to-pr ledger it reads `lite-pr-runs.jsonl` too; with `--log`, only when you name it.

## What each field means

- `ledgers`, `runs_analyzed`, `window`: the sample. Every metric, `round_2_yield` included, covers the last N records per ledger; `--limit 0` reads all history. `found: false` is a repo with no ledger yet. Give each ledger's `skipped` in the window line; call a ledger with skips unmigrated or damaged, and its numbers partial. When `runs_analyzed` is under five, the sample is an anecdote: say so and stop (the per-agent "five or more runs" below counts that agent's own runs, a separate test).
- `warn_reasons`: a reason that recurs is one fix to make. `warn_reasons_unrecorded` and `asks_unrecorded` count migration placeholders, not real reasons: leave them out of the ranking.
- `cap_exhaustion.<phase>`: `hit/total` at or above 30% means the default cap is too low. Revise's `hit` counts only runs that ended at the cap still `warn` or `fail`, since a second round after a protected-area fix is expected.
- `revise_findings.<agent>`: `found/runs` far below `code-reviewer`'s marks a trigger to narrow. `phantom/found` at or above 0.4 over five or more runs: demote that agent one tier, or narrow it. `found` is blocking Critical and Important together.
- `asks`: one answer chosen 80% of the time or more should become the default, with no prompt.
- `flags.runs`: how many runs used each flag, out of `flags.recorded` (older records carry no `flags`). Once `recorded` reaches about 30, a flag no run used is a candidate to delete; name it with the count.
- `diagnose_escalations`: of the `recorded` runs, how many escalated to `/cla:diagnose`, and how often in all. It tells whether that escalation earns its place; report it, propose nothing from it alone.
- `spec_mismatches`: of the `recorded` runs (those whose code reviewer read at least one spec on a reviewed diff), how many had a finding that set the code against the specs (not refuted at Revise's 1b and not closed-by-disproof), and how many in all. It tells whether that ask earns its place; report it, propose nothing from it alone.
- `round_2_yield`: of the changes that ran a Revise round 2 or later (after a protected-area fix), how many found a blocking Critical or Important there. `by_trigger` gives the same counts per trigger, over every later round. A change with rounds started by two triggers counts under both, so the arms can add up to more than the total. An arm is **judged** once it holds eight or more changes; cite its counts.
  If the `protected` arm is judged and under half, round 2 has stopped paying: propose `--pr-rounds 1` as the default. Otherwise report the counts only and propose nothing, saying which arms are not yet judged. The totals are not a fallback: they include `reentry`, `unknown` and `unrecorded` rounds, and the retired `critical` and `high-important` arms.

  `reentry`, `unknown`, the retired `critical` and `high-important` (written before 2026-11-17) and any value this list does not name: report them, propose nothing from them. `unrecorded` holds rounds from records written before triggers were logged; report its count.

- `wall_minutes`, `tokens`: the median duration of the runs that recorded one, and each source's total and median count. `unrecorded` counts the runs without the field; nothing is filled in for them. Absent when no run in the window carries the field. A duration includes any wait for the user, so compare medians, not single runs, and only over like windows. Report them; propose nothing from them alone.
- `lite_pr`: the `/cla:lite-pr` runs in the same window size: how many, how many ended with a warned or failed phase and why, the blocking findings its reviews found, and the same `wall_minutes` and `tokens`. It covers only runs that opened a pull request, because a run that stops earlier writes no record: say so when you cite a rate. Absent when no lite ledger holds a line. A high `skipped` is lines from an older record shape. Report it in one or two lines; the edits this skill proposes stay about `/cla:spec-to-pr`.

## Report

Under 40 lines: the window, then the 2–4 patterns that would change the loop, each with its metric, then numbered edits (file and section, the exact change, the metric).

## Apply

Apply only the numbers the user picks. Edits go to skill prose only, never to `openspec/**` or a script, because specs and scripts have their own proof checks this retro does not run. The plugin is writable only when `${CLAUDE_PLUGIN_ROOT}` is inside `git rev-parse --show-toplevel`; otherwise send the edits to `/cla:report-upstream`.
