---
name: diagnose
description: "Find a failure's root cause instead of guessing: a deterministic repro loop, ranked falsifiable hypotheses, one-variable instrumentation, the regression test before the fix. Also reached when a Test phase stalls on one cause. Triggers: /cla:diagnose, 'why is this failing', 'find the root cause', 'bug', 'regression', 'flaky', 'test keeps failing'."
argument-hint: "[what is failing | (empty — infer from the conversation)]"
allowed-tools: Read, Grep, Glob, Edit, Write, Bash, Agent
---

# /cla:diagnose — find the cause, then fix it

> **Copilot CLI support: unsupported.** The full workflow requires Claude Code agent delegation
> and structured question handling.

This skill holds the debugging method the two Test phases cite. It exists to stop
the plausible edit: a change that makes the check pass without touching the
defect, which no gate can tell apart from a fix.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

## Interface

What a calling skill passes and reads. A caller relies on this section only, never on the phases
below.

- **Arguments:** what is failing, with the failure output to start from (the latest run's, not an
  older one). Empty → infer it from the conversation.
- **Flags:**
  - `--unattended` — nobody is there to answer. Phase 3 proceeds on the top hypothesis without
    asking. Without the flag the run is **attended**, whoever called it.
  - `--no-commit` — leave the fix and its regression test uncommitted in the working tree and skip
    Phase 6's commit, because the caller commits them on its own branch. Phase 6's tag grep still
    runs.
- **Mode:** attended unless `--unattended` is passed. Set the mode from the flag before Phase 1,
  because the hypothesis gate in Phase 3 branches on it. An unattended run inherits the caller's
  autonomy contract and does not stop to ask. Either way, hypotheses are ranked, falsifiable and
  written down before anything is touched; only who prunes them changes.
- **Report fields:**
  - the ranked hypothesis list, each with its falsifier, always;
  - `confirmed cause: <one sentence>` when Phase 4 confirmed one, which a `--no-commit` caller
    records where its own rules put it (commit message or PR body);
  - `no buildable loop`, `no correct seam` (with the `cla.io/feedback/` note's path), `every
    hypothesis falsified`, `loop reproduces a different failure`, or `debug tags left: <paths>`,
    in those words, when the run ends that
    way, because a caller routes on them.

## Phase 1 — a deterministic pass/fail loop, before anything else

Build a way to make the failure happen and un-happen on demand. Everything after
this depends on it: a hypothesis is only falsifiable against a loop that answers
the same way twice.

Pick the cheapest strategy that fits. The ranked list, with what each one is for
and when it stops being worth it, is in `references/strategies.md` — **read it
before choosing**, because the order encodes cost, and the common error is
reaching for a browser when a failing test would have done.

**Done when:** one command reproduces the failure and exits non-zero, and the
same command exits zero against a known-good state (an earlier commit, a
reverted file, a different input). Write the command down. It is the loop.

**With no buildable loop, edit nothing: report what you tried and hand back**, because a
hypothesis cannot be tested without one and guessing is what this skill replaces. The report says
"no buildable loop" in those words, since a caller routes on that outcome.

## Phase 2 — reproduce, and confirm it is the reported bug

A loop that fails is not yet evidence. Confirm the failure it produces is the
one that was reported, not a second defect standing next to it.

**Done when:** the loop's output matches the reported symptom in specifics — the
same assertion, the same error text, the same wrong value — and the report names
which. A near-miss here costs the whole run: every hypothesis below is about the
wrong failure, and every one of them gets falsified correctly.

## Phase 3 — rank falsifiable hypotheses, before touching anything

Write 3–5 hypotheses. Each one states a cause specific enough that a fix follows
from it, plus **what would prove it wrong**.

- ✅ "The comparison is case-sensitive but the column collation lower-cases the
  stored value. Falsified if the same query with an already-lower-cased literal
  also fails."
- ❌ "There's a mismatch in the auth check." — a restatement of the symptom, and
  nothing can falsify it.

Rank by likelihood times cheapness to test. The top one is rarely the most
interesting; it is the one that costs least to eliminate.

**The gate is mode-aware:**

- **Attended** — show the ranked list and let the user prune it, asked in plain text. They often know something that kills three of them at once.
- **Unattended** — proceed on the top hypothesis without asking. Write the full
  ranked list into the report regardless, so the reasoning survives the run.

**Done when:** before the first `Edit`, the list exists in writing, each entry
names its falsifier, and one is selected.

## Phase 4 — instrument one variable at a time

Change one thing, run the loop, read the result. Then change it back.

Tag every temporary log, print, or probe with `[DEBUG-xxxx]`, where `xxxx` is
four hex characters chosen once for this run. The tag is what makes Phase 6's
cleanup a grep rather than a memory exercise.

```
console.log(`[DEBUG-a3f1] collation=${row.collation} literal=${literal}`)
```

**Two variables at once forfeits the round.** If both change and the result
moves, the run has learned nothing and spent a cycle. This is the same failure
as the four-fixes-at-once shape the Test phases bound, one level down.

**Done when:** the selected hypothesis is confirmed or falsified against the
loop, with the output that settles it captured. Falsified → return to Phase 3
and take the next one. Do not keep editing on a falsified hypothesis because
the fix "probably still helps": the loop showed the cause is elsewhere.

## Phase 5 — the regression test comes before the fix

Write a test that fails for the confirmed cause, at a seam where the cause
actually lives. Run it, see it fail, and only then fix.

A test written after the fix passes immediately, which proves it runs and
nothing else. This ordering is the only cheap evidence that the test would have
caught the defect.

**"There is no correct seam" is a finding, not an obstacle.** When the cause
sits somewhere no test can reach without contorting the design — a private
closure, a module-level side effect, an object with no injectable boundary —
stop and write it down rather than forcing a test into the wrong place or
skipping the test.

Write it as a dated finding into `cla.io/feedback/`, named `no-seam-<slug>-<date>.md`:

```markdown
## <date> — no correct seam for <the confirmed cause>

**Confirmed cause:** <one sentence, from Phase 4>
**Why no seam:** <what a correct test would need that the code cannot offer>
**What a fix would require:** <the structural change, stated plainly>

Next step: `/cla:shape-decision`.
```

`cla.io/feedback/` is the capture end of this repo's existing capture → shape
pipeline, and `shape-decision` is where an architectural change gets weighed.
Putting it there costs one file and loses nothing.

**Done when:** either a test fails for the right reason and then passes after
the fix, or a dated finding exists in `cla.io/feedback/` naming
`/cla:shape-decision`.

## Phase 6 — clean up, then state the cause in the commit

**Every `[DEBUG-xxxx]` tag is removed. Prove it with a grep that returns
nothing:**

```
grep -rn "\[DEBUG-" <the paths this run touched>
```

A non-zero hit count is a halt, not a warning. A leaked debug log ships noise
into production output and reads as deliberate to the next person.

**The tag pattern lives in three files, and a rename must touch all three:** this
skill, `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/ship.md` §2a and the guard
hook `${CLAUDE_PLUGIN_ROOT}/hooks/ask-staged-debug-tag.py`, or the other two search
for a string nothing writes.

**The commit message states the confirmed hypothesis**, not the symptom and not
the edit. Under `--no-commit` make no commit: report the `confirmed cause:` line instead, for the
caller to record.

```
fix: lower-case the literal before the collation-sensitive comparison

The column collation lower-cases stored values, so an upper-case literal
never matched. Confirmed by [DEBUG-a3f1] logging both sides of the compare.
```

**Done when:** the grep returns nothing and either the regression test passes
and the commit message names the cause (under `--no-commit`, the `confirmed cause:` line is
reported instead), or Phase 5 ended in a no-seam finding,
which stands in place of the test.

## References

- **`references/strategies.md`** — the ranked feedback-loop strategies for
  Phase 1, cheapest first, each with what it is for and when it stops paying.
  Read before choosing a strategy.
- **`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/test-quality.md`** — the
  rules the Phase 5 regression test is held to. Also read `test-quality-gates.md`
  beside it, "How planting goes wrong": a regression test written from a wrong
  model of the cause passes and defends the defect.
- **`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/bash-discipline.md`** — for
  the Phase 1 loop and the Phase 6 grep.
