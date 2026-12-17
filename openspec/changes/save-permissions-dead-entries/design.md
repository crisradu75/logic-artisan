# Design

Trigger: security and safe writes to a user's settings file (a protected area).

## Decisions

**Dead means documented dead.** A form is flagged only when Claude Code's permissions page
(code.claude.com/docs/en/permissions) says it never matches or is skipped on load: path rules on
`Write`/`NotebookEdit`/`MultiEdit`/`Glob`/`Grep` other than `*` ("accepts a rule with a path other
than `*` ... but doesn't match"); an `mcp__` rule with parentheses ("skips any `mcp__` rule that has
parentheses"); an unanchored allow glob such as `*` or `mcp__*` ("is skipped and doesn't
auto-approve anything"); a rule not ending at its `)` (settings page: "Malformed Tool(content)
rule ... was skipped"); a `WebFetch` specifier without `domain:` ("WebFetch rules use a `domain:`
prefix"), `WebFetch(*)` excepted. `Read` or `Edit` with `path:` or `file_path:` stays flagged, as
the skill already did for `Read(path:...)`: an allow rule uses "each tool's own specifier syntax",
a gitignore path, so it names a folder literally called `path:`. Why: a false positive blocks a
valid grant, so only forms the docs settle are checked. Every reason names a form to use; a
parameter-shaped spec is replaced by `<path>`, so the suggestion is never itself dead.

**An entry starting with `-` is a usage error, exit 2.** No rule starts with `-`, and a misplaced
or misspelt `--list-dead` would otherwise be saved as a permission.

**A dead new entry stops the whole write, exit 3.** Nothing is written and each dead entry is
named with its reason and replacement. Exit 3 is new so the skill can tell "fix the entry" from
exit 1's "fix the file". Why: writing the live entries and dropping the dead ones silently would
hide a grant the user believes was saved.

**The read-back is in the script.** After `os.replace` the script re-reads and re-parses the file
and checks each new entry is in `permissions.allow`; a miss is exit 1 naming the missing entries,
and a file that no longer reads is exit 1 saying so (the file was written, so neither message says
"nothing written"). Why: a step the agent may
skip is not a check.

**`--list-dead` takes no path.** It reads the same `.claude/settings.local.json`, prints one line
per dead entry in `permissions.allow`, and never writes. Why: the script must not gain an option
that names another file.

## Rejected alternatives

- Flag a tool name not on a built-in list: the list changes by version, and an unknown allow name
  gets no documented warning, so a stale list flags new tools.
- Flag a Bash rule holding `&&`, `|` or `;`: a quoted separator is one command, and telling them
  apart needs a shell parser.
- Flag `Read(C:\...)` drive-path rules: the docs say the called path is normalised, not how a rule
  is; left for a docs answer.
- Flag `WebSearch(...)` with parentheses, or a space before the parenthesis: undocumented.
- Flag a rule on a tool's content field, such as `Bash(command:rm *)`: the docs ignore it only
  as a deny or ask parameter rule; on an allow list `Bash(command:*)` is the legacy prefix form.
- Run `claude doctor`: not stdlib, needs the CLI, and lists only rejected entries, not accepted
  dead ones.
- Keep the agent's read of the file's last lines: optional, and a sorted list hides where the new
  entries went.
