# The per-run JSONL records of spec-to-pr and lite-pr

`/cla:spec-to-pr`'s Handoff and `/cla:lite-pr`'s Record phase each pipe one JSON object per run to `lib/log_run.py`, which appends it to
`cla.io/retro/spec-to-pr-runs.jsonl` or `cla.io/retro/lite-pr-runs.jsonl`; `/cla:spec-to-pr-retro` reads both through
`spec_to_pr_aggregate.py`. Build the record from the skill's own example below. `log_run.py` checks it against
`SHAPES` in that file and refuses an off-shape record, naming every field that is off; the retry
rule is in `spec-to-pr` Handoff, step 5 (append the per-run record), and in `lite-pr`'s `run-record.md`. This file says what
each field MEANS; where the two disagree, the code is right.

## The spec-to-pr record

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/lib/log_run.py spec-to-pr-runs.jsonl <<'JSON'
{
  "ts": "2026-05-28T14:32:11Z",
  "started": "2026-05-28T13:04:40Z",
  "change": "<change-name>",
  "mode": "description",
  "flags": ["--inherits", "--pr-rounds"],
  "phases": [
    {"name": "Propose",   "status": "ok"},
    {"name": "Review",    "status": "ok", "rounds_used": 1, "rounds_cap": 1},
    {"name": "Implement", "status": "ok"},
    {"name": "Test",      "status": "warn", "rounds_used": 2, "rounds_cap": 3,
     "reason": "<why it warned>"},
    {"name": "Ship",      "status": "ok"},
    {"name": "Revise",    "status": "ok", "rounds_used": 2, "rounds_cap": 2,
     "findings_by_round": [{"round": 1, "found": 3}, {"round": 2, "found": 1, "trigger": "protected"}]},
    {"name": "Archive",   "status": "ok"},
    {"name": "Handoff",   "status": "ok"}
  ],
  "tokens": {"subagents": 412000},
  "escalated_to_diagnose": 0,
  "asks": [{"header": "<header>", "choice": "<chosen-option-label>"}],
  "routing": {
    "revise_findings_by_tier": {
      "code-reviewer":         {"found": 2, "phantom": 0},
      "silent-failure-hunter": {"found": 1, "phantom": 0}
    }
  }
}
JSON
```

Shapes the check holds you to, most often missed from memory: `ts` is a date-time with a zone, never
a bare date and never a `date` key; `phases` is a LIST of objects in run order, each with `name`
(capitalised, as above) and `status` (`ok` / `warn` / `skip` / `fail`); counts are integers, never
strings or booleans; `flags` and `asks` are lists. Counts only — no prose, and under 4 KiB, so the
append stays atomic against a concurrent run.

## The lite-pr record

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/lib/log_run.py lite-pr-runs.jsonl <<'JSON'
{
  "ts": "2026-05-28T14:32:11+00:00",
  "started": "2026-05-28T14:01:05+00:00",
  "change": "<branch-name>",
  "phases": [
    {"name": "Plan",      "status": "ok"},
    {"name": "Implement", "status": "ok"},
    {"name": "Test",      "status": "ok"},
    {"name": "Ship",      "status": "ok"},
    {"name": "Review",    "status": "warn", "reason": "<why it warned>",
     "findings_by_round": [{"round": 1, "found": 2}, {"round": 2, "found": 0, "trigger": "protected"}]}
  ],
  "tokens": {"subagents": 96000}
}
JSON
```

`change` is the run's branch. The phases are these five, in this order, with no
rounds pair; `findings_by_round` belongs to Review and holds one entry per review pass. The fields it
shares with the spec-to-pr record mean what the list below says; the rest of that list is spec-to-pr's alone.

## What each field means

- `started`, `ts` — when the run began and ended, each read from a clock with a command, never from memory:
  `python3 -c "from datetime import datetime, timezone; print(datetime.now(timezone.utc).isoformat(timespec='seconds'))"`.
  **Do not write `wall_minutes`: the writer works it out from the two,** replacing any value given beside `started`, and refuses a `started` later than
  `ts`. It is wall-clock time, so it includes any wait for the user, and on a resumed run it covers the
  last session only. The start time was lost → leave `started` out.
- `tokens` — an object of whole numbers by source. `subagents` is the sum of the token usage the
  results of this run's dispatched agents reported (`0` when it dispatched none); `session` is the main session's own, only where
  the harness shows it. **A source with no count for every part of it is left out, never estimated,** because the retro compares these across runs;
  with no source left, leave `tokens` out.
- `change`, `mode` — the change and how it was entered
  (`description`, `explore-result` or `existing-change`).
- `flags` — every flag the run was invoked with, by name as typed and without its value
  (`"--pr-rounds"`, not `"--pr-rounds 1"`); `[]` when there were none. The retro counts how often
  each flag is used.
- `reason` — on every `warn` / `fail` phase: the retro's only signal into *why*, grouped by exact text.
- `rounds_used` / `rounds_cap` — always as a pair. Required on Test and Revise whenever their status
  is not `skip`; optional on Review. A phase that used its whole cap, with a cap above 1, is a cap
  exhaustion — on Revise, whose round 2 follows a protected-area fix, only when it also ended `warn` or `fail`.
- Revise: `findings_by_round` — one entry per round, built as each round closes, not
  rebuilt from memory at Handoff. `found` is that round's deduplicated count of blocking Critical+Important findings after
  triage (the non-blocking ones go to TODO.md and are not counted; a record from before the filter counted every Critical and Important, and the retro reads both alike). Every round after the first also carries `trigger`, what started it, the first that
  applies: `protected` (the round before applied a protected-area fix), `reentry` (still-open findings
  re-attempted); `unknown` only when the run cannot
  tell. Records written before 2026-11-17 may carry the retired values `critical` and `high-important`; the retro counts them under their own arms. Round 1 never carries it, and the check refuses a later round without it. The retro's
  round-2 yield reads both, split by `trigger`.
- `escalated_to_diagnose` — how many times the run escalated to `/cla:diagnose` (Test's
  same-cause rule, or anywhere else); `0` when it never did.
- `spec_mismatches` — Revise round 1's `spec (a)`, `(b)` and `(c)` findings (`spec-aware-review.md`)
  not refuted at 1b and not closed-by-disproof, blocking or not. Not in the example on purpose: add
  it only when Revise set it (a reviewer that read a diff and at least one spec file); `0` means it
  was asked and found nothing. Older records lack it.
- `asks` — every user ask in the run, by header and chosen label.
- `routing.revise_findings_by_tier` — per Revise agent dispatched, by canonical id:
  `code-reviewer`, `silent-failure-hunter`, `pr-test-analyzer`, `comment-analyzer`,
  `type-design-analyzer` (bare — not the prefixed form you pass to `Agent`) and
  `plugin-dev:skill-reviewer` (prefixed; it has no bare form); the check refuses any other key.
  `found` = blocking Critical+Important findings it surfaced — Suggestions and non-blocking findings excluded — and `phantom` = how
  many of those triage disproved. It credits a finding to every agent that raised it, so its
  `found` total is usually at least `findings_by_round`'s; a finding the orchestrator raised itself
  lands only in the latter.
