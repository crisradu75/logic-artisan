Trigger: real ambiguity, over which requirements are lite-only and which headings to restate.

## Decisions

- **Move only what names the lite path alone.** A requirement that both paths meet stays in
  `change-workflow`, so it is stated once.
  - Rejected: copying shared requirements into both specs, since the copies would drift.
- **Restate two headings, as removal plus addition.** One named a code part and one named the order of
  internal steps. Sentences and scenarios are unchanged, and no measured value moves here.
  - Rejected: renaming in place, since the repo's rules ask for REMOVED plus ADDED.
  - Rejected: restating the large-change requirement too, since it would pass the change budget.
