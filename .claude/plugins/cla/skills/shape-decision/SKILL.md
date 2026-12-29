---
name: shape-decision
description: "Shape a decision by walking through choices one at a time with pros/cons and a recommended pick. Writes a decision file to cla.io/decisions/. Triggers on /cla:shape-decision or natural language like 'help me decide between X and Y', 'shape this decision', 'decision file', 'walk me through the options'."
argument-hint: "[topic]"
allowed-tools: Read, Grep, Glob, Write, Edit
---

# /cla:shape-decision

**Topic:** $ARGUMENTS

If no topic was given, infer it from the conversation (the latest open question or problem) and say what you inferred.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Interface

What a calling skill passes and reads. A caller relies on this section only.

- **Arguments:** the topic, or nothing (inferred as above).
- **Flags:** `--unattended` — nobody is there to answer. This skill runs attended only, because
  every decision in it is the user's answer: with the flag it asks nothing, writes nothing and
  ends with `Stopped: shape-decision — needs a person to answer`.
- **Mode:** attended unless `--unattended` is passed, which ends the run as above. The decision file is not written without the user's explicit yes ("Decision Summary"); the one write made before that is a settled term's entry in `cla.io/terminology.md` ("Domain terminology").
- **Report fields:** the path of the decisions file written under `cla.io/decisions/`, or that
  nothing was written; and, unattended only, the `Stopped:` line.

A good decision covers every load-bearing concern and spends no question on detail that would not change the outcome. Stop on clarity, never on a question count.

Before the first question, read `references/question-form.md`. Every question follows it.

## Start

**Ground in this repo.** Unless the topic is purely abstract or a personal preference, read before the first question, and say what you read:

- Always: the repo's instruction files, the root `CLAUDE.md` and `AGENTS.md` (read both when both exist) and `cla.io/project-facts.md` if present, including for a topic about the repo's own tooling or workflow.
- For code behaviour: the capability specs, the docs `cla.io/project-facts.md` lists under "Doc-sweep paths", and any deferred-items tracker (a parked decision is context, not something to re-litigate).
- For naming: `cla.io/terminology.md`, if present.

## The axis list

Before the first question, list the axes this decision turns on, starting from this checklist. The first three are always listed, and the opening shows each as an upcoming question or with its own Noted line:

- **Reversibility**: what undoing it costs once shipped, including anything published that cannot be withdrawn.
- **Downstream consumers**: who reads, calls, installs or depends on what changes, in this repo and beyond it.
- **Release**: how it ships to others and what version class the repo's rules give it, or that nothing ships.
- **Smaller option**: should this be built at all, and is there a smaller thing that does the job?
- **Edge cases**: the inputs, states, platforms and orderings the decision must survive.
- **Design elegance**: does the option fit the existing design, or bolt onto it?
- **Invariants**: the owner's rules and the written repo rules the decision must keep, as checkable statements a later spec can test ("an unknown is null, never a confident zero").
- **Outside service**: a topic that adds a call to a vendor, an API or a model provider lists these six as axes, each with its own level:
  - rate limits
  - timeout and retry
  - cost or usage caps
  - logging and personal data in payloads
  - abuse and injection
  - testing output that is not deterministic

Leave off any other axis that plainly cannot apply.

Add any axis specific to the topic, and one axis for each of the following, entering at Partial: each rule in the instruction files that bears on an option, named with its source, and every concern that earlier research in this conversation (a file read, an agent's report) or your repo read surfaced. Carry these earlier facts forward, so a concern already settled is not asked again and a known one is not dropped.

Each axis has one level:

- **Clear**: it shows its evidence, either `Qn: "<the fragment of the user's answer that settles this axis>"`, or a line `**Noted, not asked:** <concern> — <why no plausible answer could change the decision, or that the user declined to answer>` (a Noted line). If no fragment can be quoted, the axis is Partial. Accepting or deferring a risk is an answer; quote it.
- **Partial**: something is known, but a plausible answer could still change the decision.
- **Missing**: nothing is known yet.

A checklist axis that applies gets its own question or its own Noted line.

## Opening

State the topic. Say once that the user can revise any earlier answer, in their own words. Show the axis list with levels and the Noted lines. Name the research you mapped: "Prior research: <the reads and reports mapped>", or "Prior research: none." Then ask the first question.

## Asking

Ask one question at a time and wait for the answer. Pick the Partial or Missing axis whose answer would most change the decision. If you cannot name the decision a question unlocks, do not ask it; give the axis a Noted line instead.

After each answer, show one line per axis whose level changed, with its evidence; an answer clears only the axes it settles. A new axis an answer raises enters at Missing. When an answer changes the chosen option, or the user revises an earlier answer, re-check every Clear axis and Noted line; one whose reason no longer holds goes back to Partial.

Stop asking when every axis is Clear by the rule above and no cold-check finding (below) still has an asking left.

## Cold check

Before the summary, test the decisions cold: "Assume this failed in six months: why?" and "What simpler option exists?" For each, show one line citing what you examined; a citation is a file this run read or an answer by question number. Dismissing an option needs a reason that points at a citable fact; a dismissal without one is a finding. A real finding enters the axis list at Partial and becomes one more question. If the answer contradicts an earlier decision, raise that before writing anything. If the answer leaves the finding unsettled, ask it once more; if it is still unsettled, it stays Partial, and the Decision Summary shows it as Partial and marks contested any earlier decision it contradicts. A finding the user declines to answer becomes a Noted line.

## Decision Summary

Show a compact table: each question, the chosen option with any caveat the user attached, and its one-line rationale; mark contested a decision an unsettled cold-check finding contradicts. Under it, list every Noted line, then the final axis list with each axis's level and evidence, so the user sees why the questions stopped.

Then ask one plain y/n question, for example "Write this to `cla.io/decisions/<file>`? (y/n)". Do not write the decision file without an explicit yes.

## Persisting the decision

On a yes, use `Write` to save `cla.io/decisions/{topic-slug}-{date}.md` at the repo root, with a short kebab-case slug and today's date as `YYYY-MM-DD`. If that name exists, append `-2`, `-3`, and so on; never overwrite. Keep it lean enough to resume cold, without the pros and cons of rejected options. Include only:

- The topic, and what was inferred if it was not given
- Each question asked, the chosen option, and its one-line rationale
- The final Decision Summary table, with its **Noted, not asked** lines
- A short closing note on why the decision matters and the natural next step. When it ends in a recommendation to build, name a path per change, with a one-line reason from the Stakes section of `cla.io/project-facts.md`: `/cla:lite-pr` by default, and `/cla:spec-to-pr` for a change that touches a protected area (defined in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, "What is protected") or behaviour shipped to other repos. A path the user states replaces this default.

## Domain terminology

Most runs touch no term; do not hunt for one. Only a term specific to this repo's own product or code counts; a general programming idea needs no entry. If the user uses such a term differently from its entry in `cla.io/terminology.md`, ask which meaning holds. When an answer settles such a term, write the entry at once, creating the file if absent, in the format of `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/terminology-format.md`.
