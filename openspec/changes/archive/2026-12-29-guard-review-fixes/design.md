# Design

Trigger: security (guard hooks, a protected area).

## Decisions

**1. A `cd` ends at whitespace, the end of the text, `;`, `&`, `||` or a redirect, not at a single `|`.**
A piped `cd` runs in a subshell, and `ls|cd|pwd)` is a `case` pattern.
The word must still start a command, so `cdk`, `cd-tool` and `(cd)` stay allowed.
- Rejected: treating every `cd` word as a directive, because prose and arguments hold the word.

**2. The delete and write commands join the existing `..` ask; nothing new blocks.**
A person can mean `rm -rf ../old-copy`, as they can mean `cp x ../y`.
- Rejected: a block, because the write through `..` is an ask for the same reason.
- Rejected: extending `block-unsafe-recursive-delete`, because that guard is about links and resolves targets on disk.

**3. PowerShell parameters are read by name: a path or destination down to two letters, a switch down to one.**
A known switch takes no value; any other parameter takes the next word, so `-Value ../x` is not a path. A comma list is one operand, and with the source named by `-Path` the first operand is the destination.
- Rejected: reading every `..` word as a target, because a `-Value` or `-Exclude` would ask.

**4. A backtick before a newline is joined only in a command the PowerShell tool runs.**
The destructive-git guard blanks it before reading, keeping every offset. In bash a backtick at a line end usually closes a command substitution; joined there, the next line's `-n` turned a `git clean -fd` into a dry run and dropped its prompt.
The `&` of `>&`, `<&` and `&>` no longer ends the tail, and the redirection is blanked whole so `&1` is not read as a path.
- Rejected: admitting the backtick in the shared separator and tail patterns, because they cannot know the shell (the first cut did this, and review showed the lost prompt).
The guard reads the command both joined and as written and asks if either reading does, on one shared deadline, because telling a real continuation from a backtick that ends a comment or is escaped needs a PowerShell parser, and a wrong join loses a prompt. The price is a prompt on a flag that follows such a backtick.
- Rejected: not joining after a `#` or an escaped backtick, because the comment test read no quoting (`"fix #12"` hid a continued flag) and its pattern backtracked on a long run of backticks (found in the re-check).
- Rejected: requiring a blank before the backtick, because a substitution closed after a blank is still misread.
- Rejected: reading the joined text alone, because a backtick ending a comment then joined two commands (found in the second review).

**8. In a PowerShell tool's command the `..` check reads a backslash as `/`.** It separates path parts there and escapes nothing; read as bash, `Remove-Item ..\x` was never seen.
The command is checked both ways and the findings merged, because it may also hold bash text where the backslash escapes.
- Rejected: leaving it a documented miss, because it is the usual Windows spelling.

**5. The two block guards catch only a JSON error.** Anything else raises to the dispatcher, which asks.
- Rejected: asking from inside each guard, because the dispatcher already owns that message.

**6. The missing-hook note is a note, never a prompt, and only when no `pre-push` file exists.**
It rides the destructive-git guard's shared deadline as its last git call, and is dropped when git cannot answer.
- Rejected: an ask on every push, because a repo that does not install the hook would be prompted on each one (owner decision 2026-12-29).
- Rejected: noting a hook that is not the plugin's, because a repo with its own `pre-push` chose it.
- Rejected: reading the push's target to note only pushes to the default branch, because reading a push's destination from its text is what the `pre-push` hook replaced.

**7. The firing log rolls over to one `firings.log.1` at 1 MB.**
- Rejected: trimming in place, because a rewrite cut short would lose the log.
