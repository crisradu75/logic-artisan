# model + effort routing (single source of truth, repo-wide)

Every dispatched sub-agent in `/cla:spec-to-pr` is routed to a model (and, where the mechanism allows, an
effort level) chosen to keep quality at the judgment-critical points while spending cheaply on the
mechanical bulk. This file is the ONE place the routing table lives — SKILL.md and the workflow
diagram point here; change routing HERE and reflect it in those pointers, never fork the table.

**Shared.** This is the repo's single routing source for *all* dispatched
review work: `review-change/references/dispatch.md` (the checklist's Step 4 3-agent dispatch) and `project-review/SKILL.md`
(Step 2 5-agent dispatch) both route by the "Review-agent dispatch" section below. Keeping one table
means the "reviewer runs at the top tier, structured-rubric work runs a tier down" posture is
consistent wherever agents review code — see that section for why each review dimension gets the tier
it does.

**Palette:** `opus` / `sonnet` / `haiku` only. (No `fable` — none of these dispatches are
creative-writing-shaped work, so there's no fit for it here.)

**Why routing is possible at all:** the orchestrator's own main-loop turns run at whatever model the
*session* was launched with — the skill cannot change that mid-run. Routing therefore applies only to
**dispatched** work. Only one mechanism is used to set effort, and only when a user has opted in:

| Mechanism | Model knob | Effort knob | Used for |
|---|---|---|---|
| `Agent(subagent_type, model:)` | yes (per call) | optional `effort:` per call; the tool says to set it only when the user or a skill explicitly asks, so this plugin leaves it inherited, except `/cla:right-model`, which passes the effort it recommends | Implement delegate, Revise round 1 (default) and round ≥2, escalate-up dispatches, `fact-gatherer`/`doc-sweeper` dispatches |
| `Workflow` `agent(prompt, {model, effort, agentType, schema})` | yes | **yes** (per call) | Revise round 1 fan-out ONLY, and only when the user has opted into workflows |
| `${CLAUDE_PLUGIN_ROOT}/agents/*.md` frontmatter | yes (`model:`) | yes (`effort:`); unused by our agents | our own agents: the helpers `fact-gatherer` and `doc-sweeper`, and the reviewers |

Every agent we own is read-only (`Read`/`Grep`/`Glob` only) and pins a model in its frontmatter.
The two haiku helpers are caller-scoped: they never guess a documentation surface or a symbol to
check; the dispatching phase always supplies the exact list.

## Which reviewers: read-only or full-tool

Each PR reviewer role exists twice. Which one to dispatch depends on whether the change touches a
protected area: what "What is protected" in `blocking-findings.md` names, or a guard hook.

| The diff | Dispatch | Its tools |
|---|---|---|
| touches no protected area | `cla:code-reviewer`, `cla:silent-failure-hunter`, `cla:comment-analyzer`, `cla:pr-test-analyzer`, `cla:type-design-analyzer` | read and search only; cheaper |
| touches a protected area | `pr-review-toolkit:code-reviewer`, `pr-review-toolkit:silent-failure-hunter`, `pr-review-toolkit:comment-analyzer`, `pr-review-toolkit:pr-test-analyzer`, `pr-review-toolkit:type-design-analyzer` | Bash and Edit too, so it can run a command to check a finding |

**Unsure means protected.** Judge it from the diff before the first dispatch. A later pass is judged
on the diff it reviews, and moves to the full-tool set when that diff touches a protected area; it
does not move back. This chooses the agent only: "Review sizing by risk" below still chooses the
roles and models. It covers pull-request reviews; `project-review` reviews no change and uses
`cla:repo-reviewer`.

Pass `model:` on EVERY dispatch: the tier follows the diff's risk, which an agent file cannot know.
`code-reviewer` runs on `sonnet` at low risk and `opus` at high, `silent-failure-hunter` on `opus`,
`comment-analyzer` on `sonnet`. A per-call `model` overrides the agent file's. Either set gets the
change the same way: the dispatching phase writes it to a diff file outside the working tree and
names its absolute path in the prompt, beside the diff-review rule
(`_shared/references/subagent-brief.md` slot 3). For a full-tool reviewer that rule is the only
thing that stops a git command or an edit.

## Routing table

| Dispatch | Model | Effort | Mechanism |
|---|---|---|---|
| Propose authoring, Review verdict, Revise triage | inline (session) | session | main loop — escalate-up (Propose authoring + verdict seconding of RETHINK or Critical-bearing FIX FIRST ONLY; triage stays at session model) when session < Opus |
| Review Step-2 fact-gathering offload (large changes) | haiku | inherited | `${CLAUDE_PLUGIN_ROOT}/agents/fact-gatherer.md` |
| Cross-PR / `.claude/`-meta doc-staleness sweep | haiku | inherited | `${CLAUDE_PLUGIN_ROOT}/agents/doc-sweeper.md` |
| Revise R1 — `code-reviewer`, `silent-failure-hunter` | per "Review sizing by risk" below (opus on a high-risk diff; `model:` is passed on every dispatch) | inherited (medium only on the opted-in `Workflow` path) | `Agent`; the set "Which reviewers" above gives (`Workflow` `agent()` only if opted in) |
| Revise R1 — `pr-test-analyzer`, `type-design-analyzer`, `plugin-dev:skill-reviewer` | sonnet; `plugin-dev:skill-reviewer` on a prose-dominant diff per "Review sizing by risk" below | inherited (medium only on the opted-in `Workflow` path) | `Agent` (`Workflow` `agent()` only if opted in) |
| Revise R1 — `comment-analyzer` | sonnet | inherited (medium only on the opted-in `Workflow` path) | `Agent`; the set "Which reviewers" above gives (`Workflow` `agent()` only if opted in) |
| Implement big-mechanical delegate (sized trigger — see SKILL.md Implement), the Revise fix-delegate, and any other agent that implements | per "The implementer's model" in "Review sizing by risk" below, by the work's risk | inherited | `Agent(model:)` |
| `multi-spec` Phase 3 per-change proposal authoring | opus: authoring sets the premise every later phase builds on, the same tier as Propose authoring's escalate-up | inherited | `Agent(subagent_type: "claude", model:)`, one call per change |
| Revise round ≥2 (scoped fix-diff) | round 1's reviewers and tiers, at its final level and never lower; see "Review sizing by risk" below | inherited | `Agent(model:)` |
| Ship / Archive / Handoff / prechecks / Test runs | inline, unchanged | — | no dispatch |

<!-- economy-rules-file:review-sizing:begin -->
## Review sizing by risk

This section holds the ONE review-sizing table. No other skill file copies a row. A round is one
review pass over the pull request; round 1 is the first.

**The risk call.** The agent that opens the pull request judges the risk from the diff. It does not
read a per-repo list. A diff is high risk when it shows any of these signals:

- writes or deletes of files or data
- money or scoring
- auth or secrets
- guard hooks and checkers
- concurrency
- changes to agent instructions (skills, prompts and agent definitions)

**Unsure means high.** A prose-dominant diff is high risk, because prose that steers an agent ships
like code. It also puts the skill reviewer (`plugin-dev:skill-reviewer`, where installed) on Opus,
alongside the two bug-hunters.

**Prose-dominant** means more changed lines in files that steer an agent (skill, prompt and
agent-definition files, such as `.md` files under `skills/`) than in every other file, counted by
changed lines per file. Files that steer an agent count wherever they live; a README or
docs-tree diff outside `skills/` is not prose-dominant.

**The PR-body line.** The pull-request body carries one line: `Risk: <level> — <reason>; reviewers: <list>.`
It stays on one line, so a grep over PR bodies can audit the call. The first review pass reads this
line. It raises the level to high if the diff shows a signal the line missed.

**A missing line means high.** If the line is missing, unreadable or names an unknown level, treat the
diff as high risk. Say so in your report.

| Risk | Reviewers | Model |
|---|---|---|
| Low risk, docs | `comment-analyzer` | Sonnet |
| Low risk, code | `code-reviewer` | Sonnet |
| High risk | `code-reviewer` + `silent-failure-hunter` | Opus |

On a prose-dominant diff, add the skill reviewer (`plugin-dev:skill-reviewer`, where installed) on
Opus to the high-risk reviewers.

**A second review pass** (round 2) runs only after round 1 applied a protected-area fix
(a fix touching a protected area: what the Stakes section of `cla.io/project-facts.md` names, or with no such section money, personal data, accessibility, the user's own files or anything shipped to other repos, and always security, safe writes to a user's files or honesty claims; or a guard hook; or a re-entry for still-open
findings), and only while the repo's limit on review passes allows it. Round 2 reviews the
fix diff with the same reviewers, at round 1's final level, never lower (judged after any raise or missing-line default).

**The implementer's model.** The same risk call sets the model of an agent that implements: one
that edits files and runs tests, such as a coding delegate, an agent that applies review fixes, or
the author of a small fix pull request. Judge the work before it starts, from what it will change,
by the signals above; unsure means high. A fix applied after a review round uses that round's
final level. This is the one implementer table; other files point here.

| Risk | Implementer model |
|---|---|
| Low risk | Sonnet |
| High risk | Opus |
<!-- economy-rules-file:review-sizing:end -->

### Artifact-class override — a prose-dominant diff promotes the prose reviewer

The routing table tiers by **reviewer archetype**: bug-hunters get opus on high-risk diffs because a missed bug ships,
rubric-appliers get sonnet because the rubric carries the judgment. That split silently assumes the
artifact under review is *code*.

In a repo whose behaviour lives in markdown, it isn't. A `SKILL.md` edit ships like code and
nothing compiles it: no typechecker, no test that executes the prose, and a wrong instruction
reaches every consuming repo on the next release. For that diff `plugin-dev:skill-reviewer`
occupies the position `code-reviewer` holds for a Python diff. A prose-dominant diff is high risk.

Decide it mechanically: `git diff --numstat origin/<pr-base>...HEAD`, summing the changed lines of
the files that steer an agent against everything else. The definition (files that steer an agent,
wherever they live) is the one in "Review sizing by risk" above. Keep this recipe in step with the
prose-dominant row of `spec-to-pr` Revise.

All six Revise agents are dispatched by their full registered `subagent_type`: the five reviewer
roles with the prefix "Which reviewers" above gives, and `plugin-dev:skill-reviewer`. The run-log
ledger key stays the **bare** name for the first five (see
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`) since `plugin-dev:skill-reviewer` has no bare form.

## Review-agent dispatch (shared: spec-to-pr Review + review-change + project-review)

The `Revise` table above routes the PR-review (post-Ship) agents. The *pre-implementation* review
dispatch — the 3-agent `review-change` fan-out and the 5-agent `project-review` fan-out — routes here
too, on the same "top tier for premise-level judgment, one tier down for structured-rubric
application" principle:

| Dispatch | Model | Effort | Mechanism |
|---|---|---|---|
| `review-change` Agent 1 — **Design Reviewer** (feasibility, premise, core-calculation integrity, "the whole approach is wrong" class) | opus | inherited | `Agent(model:)` |
| `review-change` Agents 2 & 3 — **Task Reviewer**, **Spec & Codebase Reviewer** (structured rubric application over tasks/specs) | sonnet | inherited | `Agent(model:)` |
| `project-review` Agent 1 (**Vision & Clarity**) + Agent 4 (**Architecture & Design**) — the two premise/judgment-heavy dimensions | opus | inherited | `Agent(subagent_type: "cla:repo-reviewer", model:)` |
| `project-review` Agents 2, 3, 5 (**Structure**, **Requirements & Specs**, **Validation & QA**) — rubric-application over structure/specs/tests | sonnet | inherited | `Agent(subagent_type: "cla:repo-reviewer", model:)` |

Rationale mirrors the high-risk bug-hunter economics (see "Why high-risk diffs keep the bug-hunters on Opus"): the design/architecture/vision reviewers
catch the expensive "the premise itself is wrong" class, where a cheaper model's miss ships a bad
design; the task/spec/structure/validation reviewers apply a well-specified rubric where sonnet is
sufficient. **These dispatches are `Agent`-based, and this plugin leaves effort inherited** (the session's —
see the mechanism table above); only an opted-in Revise round-1 `Workflow` fan-out sets effort per call (and `/cla:right-model` on its own dispatch); on the default `Agent` path round 1 inherits the session effort, as round 2 onward does.

**Which branch is the normal path depends on how the session was started, so check rather than
assume.** Every rule below phrased as "when the session is sub-Opus" applies only when it actually
is, and the "no-op on an Opus session" branch applies otherwise. Neither is the default in the
abstract: a launcher pins a model, and a launcher's pin is a local decision that changes.

Read the session's own model rather than a documented default. **When the session is below Opus,
budget for escalate-up as a per-run cost, not an occasional one:** a normal `spec-to-pr` run pays
an extra opus `Agent` dispatch for Propose authoring and for each Agent-1-class review dispatch (plus a verdict second on RETHINK or a Critical-bearing FIX FIRST), on
top of the session's own tier. That is the intended trade — the alternative is a design review at
the cheaper tier — but it shows up on every run.

**When the session is already Opus**, the escalate-UP dispatches are no-ops and cost nothing extra;
routing Agent-1-class dispatches to `opus` changes nothing, and the real economy is routing the
rubric-application agents *down* to `sonnet`. When the session is at or
below Sonnet, route the Agent-1-class dispatches *up* to `opus` (the same escalate-up logic as the
inline-verdict rule below) and leave the rubric agents at the session model, naming it in their
`model:` (`sonnet` on a Sonnet session): the Agent tool has no value meaning "the session model",
and a dispatch with no `model:` draws a warning. Apply the routing whenever the session model
differs from the target tier for a dimension.

## Escalate-up rule (session below Opus)

The judgment-critical moments — Propose artifact authoring and the Review verdict — run inline at the
session model. When the session is **below Opus**, quality at these two highest-leverage moments is
protected by dispatching *up*:

- **Propose authoring** (description / explore-result modes): dispatch the proposal/design/tasks
  authoring to `Agent(subagent_type: "claude", model: "opus")`, giving it the same description/context
  Propose would otherwise pass to `Skill(openspec-propose)` and instructing it to run that same skill
  (or produce equivalent artifacts) itself, then report back. Continue inline once it returns.
- **Review verdict seconding**: when the inline review (executed via
  `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/checklist.md`) lands on a **RETHINK** verdict, or on a
  **FIX FIRST** verdict that carries at least one **Critical** finding, second it with one
  `Agent(subagent_type: "claude", model: "opus")` fed the context brief, the verdict and the findings, before committing
  to the verdict. The agent confirms or overturns the verdict and gives one short report. The trigger is the verdict
  and its worst finding grade, never the session's own sense that the call was close. A plain FIX FIRST with only
  Important or Suggestion findings, and a READY verdict, are not seconded.

On an **Opus session this rule is a no-op** — the inline model already is Opus. There is no flag;
detection is from the session-model line in the environment context. Revise triage itself is NOT
escalated (it is adjudication over already-structured findings — Sonnet handles it).

## Why high-risk diffs keep the bug-hunters on Opus (phantom-finding economics)

On a high-risk diff, `code-reviewer` and `silent-failure-hunter` run on `opus`. A cheaper model's
failure mode here is *expensive*, not cheap: it emits more **phantom findings** (plausible-but-wrong
bugs). Each phantom costs a main-loop verification Read at the session model plus, if it slips triage,
a misleading "fix" commit and a follow-up revert. On a high-risk diff the savings from a cheaper
bug-hunter get eaten by that triage overhead, and a missed bug there is costly.

A low-risk diff accepts a Sonnet reviewer. A miss there is cheap, so the weaker reviewer is the
right trade. Rubric checks (`pr-test-analyzer`, `type-design-analyzer`, `plugin-dev:skill-reviewer`) and comment nits (`comment-analyzer`) run on sonnet, except as noted next. The skill reviewer's model
on a prose-dominant diff comes from "Review sizing by risk" above. The
`routing.revise_findings_by_tier` telemetry (found vs phantom **per agent**, see `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`)
is the standing check on this bet; `/cla:spec-to-pr-retro` flags a phantom rate concentrated on any one
agent, including the sonnet-routed ones, relative to the opus bug-hunters.
