# Blocking findings: one review, then a stakes filter

A review reports everything it finds. Only a **blocking** finding is fixed in the change; every other finding is **non-blocking**. It goes to the repo-root `TODO.md` as one line, and no fix round is spent on it. A reviewer's Critical or Important label is an input to this filter, never the answer.

## A finding blocks when it meets any one of three conditions

- **It touches a protected area.** It could lose, corrupt or leak what a protected area covers. What is protected is defined once, in "What is protected" below.
- **It is a real correctness bug in what the change ships.** That is wrong behaviour a user would see, a break in something shipped to other repos, a requirement that is false or unprovable, or a failure of `openspec validate --strict`.
- **It leaves something unbuildable or unproven.** A requirement cannot be built as written, or a check or test cannot catch what it claims to catch (it cannot fail when it should).

A grounded finding that is not pre-existing and names a protected area is never non-blocking. Whoever applies the filter re-reads every non-blocking row that mentions one.

**A brief to an agent that reads no files carries this file's text**, pasted at dispatch time and never copied by hand into the brief: the three conditions, "Grounded, suspected and pre-existing", "What is protected", and the repo's Stakes section (or, with none, the line "no Stakes section: the default list applies"). It never says "nothing is protected".

## Grounded, suspected and pre-existing

The plugin's reviewers report every real defect they find, each tagged, and leave the filtering to the caller, because a reviewer told to report only what it is sure of reports less. Only a **grounded** finding that is not pre-existing and meets a condition above blocks a merge or counts as blocking in a fix round.

- `confidence: grounded`: the reviewer cited the line and traced the failing input or path through code it read. It can block.
- `confidence: suspected`: a step of that trace rests on code the reviewer did not read or on runtime behaviour it assumed. It is non-blocking unless the orchestrator's check below confirms it.
- `pre-existing` (`pre_existing: true`): the defect is present and reachable the same way on the base revision, without this change. One the change causes, exposes or makes worse, in any line, is not pre-existing. It is non-blocking unless the orchestrator's check below shows the change makes it reachable or worse, because fixing an older defect is a separate change.
- **Tags fail safe, because dropping a real defect as unconfirmed lets it ship.** A finding with no confidence tag (from a `pr-review-toolkit` reviewer or a rubric agent), or with any value other than `suspected` (such as `high` or `likely`), counts as grounded; one with no `pre_existing` value counts as not pre-existing.

**The orchestrator checks these rows itself, never a filter agent that reads no files:** every suspected or pre-existing finding that names a protected area, and every suspected Critical. It opens the code the finding cites and follows the path it describes. A suspected defect it confirms becomes grounded; a pre-existing one the change makes reachable or worse is not pre-existing. Either then blocks as any grounded finding would. One the read refutes stays non-blocking. One the read can neither confirm nor refute (it depends on runtime behaviour, say) blocks, carrying the reviewer's "what would settle it" step, because unsure means blocking here as it means high risk in review sizing.

**Every non-blocking finding is recorded with its tags**, in the report or as one line in `TODO.md`: its severity, `suspected` or `pre-existing` where tagged, its `path:line` and the finding, so a Critical that did not block stays visible.

## What is protected

This is the one definition. Every other file points here and does not restate it. The exception is three clauses that are copied into, or read in, other repos and cannot follow a pointer: the seeded `config.yaml` rule, the review-sizing block of `model-routing.md` and the quality floor of `economy-rules-file.md`. A test holds each to this file's default list and floor.

- **The repo's list:** the `- Protected areas:` line of the Stakes section of `cla.io/project-facts.md`, which `/cla:cla-setup` writes. A line of `none` adds nothing beyond the floor.
- **The default list**, used when the repo has no Stakes section: money, personal data, accessibility, the user's own files, and anything shipped to other repos. It is the set of options `/cla:cla-setup` offers for that line. A change touches "anything shipped to other repos" only when breaking it makes what ships misbehave in a repo it was not written in, not merely because the changed text ships.
- **The floor, always protected whatever the Stakes list says:** security, safety of writes to a user's files, and honesty claims (a statement the product or docs make that is false).

## What a fix buys

Two triggers, kept distinct.

- **The by-hand mutation check** ("break the fix, confirm a test fails") runs for every fix of a blocking finding, and for any guard-hook rewrite.
- **A second review round** runs only after a **protected-area fix**: a fix that touches a protected area, or one in a guard hook. Fixing a doc is a protected-area fix only when the doc is itself a protected area.
