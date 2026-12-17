# review-change checklist (single source of truth)

This file and `dispatch.md` beside it (Step 4, the three agent prompts, read only for a large change) hold the full review-change workflow. Both `Skill(cla:review-change)` and `/cla:spec-to-pr`'s Review phase read this file directly, so make review-behaviour changes here (dispatched-agent behaviour in `dispatch.md`), never in either caller, or the two paths diverge.

Review an OpenSpec change before implementation: in context for a small change, with a 3-agent dispatch for a large one. Prints a concise verdict.

**This repo's facts come from `cla.io/project-facts.md`** — the workspace member list, the per-change-type affected-file map (Step 2), doc-sweep paths and the cross-file lockstep doc sets (run `/cla:cla-setup` when it is missing or stale). If `cla.io/project-facts.md` lacks a fact this skill needs and this skill's overlay exists, the overlay may still hold the fact from an older setup: tell the user "run /cla:cla-setup to move it". **Its repo-specific review checks come from `cla.io/overlays/review-change.md` when that file is present** — the domain checks 0f–0i and 1–9, known real-data failure classes for 0j, past harness incidents. Without the overlay, the generic checks here are the whole review. What an overlay may change, and what it may not: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

**Input**: Optionally specify a change name (e.g., `/cla:review-change dashboard-add-daypart-filter`). If omitted, infer from context, auto-select if only one active change, or prompt.

## Step 1: Select the change

If a name is provided, use it. Otherwise:
- Infer from conversation context if the user mentioned a change
- Auto-select if only one active change exists
- If ambiguous, run `openspec list --json` and ask the user in plain text to select

Announce: "Reviewing change: **<name>**"

## Step 2: Read artifacts and pre-gather facts

Read the change directory at `openspec/changes/<name>/`:
- `.openspec.yaml`, `proposal.md`, `design.md` (when present), `tasks.md`, `specs/*/spec.md`

If `proposal.md` is missing, report incomplete and stop. design.md is optional: OpenSpec writes one only when a stock trigger applies. When it is absent, read it as "(absent)" everywhere below. A change with `skip_specs: true` in `.openspec.yaml` has no `specs/` directory, which is also not incomplete.

**Read live specs overview-first.** For context on the existing specification, run `openspec list --specs`, then `openspec show <id> --type spec --json --no-scenarios` for an overview. Read in full, with scenarios, only the capabilities the change's delta touches.

**Identify the affected app/package(s)** from the proposal's Impact section, then the specific files within it, using the per-change-type **affected-file map in `cla.io/project-facts.md`** ("Affected-file map") — it lists exactly which files to read for each change type this repo supports (see `cla.io/project-facts.md`'s "Workspace shape" for its app/package list). Confirm the named files exist at the claimed paths, and that the proposal's layer boundaries match the actual data-flow direction.

**Source files are authoritative; artifacts are claims.** The artifacts describe a change's intent and assumptions; the source (the affected app's or package's code, its data and configuration files, the root and nested instruction files for the area (`CLAUDE.md` and `AGENTS.md`; read both when both exist, see `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/instruction-files.md`), smoke scripts) is ground truth. Verify every "X already works" / "function Y has signature Z" / "the data is keyed by W" claim against the source before accepting it, on both size-gate paths.

Batch independent reads and greps per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md` §3. Parallel batch 1 reads all artifacts in one message; Parallel batch 2 then runs the verification checks (0a–0l and 1–9 below, most of which read source) together. <!-- enumerates-checks -->

### High-yield checks (always do — these catch the vast majority of real issues)

0a. **Symbol reality check** — For every task or design.md passage that names a function, type, class, exported constant or UI component (e.g., "call `computeTotal` in `checkout`", "add a field to `LineItem`"), grep the affected app/package's source to confirm the symbol exists at the claimed path with the claimed signature. Wrong symbol names are the #1 task-authoring error.

0b. **Reference / config-file reality check** — For every task/design.md that names a config or data file or asserts its contents (a key path, a record name, a category key), read the file and confirm. Past failure mode: a task references a key that does not exist in the file, or an enum value that the code's ordering list does not include.

0c. **Wiring check** — For a change that connects one component to shared state or to another component: for every task that says "wire X to Y" or "pass Z down from the root", read the affected app's root or composition code (the affected-file map names it) and confirm the value or handler is actually threaded through, and that a new control that re-runs a computation calls back through the shared update path rather than changing local state.

0d. **Idempotency / already-done check** — For every "create `<path>`" or "add X to Y" task, check whether `<path>` already exists or `X` is already in `Y`. If already present, the task should be rewritten as "verify" rather than "add". (E.g. proposing to "add" a data entry that is already in the committed dataset.)

0e. **Task-names-a-line check** — Any task that names a line (`file.py:12`, "line N", a line range) is an **Important** finding: a line number is stale by the time it is read. The remedy cites the heading, symbol or construct instead. Read the cited lines only to name that construct in the report.

0f–0i. **Repo-specific high-yield checks** — reserved for the domain checks `cla.io/overlays/review-change.md` lists when the repo has one (for example key parity across translation files, a styling convention, a dataset's shape, seed-data coverage, and the stack's own symbol and file conventions). Where it lists them they are as high-yield as 0a–0e; where it does not, there is nothing to run.

0j. **Real-data/scale grounding check** — For any change that parses/decodes/bulk-loads an external data file (a dump, an export, a public dataset) or bulk-writes to a datastore: does the design's evidence of correctness rest only on small synthetic fixtures, or has an actual sample of the real artifact been inspected (even a truncated head, or a repo-local sample-inspector script if one exists) for its real delimiter/encoding/field names/quoting convention? Two things a fixture cannot tell you, so check both against the real artifact and the target runtime's documented limits: **shape** (does the fixture's schema match the real file's, or was it authored from the same assumption the design is making?) and **scale** (does any single-pass "load it all at once" step stay inside the runtime's/datastore's hard limits — string or buffer size caps, transaction/lock ceilings, memory — at the real artifact's size, not the fixture's?). A scale limit that accumulates ACROSS statements rather than per-statement is the classic trap: shrinking the batch size does not fix it, so verify which kind you're up against rather than assuming batching is sufficient. **A design whose only evidence is "the fixture test passes" has validated neither.** Where `cla.io/overlays/review-change.md` records failure classes that have already bitten this stack (the concrete limits, values and workarounds), apply them here.

0k. **Deferred-guess-with-artifact-already-available check** — When a design/spec/doc marks a fact (a column name, a delimiter, an encoding, a rate/threshold) as a documented-but-unverified guess with a stated intent to "confirm once the real X is obtained" as a non-blocking follow-up: check whether the real X (the actual file, the actual API response, the actual production dataset) is already obtainable or already on disk right now. If so, flag it as a blocking task to resolve before merge, not an open follow-up — "we'll confirm later" against an artifact that's already available is a self-inflicted, entirely avoidable defer.

0l. **Hidden claims** — A sentence whose truth depends on the code, real data, a cited existing implementation, or the deployment is a claim even when it reads as an explanation, a comparison or a trade-off. Verify it like any other claim. Do this yourself rather than delegating it: it needs judgement, not a lookup.

### Weight and proof checks (always do, on both size-gate paths)

These are unlettered on purpose: they read the artifacts, not the code. Each one that fires is an **Important** finding, except the dropped-scenario case under Spec validity, the dropped protected rule under Rewrite, the Size case below (a budget breach is Important; the rest is a Suggestion), and the marker case under Requirement proof (not Marker honesty, which is Important). The orchestrator runs them, and Agents 2 and 3 carry them.

- **Rewrite (when the change has both REMOVED and ADDED requirements for one spec).** Read that live spec as it stood at the merge-base with the branch the pull request targets (`git show $(git merge-base HEAD origin/<pr-base>):<spec file>`, the same base `dispatch.md` diffs from) and diff it against the new text. `<pr-base>` is the parent branch when the change is stacked on one, else the repo's default branch. Fill it in as `dispatch.md` does, before the rule reaches an agent's prompt or runs as a command. A protected rule in the old text that the new text lacks is **Critical**; the classes are the ones named under Retirement below. When the restore is obvious, the finding says the exact text to restore.
- **Spec validity.** Run `openspec validate <change> --strict`. Any error is a finding, and so is an `Archive would refuse this delta` line, which exits 0. A MODIFIED block that drops a scenario the live requirement still has is **Critical**: archive would delete it.
- **Size.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/check_spec_proof.py` and read its budget lines for this change (the script measures the whole change against the budget its Stakes set; it flags every new requirement `uncovered` before implementation, so ignore exit 1 and the `uncovered` lines; on exit 2 the budget was not checked, so report an `[Open]` line saying so and never write "no breach"). A budget breach is **Important**; prefer cutting to splitting into more capabilities. A proposal over about 400 words (not counting its `## Open questions` and `## Risks noted` sections), a design.md over about 800, a task over about 40 words or one that states more than one behaviour or no checkable acceptance criterion, or an artifact that restates the proposal or the specs, is a **Suggestion** unless the budget is also breached.
- **Spec level.** Apply `openspec/config.yaml` `rules.specs` to every requirement the change adds or modifies, MODIFIED ones included. A code name, file path or skill-internal rule in a spec is a finding unless it is the interface, and so is anything else those rules exclude. The remedy moves the detail to design.md, tasks or code, or cuts it.
- **Retirement.** When the change retires a spec (`retire_capabilities: true`, or REMOVED for every requirement of a spec), read `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/retiring-specs.md`. Check the `## Removed requirements` table against the live spec: every requirement listed with its scenario count. For each `restated` row, read the destination text and confirm it states the same outcome, not only that the heading exists; a lost rule on a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, "What is protected") is **Critical**. A `dropped` row for behaviour the owner can see, a `pending` row no later change restates, or any `pending` row left in the final change of a batch, is Important.
- **Invented requirement.** A requirement that describes no observable behaviour change, such as a refactor, tooling or docs change written as a SHALL. Remedy: drop it and set `skip_specs: true` in `.openspec.yaml`.
- **Requirement proof.** Each requirement the change adds or modifies needs a tasks.md test task that names it, or a tasks.md line `manual: <spec> / <heading>: <reason>`. A requirement with neither is the finding. Scenarios are examples and need no test of their own. A test task that does not name the `requirement: <spec> / <heading>` comment its test will carry is a **Suggestion**, not a blocker.
- **Docs task.** Only where the repo's `openspec/config.yaml` `rules.tasks` carries the docs rule (it names `docs and spec map:`). tasks.md needs one task whose text starts with `docs and spec map:` that names files, or `none affected:` with a reason. A missing or empty line, or a `none affected:` with no reason, is the finding. So is a document on the repo's doc list (`cla.io/project-facts.md`, "Doc-sweep paths"; with no list, the docs a reader would open) that states what the proposal alters and that the line leaves out. The remedy names the document.
- **Marker honesty.** For each requirement marker (a test's `requirement:` comment or a `manual:` line) ask: would this test fail if the THEN were false? The recurring defects are counting rows by the id just inserted, asserting the test's own inputs, asserting one half of a two-part THEN, and an absence claim with no before and after count. Each is Important. `manual:` records a check that cannot be automated, with the reason; it never means "no test yet".

### Repo-specific domain checks (1–9), when the overlay lists them

A repo with a core calculation engine, a mock dataset or translated text may list numbered checks 1–9 for them in `cla.io/overlays/review-change.md` — verify-"no-changes-needed" claims, numeric claims, cross-artifact consistency, **core-calculation integrity** (the load-bearing formulas the repo documents), i18n literal discipline, fixed-ordering discipline, build/typecheck impact, testing reality. Apply them for any change touching those areas.

All checks above (generic 0a–0e and 0j–0l here, plus the overlay's 0f–0i and 1–9 when it has them) are run by the orchestrator (you), not by agents. Record results in the **context brief** below. <!-- enumerates-checks -->

**Empirical-verification fidelity.** When you settle a finding about runtime or datastore behaviour by running something (a scratch query, a throwaway test), the harness mirrors the real object's field names, constraint shape and cardinality, because a stand-in that is already unique (a primary key standing in for a non-unique grouping value) makes the predicted collision unreachable and the check passes without testing anything. When that is hard to build faithfully, leave the finding to the change's own implementation test, which is faithful by construction.

**Cost offload for large changes.** On a **large** change (compute `a`/`b`/`c`/`e` and the overrides of Step 3 first), dispatch the mechanical part of checks 0a–0h (grep a symbol, read a file, name what a cited line points at) to the read-only `fact-gatherer` agent (haiku) by default, on both callers' paths. Leave out any claim that needs a command run, since it has no `Bash`; verify those yourself. It returns the context-brief rows as a pass/fail table, and you adjudicate every ✗ row. A cited line is checked, but the citation itself is a 0e finding you raise, even on a ✓ row. Small changes stay inline. Routing: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`.

**Dispatched agents return structured output**, so it merges without re-parsing prose: the Step-4 agents' `- [Critical/Important/Suggestion] <issue>` and `- [Open] …` lines, `fact-gatherer`'s pass/fail table, and `doc-sweeper`'s `path:line — symbol` hit list. A prose essay in place of that shape is not accepted: ask the agent for the structured shape.

### Grounding contract — every claim resolves to evidence or NOT-FOUND

Every row in the context brief below, and every finding derived from one, resolves to one of two things: **the verbatim evidence** (the grep hit, the symbol signature, the key string, the quoted source line, trimmed to ≤200 chars) or an explicit **NOT-FOUND** (`not found: <what you searched, where>`). A ✓ or ✗ with neither is unverified, and is how a phantom finding survives into Revise; "looks right" or "the design says so" is not evidence. This binds both size-gate paths. A claim you cannot resolve either way is `unresolved: <why>`, never a guessed ✓ or ✗.

### Context brief — standard format

Build a table like this as the verification step produces results. It feeds each agent prompt (when agents are dispatched), and **only its ✓ rows** become the `### Verified claims` section of the final report. A ✗ row reaches the report by the promotion rule below; a row that is neither a pass nor a finding (a ✗ that this change will create, or an `unresolved:`) goes to `### Open questions`.

```
| Claim in artifact                                | Source location    | Verification                        | Result                                  |
|--------------------------------------------------|--------------------|-------------------------------------|-----------------------------------------|
| "call `someFunction` in `<Module>`"              | tasks.md 4.1       | grep `someFunction` in the affected package's src/ | ✓ present, matching signature |
| "`<some.config.key>` exists"                      | tasks.md 3.1       | read the config or data file        | ✗ not yet created (task 3.1 adds it) |
| "gateway exposes `getThings()`"                  | design.md §2       | grep in the affected data-layer module | ✓ present, returns Promise<Thing[]> |
| "value is derived, not stored"                   | design.md §3       | read the deriving module            | ✓ derived at read time, not persisted   |
| "both data files updated"                         | tasks.md 6.3       | read tasks.md                       | ✓ present                               |
```

If a row ends with ✗ and isn't just "to-be-created by this change," it is a candidate finding for the report.

### Step 2b: Inherited obligations — a required output field whenever the caller supplies any

**Input.** A caller may pass obligations the change INHERITS from a change that shipped ahead of it: a stored field, column, response key or behaviour an earlier change added *for this one to consume*. `/cla:spec-to-pr` passes them from its `<inherits>` argument, one entry per `;`, each `<token> — <the failure if it is dropped>`. No entries → skip this section, and the report omits it. The change's own artifacts cannot supply these: the justification lives in the change that created them.

**Settle each entry here, before Step 3, on both size-gate paths**, so the answer does not depend on which path ran. One command per entry:

```
grep -rl "<token>" openspec/changes/<name>/
```

- **No match anywhere in the change directory → `NOT ADDRESSED`, always.** A change cannot have honoured a field none of its documents names.
- **A match → read it and choose.** `HONOURED` when the artifacts consume the field as the obligation requires; `VIOLATED` when they name it and get it wrong or contradict it (an `## Impact` still saying "Migration: none", a Non-Goals section still calling the producing module read-only).

Add one row per entry to the context brief, tagged `INHERITED OBLIGATION`, so the large path's agents receive them.

**A pasted token is not a fix.** The fix for a `VIOLATED` or `NOT ADDRESSED` obligation is a `tasks.md` subtask naming the field and what reads it; prose in `proposal.md` alone satisfies the grep and changes nothing an implementer does, so re-flag it.

**Every non-`HONOURED` entry is a Critical finding, and a report carrying one is never `READY`** (the verdict rubric's carve-out in Step 5), so the caller's fix round runs. One verdict line per entry: a missing line is a failed round, not a pass.

## Step 3: Size gate — decide review mode

Count four things from the artifacts. Design decisions are deliberately not one of them: counting them let more decision headings buy the 3-agent review.
- **a** = files listed in the proposal Impact section (Modified + New)
- **b** = subtasks in tasks.md (count `- [ ]` lines)
- **m** = whether the proposal's `Budget:` line (outside a code fence) has exactly the value `protected` (the marker). Read the value itself, not what the budget checker prints about it. Absent, or any other value, is unmarked; a value other than `protected` is an Important finding, graded as unmarked.
- **c** = capabilities touched (delta spec directories under `specs/`)
- **e** = verifiable CLAIMS the artifacts make about existing code — every "X already works", "no
  changes needed to Y", "Z has signature W", every named symbol/file/line. Count them from the
  context brief you just built; each row is one claim.

**Rule:**
- **Small change** — `a ≤ 5` AND (`b ≤ 20` OR the change is unmarked) AND `c = 1` AND `e < 25` **AND NOT the complexity-concentration override below**:
  - Skip the 3-agent dispatch. The orchestrator IS the reviewer — verification checks in Step 2 already produced the findings. Go straight to Step 5.
  - Announce: "Small change (a=.., b=.., c=.., e=.., marker: read|not read) — analyzing directly without agent dispatch."
- **Large change** — any of the `a`/`c`/`e` thresholds exceeded, OR `b > 20` on a marked (`Budget: protected`) change, OR the complexity-concentration override fires:
  - Proceed to Step 4 to dispatch the 3 agents in parallel.

**The subtask count alone does not buy the full review.** A change with `b > 20` and no marker stays Small when `a`, `c` and `e` are within their thresholds and no override fires; the concentration override below still applies.

**Claim-density override (a change can be small in code and large in assertions).** File count
and subtask count both under-weight a docs- or design-heavy change whose risk lives in what it
CLAIMS rather than what it touches: 3 files and 40 claims about existing behaviour grades "small"
and skips the dispatch, yet every one of those claims is a place the artifact can be wrong about
the codebase. Treat as **Large** when `e >= 25`, regardless of `a`/`b`/`c`. Announce it the same
way: "Large change (a=.., b=.., c=.., e=.., marker: read|not read) — claim-density override — dispatching 3 agents."

**Complexity-concentration override (a change can be conceptually large while geographically narrow).** File count under-weights a change whose whole weight lands in one already-large file — `a` reads "small" while the change is anything but. Treat as **Large** (dispatch the 3 agents) even when `a ≤ 5`, when the change is concentrated in one or two files AND carries `b ≥ 15` subtasks. When the override fires, announce it: "Large change (a=.., b=.., c=.., e=.., marker: read|not read) — complexity-concentration override: b≥15 subtasks in {N} file(s) — dispatching 3 agents."

Modal case in this repo: small. Don't over-engineer a review.

## Step 4: Launch three review agents in parallel (large changes only)

**Large change only: read `${CLAUDE_PLUGIN_ROOT}/skills/review-change/references/dispatch.md` now and follow it** — model routing, the placeholder check, injection, and the three agent prompts. A small change never reaches this step.

## Step 5: Aggregate and report

**An `[Open]` line from any agent goes to `### Open questions`, never into a findings section.** Deduplicate open lines the same way as findings — two agents raising the same unsettled question is one row. Deduplicate findings. When multiple findings trace to one root cause, group them: "Root cause: X — fixing this resolves N of M findings."

**Same finding at two severities:** keep the higher.

Print a **compact** report:

```
## Review: <name>

**Mode:** direct analysis (small change, a=.., b=.., c=.., e=.., marker: read|not read)   OR
**Mode:** 3-agent dispatch (a=.., b=.., c=.., e=.., marker: read|not read, [complexity-concentration override] if it fired) | Design: N or (absent) | Tasks: N | Specs: N

### Inherited obligations
- <token>: HONOURED | VIOLATED | NOT ADDRESSED — <evidence>

### Verified claims
- ✓ <thing checked>: <result>
- ✓ <thing checked>: <result>
- ✓ <thing checked>: <result>

### Open questions
- <what could not be settled>: <what it would take to settle it>

### Fix before implementing
- [source] [Critical/Important/Suggestion] Issue description

### Fix during implementation
- [source] [Critical/Important/Suggestion] Issue description

### Suggestions
- [source] [Critical/Important/Suggestion] Issue description

### Non-blocking (to TODO.md)
- [source] [Critical/Important] Issue description

**Verdict: READY / FIX FIRST / RETHINK**
```

**Verdict rubric:**
- **READY** — 0 Critical or Important findings that block a merge (see "Blocking and non-blocking" below), **and every Step 2b inherited obligation `HONOURED`.** A non-`HONOURED` entry is a Critical, so it is already excluded by the count — this clause is stated anyway because the verdict is what selects the caller's fix round, and an obligation answered in the report but not reflected in the verdict changes nothing. A report may never pair `NOT ADDRESSED` with `READY`.
- **FIX FIRST** — ≥1 blocking finding, AS LONG AS every one of them (regardless of severity label) can be resolved by editing the artifact text (cutting a restated or redundant section, splitting a task, adding a missing subtask, fixing a count, adding a missing i18n key, threading a prop, correcting a wrong SQL clause, pinning an under-specified value, etc.) without revisiting the design's premise. When a finding can be fixed either by adding text or by cutting it, recommend the cut. Point each fix at design.md, tasks.md or code, and at spec text only when the finding is about an outcome or interface. The number of edits doesn't matter; their *kind* does — and severity label doesn't gate this either: a Critical finding with a concrete, contained, single-edit fix (e.g. "this migration uses the wrong `ON DELETE` clause syntax," "this task bundles two unrelated concerns") is FIX FIRST, not an automatic RETHINK.
- **RETHINK** — at least one blocking finding whose fix requires re-opening the design conversation (an unstated assumption about how a core calculation works, a data-flow inversion, a goal/non-goal that needs renegotiation, a genuinely missing architectural decision like "how is this value even obtained"). RETHINK is about *the kind of work needed to resolve the finding*, not about the count OR the severity label. A change with 8 Important (or even 2 Critical) findings that are all "edit this paragraph," "fix this clause," or "add this task" is FIX FIRST; a change with 1 Important finding that says "the whole approach assumes the engine returns X but it returns Y" is RETHINK. **Do not shortcut this to "any Critical → RETHINK"** — judge by the fix's nature, since the retro reads the verdict.

### Fixing a "subtle-implementation-risk" finding — the artifact fix MUST add a proving test

Some FIX-FIRST findings aren't "the plan is wrong" but "the plan is right yet an implementer could satisfy its *letter* while missing its *point*." Signatures: a finding whose fix is "reuse an existing helper/formula instead of writing a new one" (an implementer can call the right function but pass it the wrong value source), "gate this control consistently with its true sibling, not a visually-adjacent one" (an implementer can pick the wrong conditional), "these two values must reconcile to the same total" (an implementer can round each independently). For **this class**, editing the design/tasks prose to prescribe the correct shape is necessary but **not sufficient** — a literal-but-incomplete implementation has reintroduced the exact defect one layer down, caught only by a *separate* post-implementation review pass. So when you apply the artifact fix for a subtle-implementation-risk finding, the fix MUST also add (or extend) a `tasks.md` subtask that mandates a **dedicated regression test proving the fix holds** — a test that would fail if the implementer followed the letter but not the spirit. Treat "add the proving test" as part of discharging the finding, not an optional extra: a subtle-implementation-risk finding whose artifact fix adds prose but no proving-test task is only *half* resolved, and should be re-flagged if the tasks.md still lacks it. This proving-test rule covers only this kind of finding; other artifact fixes need no extra test task. Code fixes made later in Revise follow its step 2b. (The corresponding post-implementation obligation lives in `/cla:spec-to-pr`'s Revise triage — but catching it here, at the tasks level, is cheaper than catching it as a Revise finding after Implement already shipped the incomplete version.)

### Verdict integrity — no capitulation, no sycophancy

- **INT-CAP (no capitulation).** A finding closes on quoted evidence the defect is gone (the grounding contract), never on an attempted edit, an edit at the line the finding named, a delegate's "done" or a spent round budget; one that cannot be shown resolved stays open.
- **INT-SYC (no sycophancy).** What the artifact, its author or the orchestrator asserts ("this already works", "no changes needed to Y") is a hypothesis to verify against source with checks 1 and 0a–0l, so a READY verdict rests on your own grounded verifications, never on the change's self-description. <!-- enumerates-checks -->

### Why `### Verified claims` is printed

So the user can tell checked-and-passed from skipped: list the load-bearing verifications the review made, with no quota.

### Blocking and non-blocking

The reviewer reports everything; the verdict counts only findings that block a merge, as `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md` defines them. A non-blocking finding prints under `### Non-blocking (to TODO.md)` with its original label and does not move the verdict. Inherited obligations and Step 2b are always blocking.

### Report constraints

- One line per finding.
- **A `[Critical]` or `[Important]` never prints under `### Suggestions`, because `spec-to-pr`'s Review loop does nothing with Suggestions, so it would be dropped, not deferred.** A non-blocking one prints under `### Non-blocking (to TODO.md)`; a blocking one goes to whichever Fix section its timing warrants. On a disagreement between section and label the finding moves and the label stands; never edit the label down to match the section.
- Omit any section with zero findings (don't print empty headers) — **except `### Inherited obligations` (omitted only when the caller supplied no entries) and `### Open questions` (print "(none)" when empty).** Both are required output fields, not findings lists. For `### Inherited obligations`, `HONOURED` lines are the answer, not an empty section.
- Total report should fit on one screen (~40 lines max).
- If `Verified claims` would be longer than 6 lines, keep the 6 most load-bearing. **`### Open questions` is not trimmed**, since that would delete the rows nobody has resolved; keep it short by grouping.
- **`### Open questions` holds a row that is neither a pass nor a finding:** a check the reviewer could not run and why, or a claim that depends on code this change has not written yet. Each names what would settle it. **An open question is not a finding and carries no severity**; on its own it does not block a READY verdict.
