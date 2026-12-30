# `skills/_shared/` — references used by more than one skill

Not a skill. There is no `SKILL.md` here on purpose: Claude Code defines a skill as
a directory whose entrypoint is `SKILL.md`, so a directory without one is not
loaded, not registered, and not invocable. `_shared/` is a plain content
directory that other skills point into.

## Why it exists

Up to nine skills read these files. Kept in one skill's directory they would make
that directory the plugin's de-facto common library: that skill could not be
reorganised, renamed, or version-bumped without moving files half the plugin
depends on, and a reader could not tell which references were its own.

## What belongs here

A reference earns a place here when **two or more skills read it as authority**.
One skill's own procedure stays in that skill's `references/`, however long it is.

| File | Read by |
|---|---|
| `model-routing.md` | the single routing table — which model each dispatched agent runs at — and the one review-sizing table (reviewers by risk) |
| `orchestration-economy.md` | the cost rules the chain skills (`multi-lite`, `multi-pr`, `multi-spec`, `autopilot`) follow when they dispatch agents and run tests |
| `economy-rules-file.md` | the text `cla-setup` writes to a repo's `.claude/rules/cla-economy.md`: model by task, the quality floor and a pointer to the file below; every session loads it, so it stays short |
| `orchestration-rules-file.md` | the frame `cla-setup` writes to a repo's `.claude/cla-orchestration.md`, with the cost rules and the review-sizing section inlined from their sources; read only by an agent that orchestrates |
| `runtime-rules.md` | the thin-orchestrator disciplines (delegation, I/O hygiene, batching), text other people wrote, and how to ask the user a question |
| `turn-liveness.md` | how a turn of an unattended chain ends; the chain skills carry a one-line pointer |
| `bash-discipline.md` | hard rules for emitted bash shape |
| `base-branch-resolution.md` | how to resolve this repo's default branch, never assume it |
| `required-permissions.json` | the bootstrap permission set the ship skills check |
| `run-log-schema.md` | the per-run JSONL records `spec-to-pr`'s Handoff and `lite-pr`'s Record phase write; `model-routing.md` points at its `routing` fields |
| `conflict-resolution.md` | procedure for a mid-flight rebase/cherry-pick/merge — what `git_state.py` exit 2 hands you |
| `source-affecting.md` | which changed paths send a change to the test gate; the Test phases of `lite-pr` and `spec-to-pr` read it, and the chain skills' merge gate follows it through them |
| `test-quality.md` | whether a test can fail at all — the rules for any test; read at authoring time |
| `test-quality-gates.md` | the rest of that doctrine, for a gate: floors, alarm volume, planting; read only when authoring or proving a gate |
| `plugin-root.md` | the full rule for resolving `${CLAUDE_PLUGIN_ROOT}` in a `references/` file; each skill whose references use the placeholder carries the short form |
| `chain-merge.md` | the bootstrap and merge procedure `multi-lite`, `multi-pr` and `autopilot` share: record the head, pre-merge checks, merge of that head only, branch deletion, a refused merge |
| `single-merge.md` | the `--merge` step of `lite-pr` and `spec-to-pr`: when a single run may merge its own pull request, and what differs from `chain-merge.md`, which holds the checks and the merge call |
| `github-rest.md` | the `gh api` form of every other GitHub step (resolve the repository; find, read, open, edit, retarget and search pull requests; issues and comments), and what a failed lookup or a lost answer means |
| `instruction-files.md` | which instruction files a repo has (`CLAUDE.md`, `AGENTS.md`), the rule to read all of them, and which one a new rule is written to |
| `ship.md` | the Ship procedure (branch preflight, hygiene scans, `Measured-by:` trailers, staging, PR); `spec-to-pr` runs it and `diagnose` cites its §2a |
| `subagent-brief.md` | the five-slot brief every dispatched agent gets, and what a brief cannot do; `spec-to-pr`, `lite-pr` and `review-change` brief from it |
| `subagent-brief-read-only.md` | the rest of the brief's slot 3: no repository-state changes, the diff-review rule every diff reviewer gets verbatim, the read-only block for any other dispatch that only reads, and the editing block for a dispatch that builds or fixes |
| `subagent-brief-fix.md` | the fix-brief form (binding defect, checkable facts, rejectable remedy) and its three-status terminal contract, for a dispatch that remedies a defect |
| `subagent-brief-returns.md` | what a delegate's return carries and how it is read: a gate that outlives the turn, evidence that cannot honestly be produced, correcting a reply |
| `precheck.md` | the working-tree precheck (in-progress git op, then classify every dirty path); `spec-to-pr` runs it at start and `chain-merge.md` sends the three merging skills to `precheck.md`'s "classify every dirty path" |
| `review-sweeps.md` | the doc-staleness sweeps and "Applying a round's fixes" (the rejected-alternatives check); `spec-to-pr` reads it in Review and `multi-spec`'s `review-gate.md` points at its fix-round rule |
| `blocking-findings.md` | the one stakes filter (what blocks a merge, what goes to TODO.md) and what a protected-area fix buys (round 2, the by-hand mutation check); `spec-to-pr`, `lite-pr`, `review-change`, `multi-lite`, `multi-spec` and `autopilot` point at it |
| `spec-aware-review.md` | the ask that sets `code-reviewer` checking the code against the change's specs; `spec-to-pr` (Revise) and `lite-pr` (Review) put it in the prompt |
| `review-integrity.md` | the one definition of INT-CAP (no capitulation) and INT-SYC (no sycophancy); `review-change` (checklist), `spec-to-pr` (Revise), `lite-pr` (fix round) and `multi-spec` (review gate) apply it |
| `retiring-specs.md` | how to retire internal specs by folding their outcomes into product specs; `multi-spec` (authoring brief), `review-change` (checklist) and `spec-to-pr` (archive) all point at it |
| `overlays.md` | what an optional `cla.io/overlays/<skill>.md` may add or narrow and what it may not relax; every skill that reads an overlay points at it |
| `terminology-format.md` | the entry format for `cla.io/terminology.md`: `shape-decision` writes entries, `cla-setup` reconciles them |
| `cleanup.md` | the final cleanup pass after a chain: `multi-pr` runs it whole, and `autopilot`, `new-worktree` and `spec-to-pr`'s concurrent runs follow its removal rules |

### Files that stay with their owner

A file that is its owner's own procedure stays with its owner, also when another skill runs or
follows it as a caller. For example:

- `review-change/references/checklist.md` and `dispatch.md`: the review procedure. `spec-to-pr`
  runs it inline to save the turns a skill hop costs.
- `cla-setup/scripts/setup_stamp.py`: setup's own stamp. The chain bootstrap and `spec-to-pr` only
  run its `check`, and it loads setup's rules renderer from the folder it sits in.
- `lib/log_run.py` sits outside `skills/`: it is a program a run-logging skill pipes a record to,
  not a module any skill imports.

A caller names such a file by its explicit plugin-root path, like any file here.

## `scripts/`

The commands here belong to no single skill. `git_state.py` is here on the same rule: it returns a
single deterministic exit code for "an in-progress rebase / cherry-pick / merge exists", and five
skills check it at every commit boundary. `check_spec_proof.py` reports requirements that no test or `manual:` line proves; it is
here because a consuming repo has no test gate over the plugin, so it is a program a repo runs, and
`spec-to-pr`, `lite-pr`, `cla-setup`, `multi-spec` and `review-change` all read or run it. `ship_check.py` and
`chain_check.py` make the git comparisons around a push and a chain merge. `pr_checks.py` gives one
verdict on a commit's remote checks, and `_github.py` is how these scripts read GitHub: `gh api` only,
and an unclear answer is never read as "none". All are stdlib-only.

Their tests do **not** sit beside them. The plugin ships only what a consuming repo can use, so every
test lives outside the published tree, in the canonical source repo's own development tree —
`git_state.py`'s are at `plugin-tests/tests/skills/_shared/test_git_state.py` there. The scripts
move alone; there is no sibling `tests/` or `pyproject.toml` to move with them.

## How to reference one

Always with the explicit plugin-root path, never a bare relative one:

```
${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md
```

A bare `references/<file>` reads as "this skill's own reference" and resolves to
nothing from another skill. The source repo's
`plugin-tests/tests/conformance/test_skill_lint.py` fails the suite on both mistakes — a path that resolves nowhere, and a bare path that
actually means someone else's file.

## Scanning

Every `.md` under `references/` is scanned by the source repo's fact/procedure token guard with
no configuration, because the guard yields any `.md` beneath a `references/`
ancestor inside `skills/`. `required-permissions.json` is the exception — it is
not markdown, so no scanner reads it; it holds tool-permission patterns rather
than prose, but keep repo names out of it by hand. `scripts/git_state.py` is covered too, by the source
scanner's `.py` rule.

**This file is not scanned by either.** It is a `.md` directly under a skills
subdirectory, which matches neither rule — so the portability discipline below is
on you rather than on a guard. Keep everything here portable regardless: no repo
names, no absolute developer paths.
