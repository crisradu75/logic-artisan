# overlays — what a repo's overlay may change

A repo's `cla.io/overlays/<skill>.md` adds rules to a skill or narrows its rules. It does not relax a stop, a protected-area rule (as "What is protected" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md` defines it), or a report field another skill reads.

When an overlay line tries to, the skill follows its own rule and tells the user which overlay line it did not apply. The rest of a report's format (order, wording, extra sections) is the repo's to change.

## Skills that read their overlay

Each skill below reads `cla.io/overlays/<its name>.md` when the file is present and applies it within the limits above; its `SKILL.md` points here. An absent overlay changes nothing.

annotate, autopilot, checkpoint, cla-setup, codify-learnings, diagnose, feedback, lite-pr, multi-lite, multi-pr, multi-spec, new-worktree, project-review, report-upstream, review-change, right-model, save-permissions, shape-decision, spec-to-pr, spec-to-pr-retro.

## Report fields other skills read

Keep a field's spelling as written; the reader matches it. Each row ends with the skill that reads the field.

- `lite-pr` ship report: the branch name and the PR number it opened (read by `multi-lite`).
- `lite-pr` review reports: each blocking finding's severity, file:line, the fix and any surviving mutant, to count deferred findings (read by `multi-lite`).
- `spec-to-pr` Handoff Test row: the `full gate: green|red on <sha>` or `skipped (<reason>)` line (read by `multi-pr`).
- `spec-to-pr` Handoff sections "Deferred Known Issues" and "Rejected remedies, still open" (read by `multi-pr`).
- `spec-to-pr` Handoff `HONOURED / VIOLATED / NOT ADDRESSED` lines, one per inherited entry (read by `multi-pr`).
- `spec-to-pr` Handoff `Stopped:` and `Scope finding:` lines, under `--unattended` (read by `multi-pr` and `autopilot`).
- `lite-pr` report's `Stopped:` line, under `--unattended` (read by `multi-lite` and `autopilot`).
- The `Risk:` line `spec-to-pr` Ship writes in the PR body (read by `spec-to-pr` Revise).
