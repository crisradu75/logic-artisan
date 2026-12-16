# candidate-extraction — Phase 1's extract / sequence / confirm mechanics (full mechanics)

The Phase 1 step-by-step procedure. `SKILL.md`'s Phase 1 stub carries the load-bearing invariant (the one confirmation gate, stated in the hoisted rules); this file carries the extraction filter, the sequencing rule, and the exact confirmation-gate question shape.

## 1a. Extract the lite-pr candidates

Read the doc and pull out every discrete, **lite** change it describes (not protected, not shipped behaviour). Each candidate is:

- a short kebab-case `id`,
- a **one-line description** concrete enough to pass straight to `/cla:lite-pr` (the actual change to make — not a paraphrase of the whole decision; name the files/behavior where the doc names them),
- `depends_on` — other candidate ids in this batch it must run after (read the doc's own dependency/"depends on"/"after"/"builds on" prose, not just an explicit list).

**Extraction filter — lite is the default.** Honor the doc's own "next step" cues. An item whose stated next step is `/cla:lite-pr`, or that does not touch a protected area (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`, "What is protected") or behaviour shipped to other repos, is a candidate. An item routed to `/cla:spec-to-pr` or `/cla:multi-spec` — or that the doc itself flags as needing OpenSpec artifacts / a formula change — is **not** a lite-pr candidate, and neither is an item that touches a protected area or behaviour shipped to other repos. Neither is an item that moves **shared environment state**: a migration applied to a shared database, seeded fixture data, or a provisioning step. That kind of item creates a merge-before-next edge whatever depends on its code, and `merge-dependencies-only` keys on `depends_on`, so routing it out here is what keeps that policy correct. For both kinds, list the item under an explicit "Out of scope for multi-lite (route to spec-to-pr/multi-spec)" note rather than forcing it through `lite-pr`. This is the same stakes rule `lite-pr` uses to choose its path, applied per candidate; a path the doc or the user states always wins.

## 1b. Sequence them

One `/cla:lite-pr` per candidate. Order by explicit dependency cues first (a candidate runs after everything in its `depends_on`); where the doc states no dependency between two candidates, fall back to **document order** (deterministic, predictable). Do **not** try to *group* multiple candidates into one PR the way `/cla:multi-spec` groups decisions into one change — lite candidates are individually small and independent by nature; if the user wants two fused, they say so at the confirmation step.

## 1c. Confirm the plan (the only stop before the chain runs)

Print the derived plan and confirm it once, in one plain-text message (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question"), before any `/cla:lite-pr` runs:

- the ordered candidate list (id + one-line description),
- for each, its `depends_on`,
- **the shared-environment-state determination for every item, with its derivation.** For an item routed out, name the part of the doc that says it moves shared state. For an admitted candidate, name what the negative rests on — the doc section read and what it describes — never a bare "no". A negative with no derivation is an exemption, not a check,
- the "out of scope" items being skipped and why,
- **the merge policy question**, in the same message:
  - **`merge-each-clean` (Recommended)** — every candidate that passes the clean check in `candidate-loop.md` step 8 merges as soon as it passes. Each later candidate branches off a base that already holds the earlier merges, so its tests run on the combined tree. Expect open PRs at the end only for candidates that could not merge, each with its reason.
  - **`merge-dependencies-only`** — only a candidate that must merge before a later one does: a later candidate `depends_on` it, or its PR turns out to move shared environment state (step 8a checks the changed files). Every other PR is left open for the user to review and merge. Choose this when the user wants to read each PR before it lands.

State in the question that both policies run the same pre-merge checks and never merge a candidate with an unresolved blocking finding (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md`).

This is the user's chance to reorder, drop, fuse, or re-scope a candidate before anything ships. Do not proceed past this gate until both the plan and the policy are confirmed. Record the confirmed policy in the run-notes ledger header (`references/bootstrap-and-tracking.md`) as soon as it is created.

**Explicit-autonomy override.** If the user's invocation already states an autonomy directive ("operate autonomously", "don't ask, just run", "I'm leaving — take it to done"), treat 1c as pre-confirmed: apply the derived plan as-is, state it transparently as the first output so the user can still override by replying, and proceed. Its limits on merging are in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md`, "The autonomy override and merging". **The policy is the one exception to applying the recommendation.** Use `merge-each-clean` only if the invocation names it ("merge as you go", "merge everything clean"). Otherwise use `merge-dependencies-only`, and say which policy was applied and why in that first output.
