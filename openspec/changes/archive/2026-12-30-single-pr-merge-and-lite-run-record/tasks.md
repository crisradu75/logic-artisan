# Tasks

## 1. The writer

- [x] 1.1 Add the `lite-pr-runs.jsonl` shape to `lib/log_run.py`; prove with tests marked `requirement: run-ledgers / The lite-pr run record` and `requirement: run-ledgers / Only checked run records are written`.
- [x] 1.2 Accept `started`, compute `wall_minutes` and refuse a start after the end, for both ledgers; tests marked `requirement: run-ledgers / A run record's duration comes from the clock`.
- [x] 1.3 Accept `tokens` by source and refuse an empty object, an unknown source or a value that is no whole number; tests marked `requirement: run-ledgers / Token counts are recorded, never estimated`.
- [x] 1.4 Keep the record migration's output valid: a `started` that is no date-time moves to `started_unmapped`; `test_migrate_run_records.py` passes.

## 2. The retro

- [x] 2.1 Report `wall_minutes` and `tokens` only when a record carries them; tests marked `requirement: run-ledgers / Summarising run time and tokens`, one comparing against output frozen from the old code.
- [x] 2.2 Summarise the lite ledger, counting lines in the older shape as skipped; tests marked `requirement: run-ledgers / Summarising lite-pr runs`.

## 3. The skills' records

- [x] 3.1 Add lite-pr's Record phase and `references/run-record.md`; tests marked `requirement: run-ledgers / The lite-pr run record rides its pull request`.
- [x] 3.2 Read the clock at the start of both skills and fill `started` and `tokens`; `test_run_record.py` passes.
- [x] 3.3 Seed the lite ledger in `/cla:cla-setup` and drop it from the retired list; the cla-setup tests pass.
- [x] 3.4 Count a run ledger as docs in `source-affecting.md`; `test_run_record.py` passes.

## 4. The merge

- [x] 4.1 Write `_shared/references/single-merge.md`, pointing at `chain-merge.md` by heading; tests marked `requirement: change-workflow / A single merge needs a clean and checked run` and `requirement: change-workflow / A single merge is reported only once confirmed`.
- [x] 4.2 Add `--merge` to both skills, leaving the prompt to the user and refusing it with `--unattended`; tests marked `requirement: change-workflow / A single run merges only when asked` and `requirement: change-workflow / The user confirms a single merge`.
- [x] 4.3 Read lite-pr's flags at both ends of the description; test marked `requirement: lite-change-workflow / A lite run reads its flags only around the description`.
- [x] 4.4 Tell the three chain skills never to pass `--merge`; test marked `requirement: skill-interfaces / A chain does its own merging`.

## 5. Live requirements `--merge` changes

- [x] 5.1 List `--merge` among spec-to-pr's options and print no merge command with it; tests marked `requirement: change-workflow / Options for one change's run` and `requirement: change-workflow / The run's report`.
- [x] 5.2 Leave the pull request open without the flag, and let a proof problem hold back only the run's own merge; tests marked `requirement: change-workflow / A change becomes a risk-reviewed pull request` and `requirement: change-workflow / Unproven requirements are reported without blocking the run`.
- [x] 5.3 Run lite-pr's full gate again before its own merge; test marked `requirement: lite-change-workflow / A small change without OpenSpec`.

## 6. Docs

- [x] 6.1 docs and spec map: `README.md`, `.claude/plugins/cla/README.md`, `DEVELOPER-GUIDE.md`, `docs/rule-ledger.md`, `openspec/spec-map.md`
