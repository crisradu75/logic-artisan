## 1. Interfaces and the flag

- [x] 1.1 Add `## Interface` (arguments and flags, mode, report fields) to `spec-to-pr`, `lite-pr`, `diagnose`, `review-change` and `shape-decision`; each names `--unattended` and says a call without it is attended.
- [x] 1.2 `diagnose`: the mode comes from `--unattended` only; drop "assume unattended"; add `--no-commit`.
- [x] 1.3 `spec-to-pr`: accept `--unattended`; each ask point gets its unattended outcome (`Stopped:` or `Scope finding:`); refuse `--unattended` with `--gate-on-push`/`--interactive`; stop citing `multi-pr` tiers and blocker cases; pass `--unattended --no-commit` to `diagnose`.
- [x] 1.4 `lite-pr`: key every unattended branch on `--unattended`, not on naming its callers; emit `Stopped:` lines; pass `--unattended --no-commit` to `diagnose` on that arm.
- [x] 1.5 `autopilot`, `multi-pr`, `multi-lite` pass `--unattended`; `multi-pr` maps `Stopped:` and `Scope finding:` to its tiers and blocker cases; `multi-lite` and `autopilot` read `Stopped:`.
- [x] 1.6 Test: each invoked skill has an Interface naming `--unattended` and every field `overlays.md` says another skill reads (requirement: skill-interfaces / A skill another skill invokes states its interface).
- [x] 1.7 Test: no "assume unattended" fallback remains, and `spec-to-pr`'s Interface names each unattended outcome (requirement: skill-interfaces / A skill runs attended unless its caller passes --unattended).
- [x] 1.8 Test: every orchestrator invocation and every diagnose escalation carries `--unattended` (requirement: skill-interfaces / An orchestrator that runs a skill unattended passes --unattended).
- [x] 1.8b Test: each chain treats a `Stopped:` line as failed or halted and never merges it (requirement: skill-interfaces / A chain never counts a stopped run as done).
- [x] 1.9 Update the diagnose mode test (requirement: failure-diagnosis / Causes are ranked and written down before any edit).
- [x] 1.10 Update the lite-pr tests for the flag (requirements: change-workflow / A labelled failure ships only by a person's choice; change-workflow / A search for duplicate work before building) and test `spec-to-pr`'s flag list (change-workflow / Options for one change's run).

## 2. Pointers

- [x] 2.1 Rewrite every cross-file pointer to a numbered list item as the item's quoted bold title; give an untitled cited item a title.
- [x] 2.2 Test: no numbered cross-file list-item pointer remains, and each quoted title pointer names text present in its target file.

## 3. Overlays and paths

- [x] 3.1 Add the standard overlay line to every skill except `cla-setup`, and list the readers in `overlays.md`.
- [x] 3.2 Extend the overlay reachability test to every skill except `cla-setup` (requirement: repo-context / Every skill applies its overlay).
- [x] 3.3 `spec-to-pr` names `_shared/scripts/_git_common.py` at its real path.

## 4. Docs

- [x] 4.1 docs and spec map: `DEVELOPER-GUIDE.md` (skill authoring rules, overlays), `docs/rule-ledger.md` (two new entries), `openspec/spec-map.md` (new spec), `CHANGELOG.md`; none affected: `.claude/plugins/cla/README.md`, which names no mode rule, overlay reader list or step pointer.
