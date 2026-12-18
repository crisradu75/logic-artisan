---
name: review-change
description: "Pre-implementation review of an OpenSpec change: verify its claims and file and symbol references, size it, then review directly (small) or with three parallel agents (large). Reports only and edits nothing. Triggers: /cla:review-change, 'review the openspec change', 'check the change before I implement it'."
argument-hint: "[change-name]"
---

# review-change — pre-implementation review of an OpenSpec change

> **Copilot CLI support: unsupported.** Large changes require Claude Code's parallel agent
> dispatch; use Claude Code for the complete review workflow.

**Resolving `${CLAUDE_PLUGIN_ROOT}`.** A `references/` file opened with `Read` carries this
placeholder literally, and Bash does not expand it: an unset variable runs the command against
`/skills/...`. Replace it first with this skill's `Base directory` minus `/skills/<name>`, or with
the absolute path of any plugin file you have read, cut at `.../plugins/cla`.
If neither works, say so and stop. Detail: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/plugin-root.md`.

**Read `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/checklist.md` and follow it end-to-end.** It defines: change selection, parallel artifact reads, the 8 high-yield checks (`0a`–`0e`, `0j`–`0l`; a repo overlay may add `0f`–`0i`), the context-brief table format, the size gate (small vs large), the 3-agent dispatch (pointer to `references/dispatch.md`, read only for a large change), the weight and proof checks, and the final report shape + verdict rubric (READY / FIX FIRST / RETHINK).

Pass `$ARGUMENTS` (the change name, optional, once any flag below is taken off) through to Step 1 of the checklist.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Interface

What a calling skill passes and reads. A caller that invokes this skill relies on this section
only; a skill that reads `references/checklist.md` directly (spec-to-pr's Review) reads its steps.

- **Arguments:** the change name, or nothing (the checklist's Step 1 then infers or picks it).
- **Flags:** `--unattended` — nobody is there to answer. Without it the run is **attended**,
  whoever called it.
- **Mode:** reports only and edits nothing, attended or not. Attended unless `--unattended` is
  passed; with it, Step 1 never asks which change to review: several active changes and no name
  ends the run with `Stopped: change — <the active change names>`.
- **Report fields** (keep their spelling, since a caller matches it): the verdict, one of `READY`,
  `FIX FIRST` or `RETHINK`; each finding with its `Critical`, `Important` or `Suggestion` label;
  the `### Inherited obligations` section with one `HONOURED / VIOLATED / NOT ADDRESSED` line per
  entry when the caller supplied any; the `### Open questions` section; and, unattended only, the
  `Stopped:` line.

Review behaviour belongs in `references/checklist.md` (or `references/dispatch.md` for the dispatched agents) rather than in this shell, because `/cla:spec-to-pr`'s Review phase reads `checklist.md` directly, and `dispatch.md` only for a large change, never this file.
