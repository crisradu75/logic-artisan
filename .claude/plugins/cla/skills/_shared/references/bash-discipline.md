# Bash-style discipline (hard rules)

These shapes defeat the project's Bash permission allowlist matching, or write where the skill must not. The skill MUST NOT emit them.

## Forbidden shapes

- ❌ **Compound bash:** `cd <path> && <cmd>`. Use absolute paths and call the command directly. The Bash tool's working directory does NOT reliably persist between calls; default to absolute paths or `git -C <abs-path>`.
- ❌ **Heredoc subshell:** `git commit -m "$(cat <<'EOF' ... EOF)"` for commit messages or PR bodies. Write the message/body to a file and use `git commit -F <file>`.
- ❌ **Multi-line `--body` argument:** `gh pr create --body "...\n## ..."`. Use `--body-file <path>` (via `gh pr edit --body-file <path>`) — not `Skill(commit-commands:commit-push-pr)`, which costs turns for no capability (see spec-to-pr's hoisted "No `Skill()` hops" rule and `${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/references/design-tradeoffs.md`).
- ❌ **Long `git add` file lists:** `git add file1 file2 ... file39`. Use a glob or directory: `git add openspec/changes/<name>/`.
- ❌ **Writing outside the checkout:** `> ../run.log`, `cp <file> ../<file>.bak`. Write captured command output, logs and scratch copies to the session scratchpad. With no scratchpad, use an in-repo directory the repo gitignores, such as `temp/`. Nothing here makes `temp/` ignored, so run `git check-ignore -q temp/` first. If it is not ignored, write nothing there and report it. Never write them anywhere else outside the checkout. Never write to `..`, which in a consuming repo holds the user's other projects.
- ❌ **`git add -A` (or `git add .`).** Stage named paths on every staging call, because the tree can hold untracked files that are not this change's: an Archive-phase `git add -A` once swept a parallel session's in-progress cherry-pick into the archive commit, and the tree can change mid-run even when it started clean. A broad add over untracked files also prompts (`ask-broad-git-add`), which stalls an unattended chain. Every skill's staging rule points here.

## Working on a worktree you are not in

`cd` is blocked, so `git_state.py`, `git`, `openspec`, test runners and anything reading `process.cwd()` run against the session's checkout, not the worktree the change lives in.

- **Move the session into the worktree.** Call `EnterWorktree` with `path: <abs-worktree-path>`, or launch Claude in the worktree. Every command then runs there, and `git_state.py` needs no extra flag. From a session already in another worktree, `path` must be under `.claude/worktrees/` of the same repo; otherwise launch Claude in the target worktree. Do not use `/cla:new-worktree` or `EnterWorktree` with `name` for this: both create a new worktree, by default from the remote's default branch, which does not hold the change.
- **`--repo-root` is only for a commit-only step that stays outside.** Pass `--repo-root <abs-worktree-path>` only together with `--expect-branch <branch>`. Without `--expect-branch`, the script skips the branch check and exits 0 on any branch. Every staging and commit call it guards must then use `git -C` with the same absolute path. Such a step runs no gate and edits no file: `openspec`, tests and `Edit`/`Write` without an absolute worktree path all act on the session's checkout, which does not hold the change (`${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/references/concurrent-runs.md`). Enter the worktree for those.
- **Never add `--repo-root` to silence an exit 3** when the commit itself runs in the session's checkout. That exit is right: the commit would land on the wrong branch.

## Mandated alternatives

- ✅ Single-line `git commit -m "<message>"` for trivial commits, or `git commit -F <message-file>` for a multi-paragraph one.
- ✅ `--body-file <path>` for every PR body and PR edit.
- ✅ Absolute paths everywhere — never rely on a prior `cd`.
- ✅ Path-scoped staging: `git add openspec/changes/<name>/ <member>/src/ <other-member>/src/` (Ship — name the specific source paths the change touched, never a broader parent), `git add openspec/changes/<name>/ openspec/changes/archive/<YYYY-MM-DD>-<name>/ openspec/specs/<cap1>/ [openspec/specs/<cap2>/ ...]` (Archive — one path group per thing the archive produced; `${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/references/archive.md` has the recipe). **Never a broad `git add openspec/` for Archive**, because it stages *untracked* files too: in a `multi-pr` chain every not-yet-shipped sibling change sits untracked under `openspec/changes/`, and the broad form sweeps them into this archive commit. Several top-level paths are enumerated on one `git add` line.

## Conflict resolution discipline (rebase + merge)

Follow `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md`: read the markers
before resolving, since `--theirs` in a rebase is your own branch's side.

## Why these patterns matter

Claude Code's permission allowlist matches against the literal command shape. A pattern like `Bash(git commit *)` matches `git commit -m "feat: x"` but NOT `cd /repo && git commit -m "feat: x"` (the `cd` prefix changes the shape). A heredoc / subshell / newline in the command string similarly slips past the matcher and triggers a fresh permission prompt every time. The visible symptom is "Claude keeps asking for permissions despite the allowlist" — the root cause is almost always a shape that breaks matching, not a missing pattern.
