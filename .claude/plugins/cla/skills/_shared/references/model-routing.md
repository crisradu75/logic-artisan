# model + effort routing (single source of truth, repo-wide)

The one place the plugin's routing lives: which model (and, where the mechanism allows, which
effort) each dispatched agent runs at, so judgment-critical points get the strong model and the
mechanical bulk runs cheaply. Skills point here; change routing here and never fork the table, or two
copies drift. `review-change` and `project-review` route their review dispatches by "Review-agent
dispatch" below. Models: `opus`, `sonnet`, `haiku`.

The session's own turns run at the model it was launched with, which a skill cannot change, so
routing applies only to **dispatched** work. Effort is set by one mechanism, and only on opt-in:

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
`comment-analyzer`, `pr-test-analyzer` and `type-design-analyzer` on `sonnet`. A per-call `model` overrides the agent file's. Either set gets the
change the same way: the dispatching phase writes it to a diff file outside the working tree and
names its absolute path in the prompt, beside the diff-review rule
(`_shared/references/subagent-brief-read-only.md`). For a full-tool reviewer that rule is the only
thing that stops a git command or an edit.

## Routing table

| Dispatch | Model | Effort | Mechanism |
|---|---|---|---|
| Propose authoring, Review verdict, Revise triage | inline (session) | session | main loop — escalate-up (Propose authoring + verdict seconding of RETHINK or Critical-bearing FIX FIRST ONLY; triage stays at session model) when session < Opus |
| Review Step-2 fact-gathering offload (large changes) | haiku | inherited | `${CLAUDE_PLUGIN_ROOT}/agents/fact-gatherer.md` |
| Cross-PR / `.claude/`-meta doc-staleness sweep | haiku | inherited | `${CLAUDE_PLUGIN_ROOT}/agents/doc-sweeper.md` |
| Revise R1 — `code-reviewer`, `silent-failure-hunter` | per "Review sizing by risk" below (opus on a high-risk diff; `model:` is passed on every dispatch) | inherited (medium only on the opted-in `Workflow` path) | `Agent`; the set "Which reviewers" above gives (`Workflow` `agent()` only if opted in) |
| Revise R1 — `pr-test-analyzer`, `type-design-analyzer`, `plugin-dev:skill-reviewer` | sonnet; `plugin-dev:skill-reviewer` on a high-risk prose-dominant diff per "Review sizing by risk" below | inherited (medium only on the opted-in `Workflow` path) | `Agent` (`Workflow` `agent()` only if opted in) |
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
- agent definitions
- prose (a skill, prompt or instruction file) that adds, removes, weakens or rewords a rule guarding
  a protected area; the protected areas are the ones the round-2 paragraph below lists. A change
  touches "anything shipped to other repos" only when breaking it makes what ships misbehave in a
  repo it was not written in, not merely because the changed text ships

**Unsure means high.** A missed defect in a high-risk diff ships, so doubt goes to the stronger
review.

**Other prose is low risk.** A diff to skill or prompt prose that adds, removes, weakens or rewords
no rule guarding a protected area, changes no guard hook, checker or agent definition, and shows no
other signal above (such as a new write, delete, merge or force-push step), takes the low-risk docs
row.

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

On a high-risk diff that is **prose-dominant** (more changed lines in files that steer an agent
than in all other files combined, counted by changed lines per file; files that steer an agent are
skill, prompt and agent-definition files, inside `skills/` or not, while a README or docs-tree file
outside `skills/` is not one), add the skill reviewer (`plugin-dev:skill-reviewer`, where
installed) on Opus to the high-risk reviewers.

**A second review pass** (round 2) runs only after round 1 applied a protected-area fix
(a fix touching a protected area: what the Stakes section of `cla.io/project-facts.md` names, or with no such section money, personal data, accessibility, the user's own files, and anything shipped to other repos, with "anything shipped to other repos" read as the prose signal above limits it, and always security, safety of writes to a user's files, and honesty claims; or a guard hook; or a re-entry for still-open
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

The mechanical prose-dominant count is in `spec-to-pr` Revise's prose-dominant row; Revise
dispatches every agent by its full `subagent_type`, and the run-log key stays the bare name for the
five reviewer roles (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`).

## Review-agent dispatch (shared: spec-to-pr Review + review-change + project-review)

The *pre-implementation* review dispatch — the 3-agent `review-change` fan-out and the 5-agent
`project-review` fan-out — routes here: the top tier for premise-level judgment, one tier down for
applying a structured rubric.

| Dispatch | Model | Effort | Mechanism |
|---|---|---|---|
| `review-change` Agent 1 — **Design Reviewer** (feasibility, premise, core-calculation integrity, "the whole approach is wrong" class) | opus | inherited | `Agent(model:)` |
| `review-change` Agents 2 & 3 — **Task Reviewer**, **Spec & Codebase Reviewer** (structured rubric application over tasks/specs) | sonnet | inherited | `Agent(model:)` |
| `project-review` Agent 1 (**Vision & Clarity**) + Agent 4 (**Architecture & Design**) — the two premise/judgment-heavy dimensions | opus | inherited | `Agent(subagent_type: "cla:repo-reviewer", model:)` |
| `project-review` Agents 2, 3, 5 (**Structure**, **Requirements & Specs**, **Validation & QA**) — rubric-application over structure/specs/tests | sonnet | inherited | `Agent(subagent_type: "cla:repo-reviewer", model:)` |

A premise-level miss ships a bad design, while a rubric is well specified enough for `sonnet`. These
dispatches are `Agent`-based and leave effort inherited (the mechanism table above).

## Escalate-up rule (session below Opus)

Read the session's own model from the environment context, not a documented default: a launcher pins
it, and the pin changes. Name a model on every dispatch, the session's included (`sonnet` on a Sonnet
session), because the Agent tool has no value meaning "the session model", and a dispatch with no
`model:` draws a warning.

- **On an Opus session** the escalate-up dispatches below are no-ops; the saving is routing the
  rubric agents *down* to `sonnet`.
- **Below Opus**, route the Agent-1-class review dispatches *up* to `opus`, leave the rubric agents at
  the session model, and run the two judgment-critical inline moments through an `opus` dispatch, as
  follows. This costs an extra `opus` dispatch on every run, by design.

- **Propose authoring** (description / explore-result modes): dispatch the proposal/design/tasks
  authoring to `Agent(subagent_type: "claude", model: "opus")`, giving it the same description/context
  Propose would otherwise pass to `Skill(openspec-propose)` and instructing it to run that same skill
  (or produce equivalent artifacts) itself, then report back. It writes files, so its brief carries
  the editing block from `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md`,
  pasted verbatim with `<pr-base>` filled, and `openspec/changes/<name>/` as its scope; settle
  `<name>` before dispatching and tell the agent to use it, because a scope must be an exact path.
  Continue inline once it returns.
- **Review verdict seconding**: when the inline review (the `review-change` checklist) lands on a **RETHINK** verdict, or on a
  **FIX FIRST** verdict that carries at least one **Critical** finding, second it with one
  `Agent(subagent_type: "claude", model: "opus")` fed the context brief, the verdict, the findings and the read-only
  block from `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md`, before committing
  to the verdict. The agent confirms or overturns the verdict and gives one short report. The trigger is the verdict
  and its worst finding grade, never the session's own sense that the call was close. A plain FIX FIRST with only
  Important or Suggestion findings, and a READY verdict, are not seconded.

Revise triage itself is NOT escalated: it adjudicates already-structured findings, which Sonnet
handles.

The `routing.revise_findings_by_tier` telemetry (found vs phantom **per agent**,
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/run-log-schema.md`) is the standing check on these
tiers; `/cla:spec-to-pr-retro` flags a phantom rate concentrated on any one agent.
