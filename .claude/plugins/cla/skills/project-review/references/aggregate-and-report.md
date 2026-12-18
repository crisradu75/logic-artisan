# Project Review — Snapshot, Aggregation and Report Template

The recipe for Step 1 and Step 3; the verdict rubric stays in `SKILL.md`.

## Step 1 — Project Snapshot template

The shape below is a generic template — fill the `Apps`/`Packages`/`Backend` lines from
`cla.io/project-facts.md`'s "Workspace shape"; `Dataset` stays dynamic (counts read live from the dataset itself):

```
Project: <this repo's name> (<its workspace/monorepo shape>)
Apps:     <one clause per app: name (one-line role)>
Packages: <one clause per shared package: name (one-line role)>
Backend:  <this repo's own backend project, if any>
Dataset:  <this repo's own domain-vocabulary/dataset counts and where they live, if applicable>
Active OpenSpec changes: {count from ls openspec/changes/ excluding archive/}   Archived: {count from openspec/changes/archive/}
Build: {PASS/FAIL}   Lint: {PASS/FAIL}   Tests: {PASS/FAIL}
```

Agents read specific files themselves, so the snapshot names paths rather than quoting files.

## Step 3 — Aggregate and report

Wait for all five agents. Then:

1. **Deduplicate:** If two agents found the same gap, keep the more specific version.
2. **Merge mechanical + qualitative:** Combine FAIL items from Step 0 with agent findings. Build/lint/test FAILs count as gaps in Validation or Architecture.
3. **Compute verdict:** per the rubric table in `SKILL.md`, "Step 3: Aggregate and report".
4. **Extract top recommendations:** the 3-5 highest-impact gaps, prioritized by: core-flow impact (the product's primary user path), real breakage risk (broken build, corrupted core calculations, missing translations, tenant-isolation holes) over aesthetics, and actionability.

Print the full report:

```
## Project Review: {repo}
**Date:** {today}  |  **Reviewer:** Claude (CTO-level review)

### Baseline Checks
{n} PASS, {m} FAIL
{list any FAILs with one-line details}

### Dimension Grades

| Dimension | Grade | One-line summary |
|-----------|-------|-----------------|
| Vision & Clarity | {A-D} | {summary} |
| Structure & Organization | {A-D} | {summary} |
| Requirements & Specs | {A-D} | {summary} |
| Architecture & Design | {A-D} | {summary} |
| Validation & Quality | {A-D} | {summary} |

### Verdict: {verdict}

{1-2 sentence overall assessment}

### Top Recommendations (priority order)
1. **{recommendation}** — {why it matters, what to do}
2. ...

### Detailed Findings
#### {dimension} — Grade: {grade}
**Strengths:** … **Gaps:** …
(repeat for all five dimensions)
```

Write each finding in a line or two. The report should be scannable in one screen. To compare a
run against the last one, read the prior report.
