## Why

Issue #644 lists ten leftovers from the setup-stamp change and its review. Each was checked against
the tree. `/release` never refreshes this repo's own `cla.io/setup-stamp.json`, so after every
release each chain here warns "stale" until someone runs `/cla:cla-setup`. Three are real defects in
shipped scripts. A broken `render_economy_rules.py` sibling (missing `LABEL`/`RULES`/`render`, or a
`render()` error other than `NotWritten`) ends `setup_stamp.py write` in a traceback. On Python 3.13
`Path.exists`/`is_symlink` swallow a permission error, so an unstat-able stamp reads as "missing".
`render_economy_rules.py` misses a Windows junction at `.claude/` or `.claude/rules/`. In the chain
Bootstrap and in `spec-to-pr`, the no-output case comes last, so a crash's exit 1 reads as a stale
warning. Three error paths are not pinned by any test.

## What Changes

- `/release` Step 3 runs the repo's `setup_stamp.py write` after the version bump. The stamp goes into
  the path-scoped `git add`, and Step 5 reports its line. On `NOT written`, the release goes on.
- `setup_stamp.py`: any failure to load or run the render sibling is a `NOT written` line. `read_stamp`
  uses `os.lstat` and reports a permission error as `unreadable: <reason>`.
- `render_economy_rules.py` refuses a `.claude/` or `.claude/rules/` that resolves anywhere but its
  own place in the repo, as `setup_stamp.py` already does for `cla.io/`.
- `chain-merge.md` and `spec-to-pr` state the no-output case first.
- New tests pin the `RecursionError` catches for the manifest and the stamp, the "deep stamp is
  unreadable, exit 1" result, the exception type in `main`'s `NOT written` line, and the `_replace`
  stderr note.
- Docs: CHANGELOG, the DEVELOPER-GUIDE §11 script-table row for `setup_stamp.py`.

Spec delta: `plugin-distribution` gains the release's stamp refresh. The script fixes fall under the
existing `cla-setup` requirements: they report `NOT written` or `unreadable` with a reason.

**Left out:**
- The microsecond gap between the link checks and the replace (both scripts): exploiting it needs a
  local process that can already write the repo, and closing it needs directory-fd calls Windows
  lacks.
- A `KeyboardInterrupt` just after a successful `os.replace` reports an interrupt. The stamp written
  is correct, and a re-run reports `unchanged`.
