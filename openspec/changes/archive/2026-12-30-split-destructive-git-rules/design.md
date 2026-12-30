## Context

Trigger: security. The moved code decides which destructive commands ask first, so a slip in the move
could silence a prompt.

## Decisions

- **One module per verb family**, each named `_destructive_git_<family>.py`:

  | Module | Holds |
  |---|---|
  | `common` | where a flag ends, the directory an invocation runs in, drive paths |
  | `reasons` | every reason string, and the "why it could not run" suffix |
  | `push` | forced push, a skipped push guard, a mirror push |
  | `discards` | hard reset, checkout, restore, forced switch, clean |
  | `branch_stash` | forced branch delete, a saving stash |
  | `history` | rebase, rebasing pull, branch reset, merging switch |
  | `merges` | a merge by `gh` or through its API, and the merge override |

  Why: a rule and the measurements in its comments are read together.
  - Rejected: patterns in one module and functions in another. It splits each rule from its reasons.
  - Rejected: branch reset beside branch delete. It shares its word reader and probes with rebase and
    pull, not with delete.

- **The reasons sit in one module, not with their family.** Why: the decision, the probes and most
  tests need reasons from several families at once, and reading the prompt's wording is one job.
  - Rejected: each reason in its family. A test that looks a reason up by name would need to know
    which family owns it.

- **The old module is removed, not kept as a re-export.** Why: a test that replaces a name on a
  re-exporting module changes nothing the code reads, so it passes while testing nothing. With the
  module gone, a stale import or patch fails at once. No other repo imports it: it is a private helper.
  - Rejected: a thin re-export. Fewer test edits, but it keeps that silent failure, and the mutation
    batch and importers would have two homes for every name.

- **Dependencies run one way:** family modules import `common`, `_shell_read` and `_shell_text`, never
  each other. `reasons` imports nothing.
