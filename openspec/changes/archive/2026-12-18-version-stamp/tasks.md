## 1. The stamp script

- [x] 1.1 Add `.claude/plugins/cla/skills/cla-setup/scripts/setup_stamp.py` (stdlib only) with `check --root`: the running version from the plugin's own `.claude-plugin/plugin.json`, numeric part-by-part comparison, exit 0 current or ahead, 1 missing, unreadable or older (line ends "run /cla:cla-setup"), 2 not checked.
- [x] 1.2 Add `write --root` to the same script: fixed bytes, a CR-only difference is unchanged, refuses symbolic links at `cla.io/` and the stamp, refuses when the rules file is not the fresh render, replaces through a temp file.
- [x] 1.3 Test in `plugin-tests/tests/skills/cla-setup/test_setup_stamp.py`: `write` reports created, unchanged (identical bytes, CRLF copy too), refreshed from older or unreadable, replaced for newer (requirement: cla-setup / Setup records the plugin version it ran from).
- [x] 1.4 Test in the same file: `write` reports `NOT written` and changes nothing for a stale rules file, an unreadable or non-numeric manifest, and a symlinked `cla.io/` or stamp (requirement: cla-setup / Setup records the plugin version it ran from).
- [x] 1.5 Test in the same file: `check` exits 1 with "run /cla:cla-setup" for missing, unreadable or older (2.9.0 against 2.10.0 included), 0 for current or newer, 2 for an unreadable manifest (requirement: cla-setup / A run warns when the repo's setup is stale).

## 2. The skills

- [x] 2.1 `.claude/plugins/cla/skills/cla-setup/SKILL.md`: item 7b runs `write`; the intro and the never-clobber contract name the stamp as an unasked write; the Report names its outcome.
- [x] 2.2 `.claude/plugins/cla/skills/_shared/references/chain-merge.md` Bootstrap gains a stamp step that warns once and goes on, and its permissions step says "the permissions comparison only"; `.claude/plugins/cla/skills/spec-to-pr/SKILL.md` "Bootstrap permissions" runs `check` and carries a warning to Handoff Issues.
- [x] 2.3 Test: a full Part 1 run on fixture copies changes no existing file but the `.gitignore` and the rules file and creates the stamp (requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file).
- [x] 2.4 Test: the Bootstrap and `spec-to-pr` each name `setup_stamp.py check`, say "not checked" for exit 2, and say the run goes on; the Bootstrap says once (requirement: cla-setup / A run warns when the repo's setup is stale).

## 3. Proof and this repo

- [x] 3.1 Byte-identical proof: extract the base with `git archive`, run every Part 1 block of base and new on identical fixture copies; same bytes and exit codes for every file but the new stamp.
- [x] 3.2 Real-file check: run the new Part 1 blocks read-only against a scratch copy of this repo's `cla.io/` and `.claude/rules/`; the rules file is unchanged and only the stamp is new.
- [x] 3.3 Write this repo's own `cla.io/setup-stamp.json` with `write`.

## 4. Docs

- [x] 4.1 docs and spec map: `DEVELOPER-GUIDE.md` (step 3 of the setup walk-through, "apart from that line and the rules file", and the §11 script table), `.claude/plugins/cla/README.md` (the Bootstrap row), `CHANGELOG.md`; none affected: `openspec/spec-map.md`, whose cla-setup links already cover the capability, `README.md` and `CLAUDE.md`, which describe no setup write or Bootstrap step, and `docs/rule-ledger.md` (one honesty line each under `chain-merge.md` and `spec-to-pr/SKILL.md`: an unchecked stamp is never reported current; its never-clobber lines stay true).
