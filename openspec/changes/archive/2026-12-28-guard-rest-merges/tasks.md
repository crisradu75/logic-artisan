# Tasks

Every test feeds a hook JSON on stdin; none calls GitHub. Tests are in `plugin-tests/tests/hooks/`, each with its `requirement:` comment line above it.

## 1. API merges ask (`ask-destructive-git.py`, `_destructive_git_rules.py`)

- [x] 1.1 The hook asks, with the existing merge reason, on a `PUT` to the three merge routes and on `gh api graphql` whose query calls one of the three mutations. Test: `requirement: git-guards / A pull request merge through the GitHub API asks first`.
- [x] 1.2 Every method, route and program spelling in the spec asks, and so does each one inside `bash -c`. A parametrised test covers them: `requirement: git-guards / An API merge asks however it is spelled`.
- [x] 1.3 A read, a `DELETE` of the auto-merge route, a `PUT` elsewhere and a merge named only in a sent field stay silent. Test: `requirement: git-guards / An API call that merges nothing raises no merge prompt`.
- [x] 1.4 `ALLOW_PR_MERGE=1`, in the environment or as a prefix, silences each form from 1.1, one prefix covers only its own command, and a force-push still asks. Test: `requirement: git-guards / The merge override covers an API merge`.
- [x] 1.5 A method from a variable on a visible merge route asks; a route that is wholly a variable stays silent. Accept: a test pins both, and the hook's notes list the remaining misses and no longer list the REST merge as one.
- [x] 1.6 A 100 KB command of repeated `gh api` words is decided within the hook's declared time. Accept: a test in the style of the existing long-command tests passes.

## 2. Bodies sent through `gh api` (`_shell_text.py`, `guard-bash-text.py`)

- [x] 2.1 A quoted-heredoc `body` field, written `body="$(cat ...)"` or `"body=$(cat ...)"`, on a pull request or issue route raises no prompt for commands it mentions. Test: `requirement: git-guards / A body sent through the GitHub API is read as a gh pr create body`.
- [x] 2.2 The 2.1 test also proves what must still ask: a substitution the shell runs, an unquoted heredoc delimiter holding one, a heredoc piped to a shell, and a real merge or force-push after the body.
- [x] 2.3 A multi-line `body` field given by `-f`, `-F`, `--raw-field` or `--field` warns and names `-F body=@<file>`; a single-line body, a body file and a multi-line GraphQL query do not. The existing case that pins a `gh api` newline body as silent moves to the warning cases. Test: `requirement: guard-warnings / A multi-line inline commit message or pull request body warns`.

## 3. Checks and docs

- [x] 3.1 Break each guard fix from groups 1 and 2 by hand once, confirm a test fails, and restore it. Accept: the pull request body lists each break and the test that caught it.
- [x] 3.2 Repair every stale mutation-batch anchor the edits cause, without running a batch. Accept: `test_mutation_batches_preflight.py` passes.
- [x] 3.3 `pytest plugin-tests -q -n 4 --dist loadfile` and `openspec validate --specs --strict` both pass on the final commit.
- [x] 3.4 docs and spec map: `CHANGELOG.md` (`[Unreleased]`), and the guard tables in `DEVELOPER-GUIDE.md` and `.claude/plugins/cla/README.md`, plus `docs/rule-ledger.md` if a hook's absolute rule changes; none affected: `openspec/spec-map.md`, `README.md` and `CLAUDE.md`, because no capability, command or install step changes.
