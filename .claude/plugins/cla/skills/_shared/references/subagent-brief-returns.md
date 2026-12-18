# The sub-agent brief: reading a return

What a dispatched agent's return must carry and how the orchestrator reads it. The wording here goes
into slot 5 ("Done when") of `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief.md`
wherever the brief names a gate or asks for evidence; "Correcting a reply" is the orchestrator's
own step after a return.

## A gate that outlives your turn

A delegate that backgrounds a long gate and ends its turn sends a return shaped exactly like a
finish, and no notification can reach it afterwards (four delegates stalled this way in one chain;
one returned again). Put it in the brief in these words:

> Run the gates this brief names in the **foreground** and report their real output. Do not
> start a command and then end your turn — your turn ending is your return, and no
> notification reaches you afterwards.
>
> If a gate cannot finish inside one foreground call, do not background it. Return `blocked`,
> name the gate, and say what you did produce.
>
> Send ONE final report and end your turn. Start no sleep or timer monitors. A gate you
> started in the foreground is read to its end, with short foreground waits, and you report the
> real result from its log.

The orchestrator's own backgrounding is unaffected, because a completion notification does
re-invoke a session. It reports a dispatched agent as finished only on its real completion
notification, never inferred from elapsed time. **And under a declared status contract, a return
carrying no token from the closed set — `done`, `blocked`, `remedy-rejected` — is `blocked`, never
`done`**, whatever its prose says, since nothing else tells a stall from a finish. A missing evidence
field is handled by each contract's own "`done` is valid ONLY when" rule, not here, so a
`remedy-rejected` return without work evidence is not reclassified. A read-only dispatch briefed to
return findings only has no token to carry; an empty findings list from it is a result.

## When the evidence cannot honestly be produced

A delegate asked for evidence whose data does not exist — a state the real corpus does not contain,
an outcome only a credentialed live run could produce — can fail the task or invent the data, and
invented data produces both a green summary and a ticked task. Put the third option in the brief, in
these words:

> If producing the evidence this task needs would mean **authoring** the data rather than
> recording it — inventing values, hand-writing an outcome no real run produced, filling a
> fixture from what the spec imagines — that is the defect, and reporting it is the task.
> Return `blocked`, name what could not be produced and why, and list the options you can
> see. Do NOT author it.

**A stop of this kind is a successful return, and the run record must show it as one**, because a
ticked task resting on invented data is worse than an unticked one. Where the unproducible state was
written as a *requirement*, say so in the `blocked` return: the fix is to the requirement.

## Correcting a reply

A reply with a gap (an unticked task, an uncited enumeration, a missing field) is corrected in one of two ways, chosen by what came back.

- **Continue the same agent** (`SendMessage` to its id, naming only the gap) when `SendMessage` is available and the agent returned a non-empty report with an identified gap. It keeps what it already read, so the correction costs less than a fresh brief.
- **Dispatch afresh, scoped to what remains** when the agent returned nothing, or stopped because its context ran out: a continuation would repeat the failure.
- **A continuation that errors or comes back unfinished** gets one fresh dispatch and no third try.
- An implementer's continuation still waits for the settle-the-tree check first.
- Review rounds after a fix stay fresh dispatches: round 2 reads the fix independently, so a reviewer is not continued into it.
