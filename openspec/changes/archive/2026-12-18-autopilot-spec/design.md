# Design

Trigger: real ambiguity. The skill's text can be read more than one way in places, and a spec of
current behaviour must not settle those readings by inventing a rule.

## Decisions

**One new capability, `autopilot`.** The skill owns its gate, routing, merge rules, resume and report,
so a reader looks for them under its own name.
- Rejected: adding the requirements to `small-change-chains` or `change-chains`; those specs promise
  what `/cla:multi-lite` and `/cla:multi-pr` do, and autopilot differs (three routes, a release ban).

**Specify only what the skill text states today.** Where it is silent or reads two ways, the spec says
nothing. One case: the test-gate table records a pull request that changes no source-affecting path
as "gate skipped", while the next line says "a gate with nothing to run is not a pass"; whether such
a pull request merges is left out (the requirement covers only a pull request that changes source,
which holds under either reading), and the ambiguity is listed in `TODO.md` for whoever next edits the skill body.
- Rejected: picking a reading and writing it as a requirement; that is a behaviour change made in a
  spec.

**Proof by tests that read the shipped skill text.** The skill is prose run by a model, so its
promises live in sentences; each test pins the sentence that makes the promise, and fails when it is
dropped or weakened.
- Rejected: `manual:` lines for every requirement; they prove nothing a later edit could break.
- Rejected: running autopilot from a test; a real run opens and merges pull requests.

**The shared merge steps are cited, not copied.** Autopilot merges through the shared chain-merge
steps "as written"; the moved-head test reads that shared file too, since that is where the refusal
lives.
- Rejected: none considered.
