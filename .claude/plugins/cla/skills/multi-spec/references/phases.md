# multi-spec — Phase 1 / 2 / 5 mechanics + the shared push post-check

Phase 3 is in `authoring-brief.md` and Phase 4 in `review-gate.md`.

## Phase 1 — deriving the change plan

**Primary source: the file's own sequencing.** Look for a "Sequencing" section (or an equivalent ordering decision; `shape-decision` usually numbers it last). When present, derive the change list, each change's decision numbers and the dependency order from it; the file's grouping is authoritative, and amendments may fold into existing changes rather than become new ones.

**Fallback: group by judgment.** With no such section, read every numbered decision and the Decision Summary table and group them into coherent, dependency-ordered changes: decisions that share a data model, a component or an explicit "depends on" belong in one change or in order across changes.

**Escalate-up on a session below Opus.** This grouping sets every change's scope, so dispatch it to an `opus` `Agent` per the escalate-up rule in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`. It only reads, so its prompt carries the read-only block from `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief-read-only.md`.

**Sort by path, before anything is authored.** For each change, decide `spec` or `lite`: `spec` when it touches a protected area or behaviour shipped to other repos, read against `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/blocking-findings.md` "What is protected", `lite` otherwise. A path the owner stated for a change wins. Give each change a one-line Stakes reason. A `lite` change gets no proposal, branch or commit: it goes to `lite_items` in the plan and to the report. Phases 2 to 5 run over the `spec` changes only. **Zero `spec` changes:** write no plan file, create no branch, open no PR, and end with the report (lite items only). A re-run re-derives the sort, which costs one grouping pass.

**Output** a change plan — one row per change: kebab-case `name`, the decision numbers it covers, a one-line scope, and `depends_on` (other change names in this batch, if any) — per `references/plan-schema.md`, with the `spec` changes in `changes` and the `lite` ones in `lite_items`. Print it before authoring starts; Phase 2 persists it (`plan-schema.md` says why not here).

## Phase 2 — branch preflight + persist the plan

**Branch-slug derivation.** Strip a trailing `-YYYY-MM-DD` from the decisions filename stem (e.g. `payments-provider-migration-2026-08-01.md` → `payments-provider-migration`); if the stem is ambiguous, derive a short kebab-slug from the file's own `# Title` heading instead. Branch name: `docs/propose-<batch-slug>`.

**Preflight (this branch is `docs/propose-…`, not a `feature/` branch):**
1. `git rev-parse --abbrev-ref HEAD` — already on `docs/propose-<batch-slug>` → this is a resume: run the resume push (step 2), then skip to the persist step below.
2. On `<base-branch>`, run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" preflight --branch docs/propose-<batch-slug> --base <base-branch>`. It matches the exact branch name, locally and on `origin` (a bare `git ls-remote --heads` pattern also matches a longer name ending in it). Act on its exit code and `PROBLEM` lines:
   - Exit 0 → the branch exists nowhere: `git checkout -b docs/propose-<batch-slug>`.
   - Exit 1 with a `PROBLEM local-branch` or `PROBLEM remote-branch` line → the branch exists: resume. When only the remote has it, `git fetch origin docs/propose-<batch-slug>` first; then `git checkout docs/propose-<batch-slug>`, then the resume push.
   - Exit 1 with `PROBLEM remote-tracking` as the only one of those three lines → a stale ref left by a deleted branch: `git fetch --prune origin`, then run preflight again.
   - Exit 1 with none of those three lines (for example, not on `<base-branch>`) → stop and report.
   - Exit 2 → it could not ask the remote: stop and report, since a new branch could then fork an existing one.

   **The resume push.** A branch that exists only locally has no upstream yet, and the persist step below pushes only a missing plan. So run `git push -u origin docs/propose-<batch-slug>`, then `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" pushed --branch docs/propose-<batch-slug>`. Any exit but 0 → stop and report.
3. `git_state.py --expect-branch docs/propose-<batch-slug>` before the first commit (branch-name-agnostic, fully reusable).

**Persist the plan, on the branch.** Assemble the plan JSON (Phase 1's grouping plus `batch_slug`/`branch`) per `references/plan-schema.md`, write to `cla.io/decisions/<stem>.multi-spec-plan.json`, then commit and push:
```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/git_state.py --expect-branch docs/propose-<batch-slug>
git add -- cla.io/decisions/<stem>.multi-spec-plan.json
git commit -m "docs(openspec): multi-spec plan for <batch-slug>"
git push -u origin docs/propose-<batch-slug>
```
This first push sets the upstream (`-u`), since `push.autoSetupRemote` may be unset; every later push is bare. On a resume where the branch already existed, write, commit and push the plan only if it is missing.

## Push post-check (Phase 2, every Phase 3 change, Phase 4)

A push's 0 exit does not show the commit reached the remote: a pre-push hook can skip it and still exit 0, and a session on the wrong branch or a detached HEAD pushes something else. An unverified push would reproduce the dead-disk loss this skill exists to prevent while reporting success. After every push in this skill:
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/ship_check.py" pushed --branch docs/propose-<batch-slug>
```
It checks that the current branch is `docs/propose-<batch-slug>`, that `HEAD` equals the remote's branch, and that the branch's configured upstream is that branch on `origin`. Exit 0 → the push landed, proceed. Exit 1 (`push not verified`) or 2 (the remote did not answer) → halt and ask the user in plain text (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the user a question"); never retry silently or mark the phase done, because a silent retry could report a loss as a success.

## Phase 5 — open the PR

Use "Resolve the repository" and then "Open a pull request" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/github-rest.md`: the head is `docs/propose-<batch-slug>`, the base is `<base-branch>`, the title is `docs(openspec): <N> <batch-slug> change proposals` and the body is `<body-file>`. Write `<body-file>` with the Write tool in the system temp folder, never inside the repo, and delete it after the PR is created. Its lines: "Proposals only — not implemented.", the change names, "All pass openspec validate --strict.", then per change its open questions (or "none") and its budget result, both from the recorded Phase 3 post-check notes (`references/authoring-brief.md`). Proposal text can hold backticks, `$` and quotes, which is why the body goes in a file. Post-check: the answer names a number and `state` `open`.

**Resume note:** before creating, look for an open PR of `docs/propose-<batch-slug>` ("Find a branch's pull request" in the same file). One exists on `<base-branch>` → skip creation and use it. Only one on another base → open nothing and report it. Could not check → open nothing, and report the reason and the pushed branch, because a second PR for the batch would split its review.
