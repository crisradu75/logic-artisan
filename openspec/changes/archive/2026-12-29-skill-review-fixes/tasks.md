## 1. Triggers and wording

- [x] 1.1 `lite-pr` carries "take this change to a PR"; `spec-to-pr` keeps the OpenSpec wording; `diagnose` lists no bare word. Checked by reading the three description lines.
- [x] 1.2 `multi-lite` and `multi-pr` list no spoken trigger and say they start only by their command; tested.
- [x] 1.3 The root README states the protected-area criterion.

## 2. The test gate rule

- [x] 2.1 One shared definition; both Test phases point at it and keep no rule of their own. Tests carry `requirement: change-workflow / The test gate is skipped only for a change that is clearly docs`.

## 3. The economy rules split

- [x] 3.1 Setup writes the short file and the second file; no cost rule or table is in the short file; a second run is unchanged. Tests carry `requirement: cla-setup / Every session loads only the short rules file`. measured: 12,490 bytes before, 3,593 after.
- [x] 3.2 A link or folder at either file refuses both and names the one at fault; a failed replace leaves no dangling pointer. Tests carry `requirement: cla-setup / Setup writes both rules files or says which it could not`.
- [x] 3.3 The stamp is written only when both files are current. Tests carry `requirement: cla-setup / Setup records the plugin version it ran from` and `requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file`.
- [x] 3.4 manual: plugin-distribution / A release refreshes the source repo's setup stamp: the release skill's stamp step is prose run by hand at a release; only its wording changed, to name both files.

## 4. Small fixes and layout

- [x] 4.1 `shape-decision` names the term entry as the one write before the yes; tested.
- [x] 4.2 The seeded feedback inbox is titled "Feedback notes"; `new-worktree` names no undefined placeholder.
- [x] 4.3 The chain cleanup reference is in the shared folder and every caller names the new path; the path lint and the chain tests pass.

## 5. Docs

- [x] 5.1 docs and spec map: `CHANGELOG.md`, `README.md`, `.claude/plugins/cla/README.md`, `DEVELOPER-GUIDE.md`, `CONTRIBUTING.md`, `docs/rule-ledger.md` (the moved path), or none affected: `openspec/spec-map.md` (no capability added).
