## 1. The shared brief

- [x] 1.1 `subagent-brief-read-only.md` states which dispatch gets the diff-review rule, the read-only block or the editing block; the read-only block's wording is unchanged; a new editing block keeps every ban but editing the agent's own scope.
- [x] 1.2 `subagent-brief.md` slot 3 and the companion list say a builder or fixer gets the editing block and a read-only dispatch the read-only block.
- [x] 1.3 `subagent-brief-fix.md` says a fix brief carries the editing block, citing full `${CLAUDE_PLUGIN_ROOT}` paths in both places.

## 2. The brief writers

- [x] 2.1 The implement delegate (`implement-delegate.md`), the Revise fix delegate (`revise.md`), multi-spec's authoring prompt (`authoring-brief.md`) and the escalate-up Propose authoring dispatch (`model-routing.md`) cite the editing block; verdict seconding cites the read-only block.
- [x] 2.2 Test in `plugin-tests/tests/consistency/test_subagent_brief_split.py`: each builder or fix brief writer cites the editing block and not the read-only block; each read-only writer cites the read-only block and not the editing block (requirement: change-workflow / A helper that builds or fixes edits only its own files).
- [x] 2.3 Test in the same file: the editing block bans revert, restore, reset, stash, switch, branch checkout and unguarded commit, keeps the reason clause and the incident, and limits edits to the brief's scope (requirement: change-workflow / A helper that builds or fixes edits only its own files).
- [x] 2.4 Test in the same file: the read-only block keeps its edit and revert ban and the dispatch table sends reviewers and fact-gatherers to it (requirement: change-workflow / A helper that only reads changes nothing).
- [x] 2.5 Tighten the INT-CAP evidence pins so dropping "trimmed to" or "an explicit" fails.

## 3. Docs

- [x] 3.1 docs and spec map: `docs/rule-ledger.md` (editing-block line, read-only and fix lines reworded), `CHANGELOG.md`, `docs/evidence.md`, `TODO.md` (the resolved lines), `.claude/plugins/cla/skills/_shared/README.md`; none affected: `openspec/spec-map.md`, whose change-workflow links cover the capability, `README.md`, `DEVELOPER-GUIDE.md`, `CLAUDE.md` and `.claude/plugins/cla/README.md`, which describe no brief wording.
