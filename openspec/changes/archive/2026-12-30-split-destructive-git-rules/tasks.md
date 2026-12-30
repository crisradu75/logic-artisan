## 1. Split

- [x] 1.1 Move every top-level statement of `_destructive_git_rules.py` into the seven modules, unchanged; a comparison of the old file's statements with the new modules' finds none missing, added or altered.
- [x] 1.2 Remove the old module and point `ask-destructive-git.py`, `_destructive_git_probes.py` and `warn-stacked-pr-merge.py` at the new ones; `git grep _destructive_git_rules` finds no code that names it.
- [x] 1.3 Comments in `_shell_read.py`, `_shell_text.py` and the moved code that cited the old file or a rule "above" name the module that now holds it.

## 2. Tests

- [x] 2.1 Tests import the module that defines each name, and each `monkeypatch.setattr` targets the module that looks the name up; the hook, consistency and conformance tests pass with what they assert unchanged.
- [x] 2.2 The structure tests in `test_dispatch_lib.py` list every new module that matches git or imports a sibling.
- [x] 2.3 The two mutation batches that name the old file point at the new modules and pass the preflight.

## 3. Proof

- [x] 3.1 The old and the new guard give the same stdout, stderr and exit code on every command in the guard's own tests, for both shell tools, in a clean and a busy repository.
- [x] 3.2 The guard's mutation batch, run once in a copy after the last edit, has no survivor that the old code did not have.

## 4. Docs

- [x] 4.1 docs and spec map: none affected: `DEVELOPER-GUIDE.md`, the plugin README, `docs/rule-ledger.md` and `docs/evidence.md` do not name the file, and no capability is added. The changelog line goes in with the release notes.
