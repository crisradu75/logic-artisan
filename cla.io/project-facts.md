# Project facts

This repo's facts file, maintained by `/cla:cla-setup` and checked by
`.claude/plugins/cla/skills/cla-setup/scripts/check_fact_paths.py`. This is the plugin's source
repo: it has no product code.

## Stakes

- Users: every repo that installs the plugin, and the maintainer.
- A bug costs: a guard that blocks or misses wrongly, or a skill that misleads, lands in other repos; a tag, once published, cannot be moved.
- Protected areas: guard hooks, anything shipped to other repos, the user's own files (config, settings) that the plugin writes.
- Change budget: protected

## Workspace shape

- `.claude/plugins/cla/` — the shipped plugin: skills, agents, hooks, output styles, `lib/`, and `com.github.copilot/agents/` (Copilot copies of the agents).
- `.claude-plugin/marketplace.json` — the Claude Code catalog; `.github/plugin/marketplace.json` — the Copilot CLI catalog.
- `plugin-tests/` — every test, mutation batch, `mutate.py` and the pytest config; never ships.
- `docs/` — evidence, history and the rule ledger.
- `.claude/skills/release/` — the repo-local `/release` skill; never ships.
- `.claude/skills/openspec-*/` and `.agents/skills/openspec-*/` — OpenSpec's generated skills, one copy per agent layout; never ship.
- `openspec/` — live specs and active changes; `cla.io/` — this repo's facts, decisions, retros and overlays.
- `cla`, `cla.cmd` — launchers that load the plugin from the working tree.

## Dev / build / test commands

- Install: `pip install pytest-xdist` (optional browser suite: `pip install playwright && playwright install chromium`).
- Fresh clone, before the gate: `git fetch --tags` (add `--unshallow` when the clone is shallow), and install the `pre-push` hook as root `CLAUDE.md` says.
- No build or lint step, and no CI; the one GitHub Action, `.github/workflows/release-tag.yml`, only publishes release tags.
- Gate: `pytest plugin-tests -q -n 4 --dist loadfile` — always `-n 4` (never `-n auto`) with `--dist loadfile`.
- Serial fallback: `pytest plugin-tests`; trust a parallel run only when its pass and skip counts match a serial run of the same tree.
- One area while iterating: `pytest plugin-tests/tests/<area> -n 4 --dist loadfile`.
- Live specs: `openspec validate --specs --strict`.
- Docs sweep (not part of the gate; before a release or a large docs change): `pytest plugin-tests/sweep`.
- Mutation batch (opt-in: only when the owner asks or a guard hook is rewritten; serial only): `python3 plugin-tests/mutate.py <batch.py>`.

## Test proof

- Test proof granularity: requirement

## Spec map

- `openspec/spec-map.md`

## Test-file locations

- `plugin-tests/tests/<area>/` — areas `conformance`, `consistency`, `launcher`, `hooks`, `lib`, and `skills/<name>`.
- `plugin-tests/mutants/<area>/` — mutation batches, never collected; a skill's batches sit at `mutants/<skill>/`, with no `skills/` level.
- `plugin-tests/sweep/docs/` — docs-agreement tests and the rule-ledger check.

## Doc-sweep paths

- Root `CLAUDE.md`, `README.md`, `DEVELOPER-GUIDE.md` and `CONTRIBUTING.md`.
- `.claude/plugins/cla/README.md` — the plugin's own readme and phase table.
- `openspec/spec-map.md` — the spec map (capabilities, workflows, the specs each step links).
- `CHANGELOG.md` and `docs/rule-ledger.md`.

## Cross-file lockstep doc sets

- Root `CLAUDE.md` — the commands, the release line, and the sentence naming the `disable-model-invocation: true` skills (also in `DEVELOPER-GUIDE.md` and the phase table; `test_doc_facts.py`).
- A release — both plugin manifests' `version`, both catalogs' `ref`, and the CLAUDE.md release line (`test_marketplace_manifest.py`, `test_doc_facts.py`); `CHANGELOG.md` and `cla.io/setup-stamp.json` go in the same commit.
- `DEVELOPER-GUIDE.md` §11 — the script table.
- `.claude/plugins/cla/README.md` — the phase table.
- Each dispatched guard in `.claude/plugins/cla/hooks/` — its declared `HOOK_WORST_CASE_SECONDS` must match its real (call sites × timeout); `plugin-tests/tests/hooks/test_hooks_wiring_config.py` checks every guard declares sane values; only some of the values are tested.
