## 1. Review integrity

- [x] 1.1 Create `_shared/references/review-integrity.md` holding INT-CAP (checklist wording) and INT-SYC with its check-range marker; list it in `_shared/README.md`.
- [x] 1.2 Replace the definitions in the checklist and Revise with pointers; point `subagent-brief.md`, `runtime-rules.md` and `review-gate.md` at the new file.
- [x] 1.3 Add a test that fails when a second INT-CAP or INT-SYC definition appears in a shipped file, and repoint the sweep and mutant pins at the new file.

## 2. Protected areas

- [x] 2.1 Make the four inline copies use the master's default-list and floor phrases verbatim; tighten the test to compare the phrases, not only the items.
- [x] 2.2 Add the old seeded rule to the seed script's earlier wordings, update this repo's `openspec/config.yaml`, and test that the old line is listed out and the new one in.
- [x] 2.3 Re-render `.claude/rules/cla-economy.md` with `render_economy_rules.py`.

## 3. Reviewer sets

- [x] 3.1 Make lite-pr's reviewer sets and per-reviewer models match `model-routing.md` word for word, with a test that reads both.

## 4. Docs

- [x] 4.1 docs and spec map: `docs/rule-ledger.md`, `.claude/plugins/cla/README.md`, `DEVELOPER-GUIDE.md`, or none affected: specs (no behaviour change).
