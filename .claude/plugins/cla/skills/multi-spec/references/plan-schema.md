# multi-spec — change-plan file schema

Phase 1 derives the grouping this file records; **Phase 2 writes and commits it once (unless there are no proposals), on the batch branch, before any change is authored**, so the grouping is as durable as the proposals. Not in Phase 1: `batch_slug` and `branch` exist only after Phase 2 sets up the branch, and a Phase 1 commit would sit on `<base-branch>`, which this skill never pushes. Recipe: `references/phases.md`, Phase 2.

## Location

```
cla.io/decisions/<stem>.multi-spec-plan.json
```

Beside the source decisions file (`cla.io/decisions/<stem>.md`): same directory and stem, `.multi-spec-plan.json` suffix. `cla.io/decisions/*` is committed, not gitignored, so an untracked decisions doc is never lost with a deleted worktree.

## Shape

```json
{
  "decisions_file": "cla.io/decisions/<stem>.md",
  "batch_slug": "<batch-slug>",
  "branch": "docs/propose-<batch-slug>",
  "sequence_source": "file-sequencing-section | derived-judgment",
  "changes": [
    {
      "name": "<kebab-case-change-name>",
      "decisions_covered": [1, 2],
      "one_line_scope": "<what this change does, one line>",
      "depends_on": ["<other-change-name-in-this-batch>"]
    }
  ],
  "lite_items": [
    {"name": "<kebab-case>", "decisions_covered": [3], "one_line_scope": "<one line>", "reason": "<one-line Stakes reason>", "depends_on": ["<change-or-lite-item-name>"]}
  ]
}
```

## Field intent

- `decisions_file` — repo-relative path to the source decisions file, so a resume can re-open the exact input.
- `batch_slug` / `branch` — stored so a resume uses the slug already on the branch and commits rather than re-deriving a possibly different one.
- `sequence_source` — `file-sequencing-section` when Phase 1 used the decisions file's own "Sequencing" section, `derived-judgment` when it grouped by judgment. It tells a reader how much to trust the grouping; it switches no behaviour.
- `changes[].decisions_covered` — the numbered decisions this change implements, so a change traces back to its rationale.
- `changes` — only the changes that get a proposal (a protected area or behaviour shipped to other repos). `lite_items` — every other change: no proposal, listed in the report as `lite-pr` items. Kept here so a resume that skips Phase 1 still reports them. A `lite_items[].depends_on` may name a proposal or another lite item, and a proposal's `depends_on` may name a lite item, so the report keeps the dependency order. If `changes` would be empty, no plan file is written at all.
- `changes[].depends_on` — other changes **in this batch** that must be authored before this one, so cross-references are accurate. The batch lands in one PR, so this sets Phase 3's authoring order only, not a merge order.

## What this file is NOT

**Not a status ledger and not a log of runs.** Resume re-derives whether a change is done from the repository (the resume check in `references/authoring-brief.md`), never from a status field here, because a status field can drift from the git-tracked `openspec/changes/<name>/` or be lost in the local incident this skill guards against. The file is written once per batch and never appended to.

## Resume read path

On re-invocation with the same (or the same auto-resolved-latest) decisions file:

1. Compute `<stem>` from the decisions file path and check whether `cla.io/decisions/<stem>.multi-spec-plan.json` exists, tracked or not.
2. If it exists, load it and skip Phase 1's grouping; use its `batch_slug`/`branch` in Phase 2.
3. If not, this is a fresh run (or the first attempt crashed before Phase 2 wrote it): run Phase 1 in full, then Phase 2 writes the plan.

A plan file that exists but is **untracked** (a crash between Phase 2's Write and its commit) is still trustworthy: commit and push it (`git add -- <the plan file>` then `git commit`, as Phase 2 does) before Phase 3.
