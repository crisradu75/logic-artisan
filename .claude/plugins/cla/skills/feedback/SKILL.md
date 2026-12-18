---
name: feedback
description: "Capture the user's notes one at a time, ground each read-only in the repo, and consolidate them into a dated triage doc under cla.io/feedback/ grouped by area with severity. Triage, not a fix or a decision (that is shape-decision). Triggers: /cla:feedback, 'take these notes one at a time', 'capture my feedback'."
argument-hint: "[optional first note | (empty = start interactive capture)]"
allowed-tools: Read, Grep, Glob, Write
---

# /cla:feedback — capture feedback notes → one consolidated, grounded triage doc

Walk through the user's feedback notes **one at a time** until they say they're done. For each note, ask a clarifying question only when the note is genuinely ambiguous, then do a light read-only pass over the repo to attach concrete context (which file/component the note is about, a probable root cause where it's clear). Once the user is done, consolidate everything into a single dated markdown doc under `cla.io/feedback/` — grouped by area/screen, severity-tagged, with near-duplicate notes merged after the user confirms each merge.

This is a **capture-and-triage** skill. It does not decide *how* to fix anything (that is `/cla:shape-decision`, one question at a time) and does not deep-dive to confirm a root cause. The consolidated doc describes problems, not solutions.

`cla.io/feedback/notes.md` is the user's freeform scratch inbox, and this skill does **not** own or rewrite it. A run may read it as input, only with the user's yes (Phase 0). Clearing `notes.md` afterward is the user's explicit call, never automatic, because the bullets are theirs. The only file this skill writes is its own new dated deliverable, `cla.io/feedback/feedback-<slug>-<YYYY-MM-DD>.md`, so nothing existing is clobbered.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Phase 0 — Open the session

1. Derive a short kebab-case `<slug>` for this session (from the user's stated theme, or `session` if none given) and the target path `cla.io/feedback/feedback-<slug>-<YYYY-MM-DD>.md`. If that exact file already exists (same slug, same day), append a numeric suffix (`-2`, `-3`, …) rather than overwriting an earlier run.
2. **Offer to seed from the inbox.** If `cla.io/feedback/notes.md` exists and is non-empty, ask once whether to pull its current bullets into this session as starting notes (each still goes through the clarify + grounding loop below) or to start fresh. Don't silently ingest it.
3. **Create the deliverable file immediately with a "Raw captured notes" section, before the first note is captured, so a crash mid-session loses nothing.** Each note is appended there as it is captured; grouping and merging happen at "done", not in conversation memory.
4. Then, if `$ARGUMENTS` carries a first note, treat it as the first captured note and enter the loop with it; otherwise enter the loop and ask for the first note.

## Phase 1 — The capture loop (one note at a time)

Repeat until the user says they're done ("done", "that's all", "finish", etc.):

1. **Take one note.** Ask for the next note (or use the seeded/`$ARGUMENTS` one). One note per turn — don't batch.
2. **Clarify only if genuinely ambiguous.** If the note is already clear and actionable, do **not** invent a question — just proceed. Ask only when the note's target surface, behavior, or expectation cannot be determined (e.g. "which screen?", "is this a bug or a preference?"). Capture the user's answer into the note.
3. **Light read-only grounding pass.** A few `Grep`/`Read`/`Glob` calls (read-only — **never edit or overwrite source files, never run the app**, because this is capture, not investigation) to attach:
   - the relevant file(s)/component/symbol,
   - a **probable** root cause where the code makes it clear, labeled `probable cause (unverified):` so it is never mistaken for a confirmed diagnosis,
   - a severity tag (`bug-crash` / `bug` / `polish` / `enhancement` / `question`) and an area/screen tag.
   If grounding is inconclusive, say so and move on.
4. **Append the enriched note** to the deliverable's "Raw captured notes" section and confirm it back in one line.
5. Loop.

## Phase 2 — Consolidate (on "done")

Rewrite the deliverable **in place**: the "Raw captured notes" section is replaced by the final structured form, so the finished file is the clean triage doc, not a transcript plus a summary.

1. **Group by area/screen.** Cluster notes under headings for the surface they touch (e.g. "Settings page", "Search results", "Export").
2. **Severity-tag every entry** using the Phase 1 tags, so a downstream `/cla:shape-decision` pass can prioritize.
3. **Merge near-duplicates — but only with per-merge confirmation.** When two or more notes are the same issue, propose the merge to the user first — show which notes would be fused and the combined entry (union of all repro context) — and merge only on confirmation. If no merge candidates are detected, this step is silent.
4. Write the final doc: a short header (session slug, date, source — including whether `notes.md` was seeded), then the grouped/tagged/merged entries, each with its file/component context and any labeled probable-cause hypothesis.

## Phase 3 — Report & hand off

- Report the deliverable path and a one-line summary (N notes → M consolidated entries across K areas; how many merges were made).
- **Point at the next step:** `/cla:shape-decision` (per entry or per theme) decides the fix approach.
- Say that `notes.md` was only read, not modified, and that the dated doc is written but uncommitted: committing it, and clearing the inbox, are the user's call. This skill runs no git.
