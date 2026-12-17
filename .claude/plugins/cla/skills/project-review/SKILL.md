---
name: project-review
description: "CTO-level review of the whole repo (not a single change: review-change) — assesses vision, structure, requirements, architecture, and validation across the whole codebase. Triggers on /cla:project-review or natural language like 'review the whole project', 'CTO-level review', 'assess the codebase'."
allowed-tools: Read, Bash, Grep, Glob, Agent
---

# Project Review

> **Copilot CLI support: unsupported.** The workflow requires five concurrent Claude Code agent
> dispatches and explicit model routing.

Run a CTO-level review of this repo: **Step 0 build, lint and test → Step 1 snapshot → Step 2 five
parallel review agents → Step 3 aggregate and report.** Run it after several incremental changes,
before a pitch or demo, or for a fresh first-principles assessment.

**Each step names a reference in `references/`: read it before running that step.** The step text
here carries only what gates correctness. This skill is an orchestrator: agents read the files, and
only their conclusions come back (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`).

## What the repo is (read before reviewing)

Read `cla.io/project-facts.md` (workspace layout, backend, dataset location, i18n layers and
dev/build/test commands; run `/cla:cla-setup` when it is missing or stale) and the repo's own root
guidance doc and README for what the product is. `cla.io/overlays/project-review.md`, if present,
adds review rules specific to this repo (how an overlay is read:
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`); dispatched agents never load it, so
inject what it says. If `cla.io/project-facts.md` lacks a fact this skill needs and this skill's
overlay exists, the overlay may still hold the fact from an older setup: tell the user "run
/cla:cla-setup to move it".
When naming a product or domain concept in the report, prefer this repo's term from
`cla.io/terminology.md` if it covers the concept.

## Step 0: Build, lint and test

Reference: `references/baseline-checks.md`. Complete this before Step 2, because every agent receives
its output as pre-verified input. Print any FAIL immediately (`[Project Review] ⚠ {check}: {details}`),
then collect everything into the **Baseline Facts** table. Announce:
`[Project Review] Baseline checks complete — {n} PASS, {m} FAIL`

## Step 1: Collect project snapshot

Reference: `references/aggregate-and-report.md`. Build the compact **Project Snapshot**; with the
Baseline Facts table it is the whole brief every agent receives, so paste no file contents into the
prompts. Announce: `[Project Review] Launching 5 review agents...`

## Step 2: Launch five review agents in parallel

Reference: `references/review-agents.md` for the prompts, `references/review-criteria.md` for the
rubric. Dispatch all five agents in one message via the Agent tool (`subagent_type:
"cla:repo-reviewer"`, which can only read and search, so anything that needs a command ran in Step
0). Each receives the Project Snapshot, the Baseline Facts table, its dimension criteria and the
standard instructions.

**Model per agent** (pass an explicit `model:`; why: "Review-agent dispatch" in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`):
- **Agent 1 (Vision & Clarity) and Agent 4 (Architecture & Design) → `model: "opus"`**
- **Agents 2, 3, 5 (Structure, Requirements & Specs, Validation & QA) → `model: "sonnet"`**

## Step 3: Aggregate and report

Reference: `references/aggregate-and-report.md`. Wait for all five agents, then deduplicate, merge,
extract recommendations and print the report.

**Compute verdict from dimension grades.** Leave N/A dimensions out of every count. Take the first row that matches:
| Verdict | Criteria |
|---------|----------|
| **NEEDS WORK** | Two or more D grades, or more than half of the graded dimensions C or D |
| **EXEMPLARY** | Every graded dimension A or B |
| **STRONG** | No D, at most one C |
| **SOLID** | Any other set of grades |

The report is the whole output — this skill persists no state across runs.
