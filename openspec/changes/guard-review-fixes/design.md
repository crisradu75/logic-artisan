# Design

Trigger: security (guard hooks, a protected area).

## Decisions

**1. A `cd` ends at whitespace, the end of the text, a separator or a redirect.**
The word must still start a command, so `cdk`, `cd-tool` and `(cd)` stay allowed.
- Rejected: treating every `cd` word as a directive, because prose and arguments hold the word.

**2. The delete and write commands join the existing `..` ask; nothing new blocks.**
A person can mean `rm -rf ../old-copy`, as they can mean `cp x ../y`.
- Rejected: a block, because the write through `..` is an ask for the same reason.
- Rejected: extending `block-unsafe-recursive-delete`, because that guard is about links and resolves targets on disk.

**3. PowerShell parameters are read by name, shortened down to two letters.**
A known switch takes no value; any other parameter takes the next word, so `-Value ../x` is not a path.
- Rejected: reading every `..` word as a target, because a `-Value` or `-Exclude` would ask.

**4. A backtick before a newline joins lines in the git separator and the command tail.**
In bash that backtick opens a command substitution, so the reading can only add a prompt there.
The `&` of `>&` and `&>` no longer ends the tail, and the redirection is blanked whole so `&1` is not read as a path.
- Rejected: a separate PowerShell reader, because the guard does not know which shell runs the text.

**5. The two block guards catch only a JSON error.** Anything else raises to the dispatcher, which asks.
- Rejected: asking from inside each guard, because the dispatcher already owns that message.

**6. The missing-hook note is a note, never a prompt, and only when no `pre-push` file exists.**
It rides the destructive-git guard's shared deadline as its last git call, and is dropped when git cannot answer.
- Rejected: an ask on every push, because a repo that does not install the hook would be prompted on each one (owner decision 2026-12-29).
- Rejected: noting a hook that is not the plugin's, because a repo with its own `pre-push` chose it.
- Rejected: reading the push's target to note only pushes to the default branch, because reading a push's destination from its text is what the `pre-push` hook replaced.

**7. The firing log rolls over to one `firings.log.1` at 1 MB.**
- Rejected: trimming in place, because a rewrite cut short would lose the log.
