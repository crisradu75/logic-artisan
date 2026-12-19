# The sub-agent brief: five slots

The shared shape for every `Agent` dispatch in this plugin. Every skill that dispatches an agent
reads it, and should cite it rather than paraphrase it, because a shape re-derived per call site
drifts: one site ends up with three reasoned rules and another with one sentence.

An agent gets one prompt, works in its own context and returns once, so everything it needs to not
go wrong has to be in the brief. The slot people skip is **Do not touch**, and it matters most here:
this plugin dispatches agents *in parallel* (the review fan-outs), and two agents editing the same
file overwrite each other with no merge and no warning.

Three companion files hold the parts a dispatch needs only in its own case:

- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md`: the rest of slot 3,
  the wording that keeps an agent from changing repository state: the diff-review rule, the
  read-only block and the editing block, and which dispatch gets which.
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-fix.md`: the fix-brief form of
  slot 2 and its terminal contract in slot 5, for a dispatch that remedies a defect.
- `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-returns.md`: what a return must
  carry and how it is read: a gate that outlives the turn, evidence that cannot honestly be produced,
  and correcting a reply.

---

## The five slots

### 1. Scope — exact paths, not a description

`src/auth/` and `tests/auth/`, not "the auth module". A directory is checkable; a
description is a matter of interpretation, and two agents can each believe a shared
file is theirs. A builder's scope also holds every file its `done` evidence writes, such as the
`tasks.md` it ticks and its regression-test files, or the editing block forbids its own report.

### 2. Task — one sentence, one deliverable

If the sentence needs an "and", consider whether it is two agents. Where the task is
an enumeration (a task list, a set of findings), **enumerate every item explicitly**:
an agent implements exactly what the brief lists, so an item left out silently stays
undone. Mark anything deliberately deferred as deferred rather than dropping it.

That one-sentence form is the default, for a **build-this** dispatch. A dispatch whose
purpose is to **remedy a defect** writes this slot differently, because a defect and the
fix proposed for it do not carry the same authority and must not arrive as one instruction.
That form, the fix-brief form, is in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-fix.md`.

### 3. Do not touch — the files another agent owns, named

Name the paths, not the principle: any file the orchestrator is holding open and any file a sibling
agent in the same fan-out owns. Also name the *decisions* that are not the agent's to make — "do not
change the public signature", "do not add a dependency" — since scope alone does not constrain those.

**Every brief also carries the wording that keeps an agent from changing repository state: read
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md` before writing this
slot.** A diff reviewer gets its diff-review rule verbatim, any other dispatch that only reads gets
the read-only block, and a dispatch that builds or fixes gets the editing block, because a brief
without one leaves the agent free to switch branches or revert a file holding uncommitted work, and
a builder sent the read-only block gets a brief that forbids its own task. That file also says where
a grant goes.

**Review briefs add a field: `Stated constraints / out of scope`.** The caller fills it from what the user said, such as "data is mock, no privacy review". Reviewers raise no finding that falls inside that list. The list never suppresses a Critical security, money or data-loss finding. Report those always, flagged as overriding the stated constraints. Write `none` when the user stated nothing.

### 4. Report — what to write, and where

An agent that returns only to the conversation has produced nothing that survives its
own termination. Where the output is durable, name the path. Where it is a finding
list, name the shape you will consume.

Keep briefs trimmed: pass the sections the task actually references, not the whole
document. For a diff review, describe the diff by **file + symbol + focus question**
and name the absolute path of a diff file you saved outside the working tree (delete it when the
round ends), rather than pasting raw diff text inline.

**A review brief asks for this shape, so every skill that briefs a reviewer inherits it:**

- **On a diff that touches a protected area** (the caller decides which changed files fall inside "What is protected" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, which lists areas, not files), the reviewer lists each changed hunk in a protected file as `path:line — verdict` before its findings, so a skimmed hunk shows as a missing line. A diff touching no protected file asks for no list.
- **Report a non-blocking style comment only with a one-line concrete fix**, and do not suggest a test that repeats coverage an existing test already gives.

### 5. Done when — a condition you will check, with evidence

Not "when it looks right". The form for a **non-fix** dispatch — anything that edits code without
being aimed at a specific defect:

> End with an explicit `done` or `blocked` status. `done` is valid ONLY when
> accompanied by hard evidence — the test-run summary line, and the ticked-task count
> (`- [x]` count vs total). A return claiming done without that evidence is treated as
> **not done**.

A status field alone is the agent's opinion of its own output; a summary line and a count are
checkable facts.

A dispatch using slot 2's fix-brief form uses the fix-brief terminal contract instead, in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-fix.md`.

**A brief that names a gate or asks for evidence also carries the wording in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-returns.md`: read it before
writing this slot.** The brief carries that file's "A gate that outlives your turn" and "When the
evidence cannot honestly be produced", because a delegate that backgrounds its gate returns a stall
shaped like a finish, and one asked for evidence that does not exist may invent it. The file's
"Correcting a reply" is the orchestrator's own step, not brief text.

---

## What the brief cannot do

**A brief is a request; frontmatter is a constraint.** When the same kind of worker is briefed a
third time, write it into `.claude/agents/` and move whatever can be mechanically enforced out of
the prose:

- `tools:` is an allowlist. A reviewer given `Read, Grep, Glob` *cannot* edit a file, whatever its
  prompt says.
- `disallowedTools:` denies against the inherited set, when the allowlist is the wrong shape.
- `model:` keeps mechanical delegated work off the expensive model.
- `permissionMode: plan` makes an agent read-only by construction. Tightening works and loosening
  does not: an agent cannot widen the parent session's mode.

Slots 1, 3 and 5 have no frontmatter equivalent and stay in the brief.

**An agent's success report is its opinion of its work.** The orchestrator keeps its own check —
the no-capitulation and no-sycophancy rules (`INT-CAP` / `INT-SYC`) in `review-integrity.md`, and the
Implement post-check that recounts task boxes. The terminal contract catches a hallucinated
completion one phase earlier; it does not replace that check.
