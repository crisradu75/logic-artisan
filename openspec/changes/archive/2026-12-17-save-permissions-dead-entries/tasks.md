# Tasks

**Every shipped edit (files under `.claude/plugins/cla/`) cites no issue or pull request number of this repo, and the script stays stdlib-only.**

## 1. The script

- [x] 1.1 `merge_permissions.py` has one function that returns why an entry can never match (or nothing), covering only the forms in `design.md`; a test checks each dead form and a set of live forms (`Bash(ls *)`, `Bash(cat:*)`, `Read(//c/x/**)`, `Edit(./**)`, `Write`, `Write(*)`, `mcp__s__t`, `mcp__s__get_*`, `WebFetch(domain:*.x.com)`, `Skill(a:b)`).
- [x] 1.2 A dead new entry exits 3, writes nothing, and names each dead entry with its reason; a test checks the file stays byte-identical and the live entries beside it are not written.
- [x] 1.3 After the write the script re-reads the file and checks each new entry is in the allowlist; a miss exits 1 naming the missing entries. A test simulates a file that loses an entry.
- [x] 1.4 `--list-dead` prints one line per dead entry already in the allowlist, writes nothing, and exits 0 (or 1 on an unreadable file); a test checks the output and that the file is unchanged.

requirement: permission-saving / A permission that can never match is not saved — `test_a_dead_new_entry_is_refused_and_nothing_is_written`.
requirement: permission-saving / Every save is checked against the saved file — `test_a_write_that_loses_an_entry_is_reported`.
requirement: permission-saving / Dead entries already saved are shown, not removed — `test_list_dead_names_saved_dead_entries_and_writes_nothing`.

## 2. The skill

- [x] 2.1 Step 2 runs `--list-dead` in place of the hand scan; step 3 keeps removal on the user's yes only.
- [x] 2.2 Step 4 says what exit 3 means and that the agent rewrites the entry in its matching form (asking first when the new form is a wildcard), never writes it another way.
- [x] 2.3 Step 5 reads the script's own result line as the check; an exit 1 after a write is shown to the user.

## 3. Real-file check

- [x] 3.1 `--list-dead` and a merge run read-only on copies of real settings files in `scratchpad/save-permissions-verify/`; every flagged entry is checked by hand against `design.md`, and no live entry is flagged.

measured: 30 copied settings files; 9 entries flagged, all `Glob`/`Grep`/`Write` path rules, each a documented-dead form; every one-entry merge exited 0 and kept every old entry. (Before review round 1 a `Bash(command:*)` was flagged too; the review showed it is the live legacy prefix form, and it is no longer flagged.)

## 4. Docs

- [x] 4.1 docs and spec map: `DEVELOPER-GUIDE.md` (script table row), `CHANGELOG.md`, `docs/rule-ledger.md`; none affected: `README.md`, `CLAUDE.md`, `.claude/plugins/cla/README.md` and `openspec/spec-map.md` name the skill or capability, not its checks.
