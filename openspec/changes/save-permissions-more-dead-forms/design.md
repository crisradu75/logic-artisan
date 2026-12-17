# Design

Trigger: safe writes to a user's settings file (a protected area), and real ambiguity in what
Claude Code's docs settle.

## Decisions

**A whole-line compound Bash rule is dead.** Permissions page, "What a Bash rule doesn't match":
"A Bash rule matches the command text Claude writes, after Claude Code splits compound commands";
"Compound commands": "The recognized command separators are `&&`, `||`, `;`, `|`, `|&`, `&`, and
newlines. Every subcommand must be allowed". A split subcommand holds no unquoted separator, so a
rule that needs one never matches. Why: the docs settle it, and they say approving a compound
command "saves a separate rule for each subcommand ... rather than a single rule for the full
compound string".

**Judge only what a tiny tokenizer reads with certainty.** The spec is judged only when it holds
none of `*`, `$`, a backtick, `(`, `)`, `{`, `}`, `<`, `>`, `#`, a backslash or a line break, does
not start with a `name:` parameter or legacy prefix form, its quotes balance, every segment
between separators is non-empty, and no segment starts with `[[` or a shell keyword (`if`, `for`,
`case`, `!` and the rest). Why: each of those can make Claude
Code treat the line as unparseable (not split, so the rule's fate is undocumented), let a `*`
absorb a quoted separator, or turn a separator into part of a redirect or construct. A false
positive blocks a live grant; a miss only leaves a dead rule saved, as today.

**The suggestion is one exact rule per subcommand**, each `Bash(<subcommand as written>)`. No
wildcard is suggested, so step 4's wildcard question is not bypassed.

**`WebSearch(x)` is dead.** Tools reference, "WebSearch tool behavior": "WebSearch permission rules
take no specifier. A bare `WebSearch` entry in `allow` or `deny` is the only form." `WebSearch(*)`
is not flagged, since `Bash(*)` is documented as the bare form and the same may hold here.

**Left unflagged, named in the docstring:**
- Drive-letter rules: the permissions page says "On Windows, paths are normalized to POSIX form
  before matching. `C:\Users\alice` becomes `/c/Users/alice`", which normalises the called path;
  it says nothing on how a rule written with a drive letter is read.
- Mis-cased tool names: the tools reference says the names "are the exact strings you use in
  permission rules", and the errors page warns of an unknown name only for deny and ask rules; no
  page says whether a mis-cased allow name matches.
- `Bash(command:...)`: "Claude Code ignores it" sits in a section on deny and ask parameter rules,
  which also says allow rules "continue to use each tool's own specifier syntax".

**The escape rule moves above the steps**, so steps 2, 3 and 4 all read it once.

## Rejected alternatives

- Split on `&&`, `;` and `|` without reading quotes: `Bash(grep "a|b" x)` is one command.
- Judge rules with `$(...)`, subshells, heredocs or redirects through a fuller parser: not
  stdlib, and Claude Code's own parse of them is not documented.
- Judge a rule with `*` holding a separator: `Bash(echo * && b *)` matches `echo "x && b y"`.
- Treat a lone `&` as never a separator because of `2>&1`: redirects are already excluded, and
  the docs list `&`.
- Flag `WebSearch(*)`: undocumented, and the suggestion would be equivalent anyway.
- Flag mis-cased names against a built-in name list: the docs do not say the match is
  case-sensitive, and the list changes by version.
- Flag `Read(C:\...)` and suggest `//c/...`: undocumented for rules; issue stays open.
- State the escape rule in step 3 as a second copy: two copies drift.
