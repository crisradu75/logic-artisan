# The sub-agent brief: the fix-brief form

A dispatch whose purpose is to **remedy a defect** writes slot 2 (Task) and slot 5 (Done when) of
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief.md` in the two forms below, because
a defect and the fix proposed for it do not carry the same authority and must not arrive as one
instruction. Every other slot is written as that file says, so a fix brief also carries slot 3's
editing block from `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md`
(a fix delegate edits files, so never the read-only block) and, since a fix delegate runs gates,
the wording in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-returns.md`.

## The fix-brief form (slot 2)

```
**Defect (binding).** <what is true now, and why that is wrong>
**Facts this defect rests on (checkable).**
  - <claim> — source: <path:line | command> — [agent-reported | orchestrator-verified]
**Candidate remedy (rejectable).** <the fix you propose, and why>
```

| Level | The field | Who may overturn it, and how |
|---|---|---|
| **Binding** | the defect | Nobody in this dispatch. You may not decide the defect is acceptable and stop. |
| **Rejectable** | the candidate remedy | You, with reasons — and doing so is a *successful* return, not a failure. |
| **Checkable** | each fact row | Anyone, by re-running the source the row names. |

**The provenance tag says whether anyone has actually run the source.**
`orchestrator-verified` means the party writing this brief resolved the claim against that source;
`agent-reported` means it was relayed from an earlier report and nobody re-ran it. The tag is a
field on a brief's fact row only; it does not travel into a review report's claim table.

**Re-resolving the fact rows is your first action, before any edit.** Each row resolves to
**verbatim evidence** (the actual line, the real signature, trimmed) or to an explicit
**NOT-FOUND** (`not found: <what you searched, where>`). "Looks right" and "the brief says so" are
not evidence. Where a row cannot be resolved either way, say `unresolved: <why>` rather than
guessing: an honest gap can be adjudicated, a fabricated verdict cannot. Then:

1. **Every row holds** → the defect stands; judge the remedy (below).
2. **A row is wrong AND the defect does not survive its correction** → return
   `remedy-rejected` with the corrected row. Do not implement.
3. **A row is wrong BUT the defect survives its correction** → correct the row, report the
   correction, and judge the remedy as in case 1.
4. **A row cannot be resolved** → say `unresolved: <why>` for it and judge the defect on the
   rows that did resolve.

**Wherever the defect stands, judge the candidate remedy.** Checking the facts is not agreeing with
the fix. If you believe the remedy is wrong — it removes a symptom, reintroduces something worse, or
aims at the wrong layer — return `remedy-rejected` with your reason and, where you can see one, a
better remedy, because a delegate that implements a remedy it believes wrong returns genuine-looking
work evidence for the wrong fix.

## The fix-brief terminal contract (slot 5)

A dispatch using slot 2's fix-brief form uses this instead of slot 5's non-fix block: that block
proves the work happened, this one proves the defect is gone. It replaces that block only: the brief
still carries slot 3's editing block from
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md`, and "A gate that
outlives your turn" and "When the evidence cannot honestly be produced" in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-returns.md`.

> End with an explicit `done`, `blocked`, or `remedy-rejected` status.
>
> `done` is valid ONLY when accompanied by evidence that the DEFECT is gone: the defect
> check named in this brief, re-run, with its output showing the defect absent — plus the
> test-run summary line and the ticked-task count (`- [x]` count vs total). **Evidence
> that the candidate remedy was applied is NOT evidence that the defect is gone.** A
> return claiming `done` without defect-gone evidence is treated as **not done**.
>
> `remedy-rejected` is a SUCCESSFUL return, not a failure: use it when the candidate
> remedy is wrong, or when a fact this defect rests on is wrong and the defect does not
> survive its correction. Give the reason and, where you can see one, a better remedy.
>
> Report `Fact corrections:` in every return — one line per fact row that did not resolve
> as stated **or that you could not resolve at all**, or `(none)`. An `unresolved:` row belongs
> here: it is a gap in the defect's factual base, and reporting `(none)` while holding one hides
> exactly what the field exists to surface. Never omit the field.
>
> If this brief names a defect check but does not record the output the dispatcher got when it
> ran the check, return `blocked` and say so. An unrun check cannot tell you whether the defect
> is gone, so no evidence you could produce would satisfy `done`.

**Return these fields, in this order:** `status`, defect-check output, test-run summary line,
ticked-task count, `Fact corrections:`. A fixed order lets the orchestrator notice a *missing* field.

**A dispatch briefed over more than one finding returns a per-finding outcome list** as well as the
overall status — one row per finding, each with its own outcome and, for a rejection, its reason —
so fourteen remedied and one rejected is sayable. The overall status is `remedy-rejected` when any
row is. A single-finding dispatch returns a one-row list.

**Why the third status exists.** `blocked` means you could not proceed, so the orchestrator resolves
the blocker and re-dispatches; `remedy-rejected` means the proposed fix is wrong, so the orchestrator
re-decides the remedy. Recording a rejection as a failure would teach delegates to apply bad remedies.

**The orchestrator names the defect check, and has RUN it and seen it exhibit the defect before
dispatching.** A check written from memory — a grep whose pattern never matched — returns empty
output, the delegate truthfully reports the defect absent, and `done` passes with the defect intact.
So the brief states the check **together with the output it produced when the orchestrator ran it**.
A fix brief that cannot name one has an ungrounded defect: fix the brief before dispatch.
