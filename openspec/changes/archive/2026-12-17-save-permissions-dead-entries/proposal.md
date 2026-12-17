# save-permissions: catch dead entries and check the write

Budget: protected

## Why

`/cla:save-permissions` step 5 tells the agent to "read the file's last lines" after the merge.
That check is optional in practice, and weak: the script sorts the allowlist, so a new entry lands
anywhere, not at the end. It also cannot catch an accepted-but-dead entry: a rule Claude Code loads
without complaint, or skips on load, that never matches a real call, such as `Write(docs/**)`,
`Grep(./**)` or `mcp__server__tool(x)`. Claude Code's permissions page names these forms as never
matching. Copies of 30 real settings files on the maintainer's machine hold such entries today
(`Glob(...)`, `Grep(...)` and `Write(...)` path rules), so the problem is real.

The skill's step 2 scan for dead entries already in the file names only `Read(path:...)` and
`Glob`/`Grep` path rules, by hand.

## What changes

- `merge_permissions.py` refuses, writing nothing, any new entry of a form Claude Code's own docs
  say never matches, and names the entry, the reason and the form that matches. It exits 3 for
  this, apart from exit 1 (a file problem), so the agent fixes the entry, not the file.
- After every write the script reads the file back and confirms each new entry is in the saved
  allowlist; a miss exits 1. Step 5 becomes reading the script's result, which always runs.
- A `--list-dead` mode prints the dead entries already in the file and writes nothing. Step 2 uses
  it in place of the hand scan, and step 3 still removes one only on the user's yes.
- The dead forms are only those the docs state: path rules on `Write`, `NotebookEdit`,
  `MultiEdit`, `Glob` and `Grep` (other than `*`); any `mcp__` rule with parentheses; a tool-name
  glob not anchored at `mcp__<server>__`; a rule that does not end at its closing parenthesis; a
  `WebFetch` rule without `domain:`; plus `Read` or `Edit` with `path:` or `file_path:`, as the
  skill already treated `Read(path:...)`. Forms the docs leave open are not flagged (see
  `design.md`).
- An entry starting with `-` is a usage error, so a misplaced option is never saved.

## Impact

- Ships to every installing repo, and writes the user's settings file: high risk.
- Specs: `permission-saving` gains three requirements.
- Docs: the script table row in DEVELOPER-GUIDE §11, the changelog, the rule ledger.
