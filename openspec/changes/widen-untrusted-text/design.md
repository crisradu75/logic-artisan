# Design

Trigger: security (a rule that guards against injected instructions, shipped to every installing
repo).

## Decisions

- **Widen the one shared section; leave the pointers.** The checkpoint, report-upstream,
  multi-lite, lite-pr and autopilot pointers each name the source that step reads (PR titles,
  issue text) or cite the section by name, so they stay true. Why: the rule is stated once; a pointer that restated the full list
  would drift.
- **Keep the section heading.** The shared references README, DEVELOPER-GUIDE and the pinning
  test quote it, and "text
  other people wrote" still describes every source added. Why: renaming costs churn and buys
  nothing.
- **Say that the plugin's own scripts and guard hooks are not outside text.** A guard's block
  message and a skill script's output arrive as tool results; without the clause a reader could
  file them under "results from other tools" and discount a block. Why: the widened wording must
  not weaken a guard.
- **The reviewer-brief requirement stays as is.** Reviewers read the diff, file contents and issue
  or PR text with read-only tools; they fetch no page and call no connector.

## Rejected alternatives

- Restate the widened list in each pointer: copies drift from the one rule.
- A new section for web and tool text: two rules for one behaviour invite a gap between them.
- A hook that scans fetched content for injected requests: a pattern list cannot recognise prose
  requests reliably, and the plugin prefers prose to machinery.
