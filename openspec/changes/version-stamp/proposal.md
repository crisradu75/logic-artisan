## Why

`/cla:cla-setup` writes copies into the repo that installs the plugin: the economy rules file, the
OpenSpec authoring rules and the facts scaffolding. When the plugin updates, those copies go stale
silently, and nothing records which plugin version wrote them, so no skill can tell the user to
re-run setup.

## What Changes

- `cla-setup` records the version of the plugin it ran from, read at run time from the plugin's
  own manifest, in one stamp file, `cla.io/setup-stamp.json`. A new item 7b writes it right after
  the economy rules file, unasked, like that file, and only once that file holds the running
  plugin's text. It reports `created` (no stamp before), `refreshed` (naming the stale or
  unreadable stamp it replaced), `replaced` (a newer or hand-edited stamp), `unchanged`, or `NOT
  written` with the reason. A re-run on the same plugin version leaves it byte-identical.
- The stamp means "setup last ran here from plugin X, and its rules file is X's". The OpenSpec
  rules and the facts are offered on a yes; a declined offer is the owner's choice and does not
  hold the stamp back.
- A new stdlib-only script, `cla-setup/scripts/setup_stamp.py`, does the comparison and the write
  (`check` and `write`, each with `--root`).
- The chains' shared Bootstrap (`multi-pr`, `multi-lite`, `autopilot`) runs `check` once per run
  and, when the stamp is missing, unreadable or older than the running plugin, prints one warning
  ending "run /cla:cla-setup". It never stops the run.
- `spec-to-pr`'s "Bootstrap permissions" start step runs the same check and carries a warning to
  its Handoff Issues. `lite-pr` has no start step and gets none (design).
- No new hook. No change to `hooks/` or `_shared/references/subagent-brief.md`.

Every protected rule keeps its meaning: the never-clobber contract gains one more plugin-owned,
unasked write, named the same way as the rules file's. One modified and two added requirements.

Budget: protected

## Risks noted

- The stamp is meant to be committed with `cla.io/`; an uncommitted one is missing in a fresh
  worktree, and the warning then says so.
- The stamp keys on the release version: copy text that changes between releases (a
  `--plugin-dir` run) is not flagged.
- A stamp hand-edited to a high version reads as `ahead` and silences the warning.
- On Windows a read-only stamp cannot be replaced; `write` reports `NOT written`, as the rules file
  does.

## Capabilities

### Modified Capabilities

- `cla-setup`: the unasked-writes clause names the stamp; new requirements for the stamp and for
  the staleness warning.

## Impact

Shipped: `skills/cla-setup/SKILL.md`, a new `skills/cla-setup/scripts/setup_stamp.py`,
`skills/_shared/references/chain-merge.md`, `skills/spec-to-pr/SKILL.md`. Docs: `DEVELOPER-GUIDE.md`
(the setup step and the §11 script table), `.claude/plugins/cla/README.md`, `CHANGELOG.md`. Tests
under `plugin-tests/tests/skills/cla-setup/` and `plugin-tests/tests/consistency/`. This repo gains
its own `cla.io/setup-stamp.json`. The rendered economy rules file does not change.
