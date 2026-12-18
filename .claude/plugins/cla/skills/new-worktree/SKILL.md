---
name: new-worktree
description: "Start an isolated git worktree for this repo with dependencies installed and gitignored env files carried over; inside an existing worktree it runs only the setup half. Triggers: /cla:new-worktree, 'new worktree', 'work on this in a worktree'."
---

# New worktree, fully set up

A bare `EnterWorktree` leaves the new worktree without a working dev setup — no installed dependencies, no env-derived secrets, so a dependent process silently degrades. This skill does the full setup in two tool round-trips total. This repo's install command, workspace shape and gitignored env file(s) come from `cla.io/project-facts.md` ("Dev / build / test commands", "Workspace shape", "Env files"; run `/cla:cla-setup` when it is missing or stale). `cla.io/overlays/new-worktree.md`, if present, adds rules specific to this skill in this repo (what an overlay may change: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`).

**Resolving `${CLAUDE_PLUGIN_ROOT}`.** A `references/` file opened with `Read` carries this
placeholder literally, and Bash does not expand it: an unset variable runs the command against
`/skills/...`. Replace it first with this skill's `Base directory` minus `/skills/<name>`, or with
the absolute path of any plugin file you have read, cut at `.../plugins/cla`.
If neither works, say so and stop. Detail: `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/plugin-root.md`.

**Run the steps as written; investigate only when an output looks wrong.** Each extra tool call is a
full model round-trip, and each step's own output and exit code already confirm it.

## Path discipline once inside a worktree

Once `EnterWorktree` has run, every subsequent `Write`/`Edit`/`Read`/file-writing
`Bash` call for the rest of the task must use a path relative to the worktree cwd (or
its returned absolute path) — never a hardcoded primary-clone path, because that writes
into the primary clone, which may hold another session's work. The guard hook
`block-worktree-path-escape.py` blocks a `Write`/`Edit` that escapes the worktree into the
primary clone (escape hatch: `ALLOW_WORKTREE_PATH_ESCAPE=1`); it does not intercept a stray
`git checkout`/`switch`/`commit`, so use relative paths whatever the hook does. If work still
lands in the wrong location, copy it out and confirm the copy before deleting the original.

## Steps

1. **Enter the worktree.** Call `EnterWorktree`, passing `name` if the user gave one
   (from `$ARGUMENTS` when invoked as `/cla:new-worktree <name>`).

   **If it refuses because the session is ALREADY inside a worktree, that is the
   setup-only case — skip to step 2 rather than stopping.** The worktree exists and
   only needs its dependencies and env files; a repo may create it with plain git before
   Claude starts. Do NOT try to create a second worktree. The refusal is the signal, so
   spend no tool call checking first; step 2 is safe to re-run (the install is
   offline-preferring, the env copy a guarded `cp`). In this case say "worktree already
   existed; ran setup only" in the step 3 report, so nobody reads it as a fresh
   worktree on a fresh base.

   A refusal naming two paths that look identical is the path-casing case below. Don't retry
   `EnterWorktree`; it will refuse the same way.

   **Know which base you land on, and say so in the report.** A harness-created worktree
   branches from the *remote's default branch*, not from whatever is checked out now. A
   `worktree.baseRef` setting (value `"head"`) flips that repo-wide where the harness
   supports it; do not set it unprompted, because it is a repo-level default with a real
   trade-off. Surface the base branch in step 3 so the user can catch a mismatch at once.

2. **Fire off two independent steps in parallel — both in the same message, as
   separate tool calls (not chained with `&&`, not sequential turns), with no separate
   `git worktree list` call before them:**
   - This repo's own dependency-install command (offline-preferring where the package manager supports it) at the new worktree's root, from `cla.io/project-facts.md` ("Dev / build / test commands"). Run only the root install the facts name — don't also run a separate install inside a sub-app whose own lockfile/install has been consolidated away (the "Workspace shape" section lists the members). If `cla.io/project-facts.md` lacks a fact this skill needs and this skill's overlay exists, the overlay may still hold the fact from an older setup: tell the user "run /cla:cla-setup to move it".
   - Copy this repo's own gitignored env file(s) (`cla.io/project-facts.md`, "Env files", for the exact path(s)) from the main checkout into the new worktree, resolving the main checkout inline. Use `git rev-parse --path-format=absolute --git-common-dir`: from any worktree it resolves to the shared `.git` in the main checkout, while `--show-toplevel` inside the new worktree gives the worktree itself and `$CLAUDE_PROJECT_DIR` is unset in the Bash tool's shell. The snippet is Bash: run it in Git Bash on Windows.
     ```bash
     MAIN="$(dirname "$(git -C <app-dir> rev-parse --path-format=absolute --git-common-dir)")"
     if [ -f "$MAIN/<env-file-path>" ]; then
       cp "$MAIN/<env-file-path>" "<env-file-path>" && echo "copied <env-file-path>"
     else
       echo "no <env-file-path> in main checkout — skipping"
     fi
     ```
     If it's missing, note that in the final report — don't fail the whole flow over it.

3. **Report back** using each step's own output — worktree path, branch name, and
   whether the install and the `.env` copy succeeded (or what was skipped and why).

## When `EnterWorktree` refuses over path casing

A refusal naming two paths that differ only in letter case: **read `references/path-casing.md`**
and follow it.

## Non-goals

- Doesn't touch `.claude/settings.local.json` or any permission state.
- Doesn't run `ExitWorktree` — that's a separate, explicit user action later. (On Windows a
  later `ExitWorktree --remove` can fail on a file lock right after an install; leaving it
  "kept" is fine.) Before removing any worktree by hand or with `ExitWorktree --remove`, list
  its untracked and gitignored files first, as in
  "Before any removal, list what would be lost" in `${CLAUDE_PLUGIN_ROOT}/skills/multi-pr/references/cleanup.md`: removal deletes gitignored files silently.
- Doesn't set up any heavier local backend stack this repo may have (a local database stack,
  `cla.io/project-facts.md`, "Infrastructure"); the user runs that per the repo's own docs when
  this worktree needs it.
