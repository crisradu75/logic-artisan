# /cla:spec-to-pr workflow diagram

Phase order (Precheck → Propose → Review → Implement → Test → Ship → Revise → Archive → Handoff), post-checks, status glyphs, cap points. The conductor's mental model. Model/effort annotations inline below are a quick-reference only — `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md` is the single source of truth for routing; if the two ever disagree, that file wins.

```
                    $ARGUMENTS
                        │
              ┌─────────┴─────────┐
              │  Mode detection   │
              │  (3 modes)        │
              └─────────┬─────────┘
                        │
              ┌─────────┴─────────┐
              │  Bootstrap perms  │   HALT-on-decline (only)
              │  (Read + compare) │
              └─────────┬─────────┘
                        │
              ┌─────────┴─────────┐
              │  PRECHECK         │   git_state.py in-progress op → resolve first
              │  working tree     │   out-of-scope dirty paths → ask
              └─────────┬─────────┘
                        │
                        ▼
            ┌──────────────────────┐
            │  PROPOSE             │   post-check: openspec validate <name> --strict
            │  Skill(opensp-prop)  │   ✓ clean / ⚠ warnings
            │  (skipped in         │   sub-Opus session → opus Agent escalate-up
            │   existing-change)   │
            └──────────┬───────────┘
                       │
                       ▼
            ┌──────────────────────┐
            │  REVIEW              │   cap: --review-rounds (default 1)
            │  (inline; Agent for  │   ✓ READY / ⚠ FIX FIRST after cap
            │   large changes)     │   sub-Opus + RETHINK or Critical FIX FIRST → opus 2nd
            │     ↓                │
            │  APPLY REVIEW FIXES  │   ✓ all-applied / ⚠ partial
            │  (Edit/Write loop)   │
            └──────────┬───────────┘
                       │
                       ▼
            ┌──────────────────────┐
            │  IMPLEMENT           │   post-check: openspec status --change <name> --json
            │  apply-change skill  │   ✓ artifacts ready + all ticked + named tests exist + docs task ticked / ⚠ gaps (big change → coding delegate)
            └──────────┬───────────┘
                       │
                       ▼
            ┌──────────────────────┐
            │  TEST                │   cap: --test-rounds (default 3)
            │  lint, then build +  │   ✓ exit 0 / ⚠ failures after cap
            │  tests (commands from│   – skipped (no source-affecting paths)
            │  project-facts.md)   │   (browser smoke = optional/manual)
            └──────────┬───────────┘
                       │
                       ▼      ─── HALT here in --gate-on-push or --interactive ───
                       │
            ┌──────────┴──────────┐
            │  SHIP               │   collision preflight (collision → skip phase)
            │  ship_check.py      │
            │       ↓             │
            │  inline git +       │   subject-only commit, single-line PR body
            │  gh api (open PR)   │   post-check: number, link, state open
            │                     │   ✓ OPEN / ⚠ gh failure (skips pr-review)
            └──────────┬──────────┘
                       │
                       ▼
            ┌─────────────────────┐
            │  REVISE             │   cap: --pr-rounds (default 2)
            │  base-drift merge   │   overlap only, default-branch PRs, before round 1
            │  R1 parallel Agent  │   round 1: sliced per agent, sized by risk
            │  R2+ Agent direct   │   round 2+: after a protected-area fix, on its diff
            │     ↓               │            (reviewers per model-routing.md)
            │  APPLY PR FIXES     │   commit as `fix: review round N`
            │     ↓               │   (via git add + git commit)
            │  (push, re-review)  │   ✓ 0 blocking findings after cap
            └──────────┬──────────┘   ⚠ residue after cap
                       │
                       ▼
            ┌─────────────────────┐
            │  ARCHIVE            │   openspec archive <name> --yes
            │     ↓               │   moves change → archive/, syncs spec
            │  inline commit +    │   commit as `chore: archive <name>`
            │  push + 3-check     │   (commits the already-staged set)
            │  push post-check    │   ✓ archive on PR / ⚠ failure
            └──────────┬──────────┘   (NB: runs while PR still OPEN)
                       │
                       ▼
            ┌─────────────────────┐
            │  HANDOFF            │   inline (synthesized from in-context phase
            │  + edit PR body     │   outcomes)
            │    (gh api PATCH,   │   (mirror Issues into PR body — only if any)
            │     only if issues) │   includes routing telemetry in run-log JSONL
            │  + optional         │
            │    `docs: TODO.md`  │   only if any residue exists
            │    commit + push    │   + run record, committed last
            └─────────────────────┘

DEVELOPMENT-ONLY BOUNDARY — orchestrator stops here.
The user separately runs:
  gh pr merge <#> --squash --delete-branch   (or the PR's link)
(a stacked child lands with its chain instead — merge
commits, parents first; archive is NO LONGER a user
step — it ran in Archive)
```

## Status glyph quick reference

| Glyph | Meaning | When |
|---|---|---|
| ✓ clean | success criterion met | per-phase rule |
| ⚠ proceeded with issues | criterion failed but workflow continued (continue-on-everything) | every other failure |
| – skipped | no work to do; does not hold back the merge line | e.g. doc-only change has no tests |
| ✗ aborted | orchestration failure (rare; halt), or the user declining the push gate (Ship and Revise skip); holds back the merge line | only user-decline at gate or bootstrap |

## Cap quick reference

| Loop | Default | Override |
|---|---|---|
| review-change | 1 round | `--review-rounds N` |
| tests | 3 rounds | `--test-rounds N` |
| pr-review | 2 rounds | `--pr-rounds N` |

## Autonomy mode quick reference

| Mode | Halt points |
|---|---|
| default (continuous) | bootstrap-decline only |
| `--gate-on-push` or `--interactive` | bootstrap-decline + before push/PR |
