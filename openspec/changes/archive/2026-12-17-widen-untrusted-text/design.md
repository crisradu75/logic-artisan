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
- **Name only tools that bring in outside content.** The repo's own command output (tests, git,
  builds) and a plugin script's own result are evidence the steps act on; a guard hook's block
  still stops the command; outside text any of them quotes or relays stays material. Why: a bare
  "other tools" would swallow test output and discount a block, and a blanket trust of script
  output would let relayed text (a PR title, a branch name) pass as a step.
- **The reviewer-brief requirement stays as is.** Reviewers read the diff, file contents and issue
  or PR text with read-only tools; they fetch no page and call no connector.

## Rejected alternatives

- Restate the widened list in each pointer: copies drift from the one rule.
- A new section for web and tool text: two rules for one behaviour invite a gap between them.
- A hook that scans fetched content for injected requests: a pattern list cannot recognise prose
  requests reliably, and the plugin prefers prose to machinery.
