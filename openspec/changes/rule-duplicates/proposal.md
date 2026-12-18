## Why

The owner keeps restated copies of a rule where a reader cannot follow a pointer, but copies that
disagree tell two readers two different rules. Three sets disagree today:

- The no-capitulation and no-sycophancy rules (INT-CAP, INT-SYC) are defined twice, in the
  review-change checklist and in spec-to-pr's Revise, with different wording, and callers name
  different homes for them.
- The default protected-area list and the always-protected floor are written out in five shipped
  files with different words ("safe writes" against "safety of writes", "or" against "and").
- lite-pr's Review restates the reviewer sets and per-reviewer models of `model-routing.md` with
  three roles per set where the source names five, and in different words.

## What Changes

- INT-CAP and INT-SYC move to a new `_shared/references/review-integrity.md`, in the checklist's
  wording (a finding closes on quoted evidence the defect is gone). The checklist, Revise,
  `subagent-brief.md`, `runtime-rules.md` and multi-spec's `review-gate.md` point at it; no second
  definition stays. `_shared/README.md` lists the file.
- `blocking-findings.md` "What is protected" is the master wording. The inline copies in
  `economy-rules-file.md`, `model-routing.md`, cla-setup's `facts-file.md` and the seeded
  `config.yaml` rule use its items in its words. The old seeded line becomes an earlier wording the
  seed script lists for removal, and this repo's `openspec/config.yaml` and
  `.claude/rules/cla-economy.md` are brought to the new text. Two prose copies outside that set are
  aligned too: the plugin README's glossary example gains "accessibility" (the master always listed
  it; the README example had left it out), and `DEVELOPER-GUIDE.md` takes the master's words.
- lite-pr's reviewer sets and per-reviewer models match `model-routing.md` "Which reviewers" word
  for word.
- Tests pin the single wording, and one fails if a second INT-CAP or INT-SYC definition appears.

No rule's meaning changes. Where the two INT-CAP wordings differed, the merged text keeps every
clause either carried (design.md says which); INT-CAP's list of things a finding never closes on now
also names the need to ship, which only Revise's copy named before.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: wording alignment of skill prose, no externally visible behaviour change.

## Impact

Shipped prose in `skills/_shared/`, `review-change`, `spec-to-pr`, `multi-spec`, `lite-pr` and
`cla-setup`; the plugin README; the seed script's rule block; consistency tests;
`docs/rule-ledger.md`; `DEVELOPER-GUIDE.md`.
