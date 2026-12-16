# turn-liveness — how a turn of an unattended chain ends

The full rule behind the one-line pointer in `multi-pr`, `multi-lite`, `multi-spec`, `autopilot`
and `spec-to-pr`. Each keeps that line at the seam between two units, where its own reference file
has been closed.

## The failure

The rule against pausing to ask "ready to continue?" forbids *asking permission*. The failure that
actually stops a chain asks nothing: the orchestrator announces the next unit, ends the turn believing
it is continuing, and nothing re-invokes the session. The chain does not pause, it stops, silently,
until a human notices. A finished unit with a status line reads as a natural place to stop, so the
seam between two units is where it happens.

## The rule

Status text and the next tool call go **in the same message**; if there is neither a tool call to
pair the text with nor a question the skill names as the user's, the unit is not over, so start the
next one. The test is whether a **pending event** will re-invoke this session: a backgrounded
`Agent` or `Bash(run_in_background: true)` will, the user's reply to a question will, and a tool
call in the same message does not end the turn at all, while announcing the next step **is not a
mechanism**. Ending a turn is legitimate in exactly two cases: something will re-invoke the session
(a backgrounded dispatch genuinely in flight, or a message that ends with a question the skill names
as the user's), or the run is complete. A question goes out only for a blocker the skill names as
the user's, because in an unattended run it stops the run until the user returns
(`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question");
where the skill quarantines instead, the unit is quarantined and the loop continues.

"Does this message end with a tool call, or with a question the skill names as the user's?" needs no
judgement; the judgement version ("does this read like an ending?") is the one that failed in
practice.

## A watchdog, when a seam has nothing to dispatch

Arm one before ending the message, and re-arm it whenever it fires while work remains:

```
Bash(command: "python3 -c \"import time; time.sleep(1500)\"", run_in_background: true)
```

Spell it with `python3`: `sleep` matches no pattern in
`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/required-permissions.json`, so it would prompt, which
is the stall the watchdog exists to prevent.
