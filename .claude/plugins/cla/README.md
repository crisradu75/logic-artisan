# CLA — Cris Logic Artisan

A Claude Code **dev-workflow harness**, installed from a marketplace. CLA holds no product code. It
is the *process* layer: skills, guard hooks and helper agents that carry a change from a raw idea
through specification, isolated implementation and review to a PR, then feed what was learned into
the next run. It builds on existing plugins rather than replacing them, and keeps all per-repo state
(facts, decisions, feedback, retro logs, lessons learned) in the repo's own `cla.io/` tree.

**New here?** Install the dependencies below, then follow *Installing and updating*. The
[developer guide](https://github.com/crisradu75/logic-artisan/blob/main/DEVELOPER-GUIDE.md) walks
through a first session and a first PR.

**Words you'll meet.** A *protected area* is a part of the work where a mistake costs too much to
leave to chance (by default money, personal data, accessibility, the user's own files, and anything
shipped to other repos), and always security, safety of writes to a user's files, and honesty
claims; a review finding that touches one blocks the merge. *Stakes* is the section of your repo's
`cla.io/project-facts.md` that lists its users, what a bug costs and its protected areas. An
*overlay* is an optional `cla.io/overlays/<skill>.md` with a rule for one skill in your repo only;
it cannot relax a stop. The developer guide's
[glossary](https://github.com/crisradu75/logic-artisan/blob/main/DEVELOPER-GUIDE.md#words-used-in-this-guide)
has the rest.

## Install these first — CLA calls out to them and cannot substitute for them

**`pr-review-toolkit` and `commit-commands` install with CLA**: `plugin.json` declares them as
dependencies from `claude-plugins-official`, and CLA does not load, guard hooks included, while
either is missing or disabled. On a machine that has not yet run an interactive Claude Code
session, add that marketplace first: `claude plugin marketplace add anthropics/claude-plugins-official`.

**Updating from 2.6.0 or earlier needs Claude Code 2.1.319 or later** for `claude plugin update`
to install those two. On an older version, without them already installed, CLA does not load after
the update. To recover, re-run `claude plugin install cla@cris-logic-artisan` with the `--scope` you
installed it with, or install both yourself at that scope:
`claude plugin install pr-review-toolkit@claude-plugins-official --scope <scope>` and the same for
`commit-commands`.

**OpenSpec and `plugin-dev` you install yourself.** Nothing warns when one is missing, and a phase
that needs it cannot run, which reads as CLA being broken.

| Dependency | Reached by | How hard |
|---|---|---|
| **OpenSpec** — the `opsx:*` / `openspec-*` skills **and** the `openspec` CLI | `spec-to-pr`, `multi-spec`, `multi-pr`, `review-change` | **Required** for the spec path (protected or shipped-behaviour changes). The CLI is called directly — `validate`, `archive`, `status`. (`lite-pr` calls `openspec validate` once and documents skipping it in a repo not using OpenSpec, so it degrades rather than failing.) |
| **`pr-review-toolkit`** — `code-reviewer`, `silent-failure-hunter`, `comment-analyzer`, `pr-test-analyzer`, `type-design-analyzer` | every review of a change that touches a protected area, or that might: `spec-to-pr`, `lite-pr` (and `multi-pr`/`multi-lite`/`autopilot`, which chain them) | **Required.** These reviewers hold Bash and Edit, so each dispatch passes `model:` and a prompt that forbids git commands and file edits; that prompt is the only safeguard. |
| **`commit-commands`** | nothing in CLA runs it any more: every skill commits, pushes and opens its pull request itself | **Still declared.** It installs with CLA, and CLA does not load without it. |
| **`plugin-dev`** — `skill-reviewer` | two rows of the Revise agent-selection table, plus `lite-pr`'s own agent picking | **Conditional.** See *When `skill-reviewer` runs* below. |

**When `skill-reviewer` runs.** It fires on a changed `SKILL.md` **frontmatter**, a new skill, a new
command under `.claude/commands/`, or a high-risk prose-dominant diff — not on a body-only prose edit
that is not both. On a high-risk prose-dominant diff its model follows "Review sizing by risk" in
`model-routing.md`; the frontmatter and new-skill cases are not in that table, so they run on Sonnet
as `lite-pr`'s Review and `spec-to-pr/references/revise.md` say.

There is no `openspec apply` CLI subcommand — apply is a skill. See `spec-to-pr/SKILL.md` for the
full list of subcommands the CLI actually ships.

## Scope — what CLA is and isn't

- **Is:** a repeatable, guard-railed pipeline for turning intent into reviewed, shippable changes,
  plus the self-improvement loops that keep the pipeline sharp.
- **Is:** portable across repos and tech stacks — project specifics live in your repo's `cla.io/`,
  never baked into the synced core (see *Architecture*).
- **Isn't:** product/app code, a CI system, or a deploy tool. The single-change ship skills
  (`lite-pr`, `spec-to-pr`) stop at an **opened PR**, unless you pass `--merge`: a clean run then
  re-tests the final commit and merges its own PR once you confirm the prompt. The `multi-*` chainers may merge a dependency
  PR to unblock its dependents during an unattended run, and `autopilot` merges every PR that passes
  — but nothing here deploys, and no PR is merged without you having chosen to run one of them.
- **Isn't:** a store of project facts. Those live in `cla.io/project-facts.md`, in the repo rather
  than the plugin, so no install touches them.

## The software life cycle, phase by phase

CLA's skills map onto the arc of a change. Each shipped skill is invocable as `/cla:<name>`, and
all but those marked **you only** below can also be triggered by natural language; `[loop]`
marks a self-improvement retro over prior runs of another skill. One
skill, `release`, is not shipped — it acts on this repo's own distribution, so it is repo-local
and invoked bare as `/release`.

| Phase | Skill | Invoked by | What it does |
|---|---|---|---|
| **0. Bootstrap** (per repo; re-run when facts go stale) | `cla-setup` | **you only** | Create whatever is missing of `cla.io/`, seed OpenSpec authoring rules, write `.claude/rules/cla-economy.md`, which every session loads, and `.claude/cla-orchestration.md`, which an agent reads before it orchestrates (the plugin owns both and replaces them on every run), and the `cla.io/setup-stamp.json` stamp of the plugin version that ran (the chains and `spec-to-pr` warn when it is missing or older than the plugin), and populate or reconcile `cla.io/project-facts.md` — the repo's facts (members, commands, ports, file maps) |
| | `save-permissions` | **you only** | Persist tool permissions granted this session to `.claude/settings.local.json`, in the rule forms Claude Code matches |
| **1. Discover & shape** | `feedback` | you or Claude | Capture rough notes one at a time → a dated, grounded triage doc under `cla.io/feedback/` |
| | `shape-decision` | you or Claude | Walk a decision option-by-option with pros/cons + a recommended pick |
| | (`opsx:explore`) | n/a — vendored | OpenSpec's thinking-partner mode for investigating a problem before committing to a change |
| **2. Specify & plan** | `multi-spec` | you or Claude | Turn a shaped decisions doc into a batch of full OpenSpec proposals for the protected or shipped changes (stops at proposals) |
| | `review-change` | you or Claude | Pre-implementation review of an OpenSpec change: verify claims, symbols, file/reference reality, size it |
| **3. Build & ship** | `new-worktree` | you or Claude | Start an isolated git worktree (deps installed, env carried over) for parallel/safe work |
| | `lite-pr` | you or Claude | The default path, lightweight and end to end: implement + docs + tests + PR + one review round (`--merge` also merges it, once you confirm) |
| | `spec-to-pr` | you or Claude | Drive one OpenSpec change end-to-end to an opened, archived PR with review fixes applied (`--merge` also merges it, once you confirm) |
| | `multi-lite` | **you only** | Chain several `lite-pr` runs extracted from one decisions doc, dependency-first |
| | `multi-pr` | **you only** | Chain several OpenSpec changes → PRs, merging each before its dependents |
| | `autopilot` | **you only** | Take a whole scope to done: ask up front, route each item to `spec-to-pr`, `lite-pr` or a direct edit, merge every PR that passes, report what is left |
| **4. Review & assure** | `project-review` | you or Claude | CTO-level review of the whole repo: vision, structure, requirements, architecture, validation |
| | `annotate` | you or Claude | Render a doc as a page, open it chrome-less, and collect the user's own comments against selected passages — read back and worked through here |
| | (agents) | n/a — dispatched | `doc-sweeper` + `fact-gatherer` do the mechanical grep/verify legwork the ship + review skills delegate to. The PR reviewers (`code-reviewer`, `silent-failure-hunter`, `comment-analyzer`, `pr-test-analyzer`, `type-design-analyzer`) read the change from a diff file and review changes that touch no protected area (the others go to `pr-review-toolkit`); `repo-reviewer` runs `project-review`'s five dimensions. CLA's agents can only read and search |
| **5. Learn & improve** | `codify-learnings` | **you only** | Turn the current session's failures into up to three fixes — tools and hooks before docs — escalating any rule that failed again; log them `[loop]` |
| | `spec-to-pr-retro` | **you only** | Meta-review recent `spec-to-pr` runs and improve the orchestrator, with a short summary of `lite-pr` runs `[loop]` |
| | `report-upstream` | you or Claude | File a defect in CLA's own portable core as an issue against the canonical source, after you approve the exact draft |
| | `checkpoint` | you or Claude | Compact a session into a resumable briefing (`cla.io/checkpoints/`) |
| **Any phase** (utility) | `right-model` | **you only** | Recommend the cheapest model + effort combo that can plausibly do a described task well, then optionally start it |
| | `diagnose` | you or Claude | Find a failure's cause instead of guessing: deterministic loop, ranked falsifiable hypotheses, regression test before the fix. Escalated from either Test phase on one cause: after two rounds in spec-to-pr, after one fix and one retry in lite-pr |

**"Invoked by" comes from each skill's frontmatter.** A skill reads **you only** exactly when its
`SKILL.md` sets `disable-model-invocation: true`, for one of two reasons. `autopilot`, `multi-lite`
and `multi-pr` open and merge pull requests unattended, so a description match must never start one.
The rest are run deliberately (onboarding, retros, settings), and the flag keeps their descriptions
out of the skill listing every session loads. Everything else starts either when you invoke it or
when Claude recognises the task. The two `n/a` rows are not CLA skills: `opsx:explore` is
OpenSpec's, and the agents are dispatched by other skills.

The column says how a skill *starts*, not what it may call. `lite-pr` calls `shape-decision` when an
ask is too open to plan, and `multi-lite` and `multi-pr` drive a full `lite-pr` or `spec-to-pr` run
per item. Reading another skill's reference file is not calling it: `spec-to-pr`'s Review runs
`skills/review-change/references/checklist.md` inline and never invokes `review-change`.

### Typical flows

- **Default change:** `shape-decision` → `lite-pr` (or straight to `lite-pr`).
- **Change touching a protected area or behaviour shipped to other repos:** `shape-decision` → `multi-spec` → `review-change` → `spec-to-pr`.
- **A batch off one decisions doc:** `multi-lite` (lite by default) or `multi-pr` (changes that touch a protected area or shipped behaviour).
- **A whole plan, mixed stakes, unattended to the end:** `autopilot`.
- **After a session:** `codify-learnings`; periodically `spec-to-pr-retro` to tune the orchestrator.

## Always-on guardrails (hooks)

The hooks wire themselves from the plugin's own `hooks/hooks.json` when it loads; there is no
`settings.json` step. Two dispatchers (Bash/PowerShell and Edit/Write) run 15 leaf hooks between
them in one Python process each; `warn-wholesale-rewrite` runs on its own after a Write, and
`warn-agent-dispatch` and `warn-agent-reply-format` on their own before and after an Agent call:
18 leaf hooks, active in every phase.

| Severity | Hook | Fires on |
|---|---|---|
| **Block**: the call does not run | `block-cd-in-bash` | a `cd`, which persists and breaks later calls (the working directory is already the repo root). A subagent's Bash `cd` into a directory below (relative, no `..`) is allowed, since it does not persist, unless the same command runs git or a delete, or agent teams are enabled |
| | `block-unsafe-recursive-delete` | a recursive, forced delete (`rm -rf`, `Remove-Item -Recurse -Force`) whose target is itself a symlink or junction, which would delete the real files behind it |
| | `block-dishonest-commit` | a `git commit` whose message has a `Measured-by: none` trailer, or `--allow-empty` with a review-round subject (any other `--allow-empty` warns) |
| | `block-worktree-path-escape` | a Write or Edit outside the current worktree |
| | `guard-bash-text` | three checks on a Bash or PowerShell command's text: it **blocks** a plugin-root path the shell would expand, **asks** before a write that lands outside the checkout, and **warns** on a multi-line commit message or PR body (details below the table) |
| **Ask**: a permission prompt | `ask-destructive-git` | force-push, `reset --hard`, branch force-delete, PR merges (by `gh pr merge` or through `gh api`), and other git commands that would destroy uncommitted work or rewrite pushed history (the full list is below the table) |
| | `ask-plugin-cache-edit` | an Edit or Write inside an installed plugin copy, which the next update would discard (details below the table) |
| | `ask-secret-in-checkpoint` | an Edit or Write of a secret-shaped string into a committed `cla.io/` briefing (details below the table) |
| | `ask-staged-debug-tag` | a `git commit` that would add a line holding a `/cla:diagnose` debug tag (best-effort: reads `git diff --cached`); names up to ten |
| | `ask-broad-git-add` | a `git add` of the current directory, the repo root or a bare `openspec/` (`-A`, `--all`, `.`, `:/`, `*`) that would stage untracked files; it names up to ten and suggests staging named paths. Silent for `-u`, for named paths (`-A <path>` included), when only tracked files changed, and whenever it cannot check; skipped, like a warning, when the hook time budget is spent |
| **Warn**: a caution, and the call runs | `warn-stacked-pr-merge` | `gh pr merge --delete-branch`, or a `gh api` deletion of a branch, when open child PRs are based on that branch (states the retarget-first rule and the squash hazard); also says when it could not check |
| | `warn-comment-dates` | a bare `YYYY-MM-DD` date added to a code comment in a `.py` or `.sh` file |
| | `warn-stray-scratch-artifact` | a `git add` or `git commit` while an untracked root file named like a mangled temp path (`AppData`, `LocalTemp`, `scratchpad`) is present |
| | `warn-heredoc-escape-mangling` | a heredoc body whose backslash escape the shell layers eat |
| | `warn-lossy-merge-resolution` | a `git commit` or `git merge --continue` while a merge is in progress whose result lacks lines the merged-in side added since the merge base, as after taking one side whole with `git checkout --ours`; it names the files and up to five lost lines each. A line replaced on purpose is named too: say so in the commit message |
| | `warn-wholesale-rewrite` | a Write that replaces a tracked file with a much shorter one |
| | `warn-agent-dispatch` | an Agent call that passes no `model` (it runs on an unplanned model), a prompt with a line starting `diff --git ` (pass the diff file's path instead), or a review brief whose protected-areas slot reads `(none recorded)`. A `Workflow` script's `agent()` calls are not Agent calls and are not checked |
| | `warn-agent-reply-format` | a completed `doc-sweeper` reply with no `Scanned:` footer line, or a reply with no `Fact corrections:` field when the brief asked for one. Presence only: a wrong count or a wrong `(none)` passes. A report handed back through `SubagentHandback` is checked only when the result carries it |

**What the four longer guards check.**

- **`guard-bash-text`** runs three checks on a Bash or PowerShell command's text. **Blocks** a
  `${CLAUDE_PLUGIN_ROOT}/` or `$CLAUDE_PLUGIN_ROOT/` path the shell would expand: the Bash tool's
  shell does not set that variable, so the path collapses to `/...` (a placeholder copied from a
  `references/` file; single quotes, `\$`, a quoted heredoc and a comment stay silent). **Asks**
  before a write redirect, a `tee`, `mkdir`, `touch`, `rm`, `rmdir` or `unlink` file, a `cp`, `mv`,
  `ln` or `rsync` destination, or a path PowerShell's `Remove-Item`, `Set-Content`, `Add-Content`,
  `Out-File`, `New-Item`, `Copy-Item` or `Move-Item` writes or deletes, when it starts with `..`
  and lands outside the checkout, where a consuming repo keeps the user's other projects. **Warns**
  on a `git commit -m`, a `gh pr`/`gh issue` `--body` or a `gh api` `-f body=` holding a real newline
  or a `$(cat <<...)` heredoc (use `-F` / `--body-file` / `-F body=@<file>`). Reads only the command text, so it runs on every call at no
  budget cost.
- **`ask-destructive-git`** asks before force-push, `reset --hard`, branch force-delete and PR
  merges, by either route named in the table above, auto-merge and the merge queue included
  (`ALLOW_PR_MERGE=1` drops only the merge prompt, for the chainers' unattended runs);
  `git checkout <path>`, `git restore <path>`, a forced `checkout -f`/`switch -f` and `git clean`,
  but only when they would destroy uncommitted work (in the directory a `git -C` names); a saving `git stash` while a merge,
  cherry-pick or revert is in progress, because it drops `MERGE_HEAD`; a `git rebase` or rebasing
  `git pull` that would rewrite commits already on a remote-tracking ref;
  `git switch -C`/`git checkout -B` over a branch whose commits nothing else reaches; a merging
  `switch`/`checkout -m` while changes are staged; a push that skips or overrides the `pre-push`
  guard (`--no-verify`, `core.hooksPath`, `ALLOW_PUSH_TO_MAIN=1` or `ALLOW_TAG_REWRITE=1`,
  PowerShell's `$env:` form included); a `git push --mirror`. When a check needs git and git cannot
  be started, does not answer in time or would run in a directory the guard cannot find, it asks and
  says the check could not run and why. A `-C` path that holds a `$`, a backtick, an unquoted
  `*`, `?` or `[` or, on Windows, a cmd `%NAME%`, or starts with `~`, counts as one it cannot find;
  any other path counts only when no such directory exists as written, so `/tmp/x` is checked in
  `C:\tmp\x` where that exists. On Windows a Git Bash or Cygwin
  drive path (`/c/x`, `/cygdrive/c/x`), after `-C` or as a file (`git checkout -- /c/repo/f.txt`), is
  read as `C:/x` when it does not exist as written and `C:/x` does; when neither exists, it asks,
  also for a file already deleted that the command would restore. A
  directory made earlier in the same command (`git clone <url> d && git -C d checkout main`) is not
  there yet, so that asks too. A `checkout`, `switch`, `restore` or `clean` redirected to a target
  that holds a `$(...)`, a backtick or a process substitution (`> >(tee log)`) asks, because the
  guard cannot tell where that target ends. It reads the body of a shell wrapper too (the wrappers
  are listed under *What the guards are, and what they are not* below), and asks when a subcommand
  or flag comes from a variable it cannot resolve.

  **Known misses of `ask-destructive-git`** (the full list; limits it shares with the other Bash
  guards, such as a git alias or a script that runs git, are under *What the guards are* below):

  - A `gh api` route that is wholly a variable or ends in one, or a GraphQL query from a file, a
    variable or standard input, may merge unseen.
  - A merge through a shell alias, as `GH pr merge`, or with `gh` or `api` typed in quotes.
  - Pushed commits look local to the rebase and pull check when this clone's remote-tracking refs
    are stale or missing, as in a single-branch clone or a push to a URL.
  - Under `--git-dir` or `--work-tree`, or with a `GIT_DIR=` or `GIT_WORK_TREE=` anywhere in the
    command, the rebase, pull and branch checks stay silent and the `checkout`, `restore`,
    `switch -f` and `clean` checks look at the current directory.
  - A `cd` earlier in the same command is ignored: `cd ../other && git checkout -- f` is checked in
    the current directory.
  - On Windows, a file named by a Git Bash path (`/c/repo/f.txt`, `/tmp/repo/f.txt`) that also
    exists as written is checked there, not where Git Bash points.
  - A path quoted partway (`git checkout -- dir/"f.txt"`) matches nothing, and paths listed in a
    `--pathspec-from-file` are not read.
  - On Windows, a cmd loop variable in a `git -C` path with a letter, digit or `_` right after it
    (`%i_x`) is taken as written.
  - A shell wrapper on the line where a multi-line backtick span closes, with a backtick in its own
    words, is read only up to that backtick.
  - A here-string outside a wrapper (`bash -c "git clean -fd" <<< y`) leaves its text as an operand
    of the command inside, so that `clean` is checked against that path only.
  - Some expansions are not read: a flag from a variable the command does not assign, or from a
    computed one, after a plain argument or in double quotes; a refspec or a command name that is
    a variable; a `git` typed in quotes, or a subcommand that starts with a backslash; a variable
    subcommand behind a prefix command that takes a value (such as `timeout` with its seconds); and
    a substituted flag after a backtick span that opened on an earlier line.
  - A remote set up to mirror (`git remote add --mirror=push`) mirrors on a plain `git push`.
- **`ask-plugin-cache-edit`** asks before an Edit or Write whose target, resolved through symlinks
  and `..`, lies inside an installed plugin copy: the `cache/` or `marketplaces/` part of the
  plugins directory (`~/.claude/plugins`, moved by `CLAUDE_CONFIG_DIR` or
  `CLAUDE_CODE_PLUGIN_CACHE_DIR`), or the plugin's own root when that root is in there. The edit
  would be lost on the next update; a repo's rules go in `cla.io/overlays/<skill>.md` or
  `cla.io/project-facts.md`. Silent for a plugin run with `--plugin-dir`, for the plugin's `data/`
  directory and on bad input; if the hook itself fails to load, every Edit and Write asks.
- **`ask-secret-in-checkpoint`** asks before an Edit or Write under `cla.io/checkpoints/`,
  `cla.io/decisions/`, `cla.io/feedback/` or `cla.io/lessons-learned/` (committed briefings) whose
  new text holds a secret-shaped string: an AWS, GitHub, Anthropic, OpenAI, Slack, Google or Stripe
  live key, a `PRIVATE KEY` header, a JWT, or a `scheme://user:password@host` URL whose password is
  not a placeholder. It names the kind and the line, leaves the value out, and points at the
  checkpoint rule: name the file, not its value. Silent for placeholders (`<password>`, `***`,
  `${VAR}`), ordinary prose and on bad input; if the hook itself fails to load or its scan crashes,
  every Edit and Write asks.

**Asks and warnings are counted.** The transcript records a block but not these, so each one adds a
line, the time and the hook's name, to `cla.io/guard-log/firings.log` in the repo the session
started in. No command text is written, the folder ignores itself in git, and a repo with no
`cla.io/` gets nothing. A log that cannot be written changes no guard's answer.

**Direct pushes to `main` are NOT guarded by any of these.** That protection is a git `pre-push`
hook at `hooks/git/pre-push`, which sees the refspec git already resolved, so no way of naming the
target branch evades it. It refuses the remote's own default branch as well as `main` and
`master`, and deleting or moving a tag the remote already has. git's `--no-verify` flag skips it;
the emergency overrides `ALLOW_PUSH_TO_MAIN=1` and `ALLOW_TAG_REWRITE=1` each lift one refusal;
`ask-destructive-git` asks before each. A `git push --mirror` deletion is not reported to the
hook, so `ask-destructive-git` asks before any mirror push. A plugin cannot write to `.git/hooks`, so **every clone installs it
once**. `<plugin>` is this plugin's installed directory, a version-keyed copy under
`~/.claude/plugins/cache/`; `find ~/.claude/plugins/cache -path '*hooks/git/pre-push'` prints the hook's path in each installed version:

```bash
cp "<plugin>/hooks/git/pre-push" .git/hooks/pre-push && chmod +x .git/hooks/pre-push
```

Until you run that, nothing stops a direct push. `ask-destructive-git` tells the agent so, without a
prompt, on each push from a clone that has no `pre-push` hook git would run.

**The hook guards only the clones that installed it.** The GitHub web UI, the REST API and a clone
without the hook can still delete or move a tag, or push to the default branch. A GitHub ruleset
is the server-side guard, set by the repo's owner; the steps are in the
[developer guide](https://github.com/crisradu75/logic-artisan/blob/main/DEVELOPER-GUIDE.md#8-the-guardrails-youll-meet).

**What the guards are, and what they are not.** They catch an agent's mistakes; they are not a
sandbox or a security boundary, and a determined or confused command can get past them. For pushes
to the default branch and release tags, the server-side boundary is a GitHub ruleset the repo's
owner has to set, and the `pre-push` hook is a local backstop you install (both above). Nothing
here sandboxes any other command:

- **They read command text.** Every Bash guard but `block-cd-in-bash` also checks the body of a
  shell wrapper (`bash -c` or `eval`, and their sh, zsh, PowerShell and cmd forms) as if it were
  typed bare, its option words dropped. Heredoc text is read as data (only its `$(...)` spans as
  commands), a wrapper behind `docker exec` or `ssh` runs elsewhere and is not read, and a body too
  long to read asks. `ask-destructive-git` reads wrapper bodies three levels deep and asks when a
  git subcommand or flag comes from a variable it cannot resolve. A command that reaches git some
  other way still gets past it: a git alias (`git -c alias.p='push -f' p`), another program that runs git
  (`python3 -c "os.system('git push -f')"`, `ssh host "..."`), git itself named through a variable
  (`G=git; $G push -f`), or `git push "$@"`. No guard reads a script the command runs: the git
  commands inside `./merge.sh` are unseen, so `warn-lossy-merge-resolution` cannot warn about a
  merge such a script commits.
- **They need Python 3.8+.** Without it each hook prints that the guards are NOT running and lets
  the call through; failing closed would leave no Bash, Edit or Write at all.
- **They have a time budget.** Advisory and best-effort checks are skipped when it runs out; a hook
  the agent's runtime kills at its own timeout lets the call through.
- **The `pre-push` hook is the exception.** It reads the ref git has already resolved, so no
  spelling of the command gets past it, short of the overrides named above.

## Architecture — the fact/procedure split

CLA is portable because it separates *procedure* (generic, synced everywhere) from *facts*
(per-repo, never synced):

- **The plugin** (`skills/`, `agents/`, `hooks/`, `output-styles/`, `lib/`) holds portable
  procedure only. A guard in the source repo's gate fails if a project-specific word, a developer's
  absolute path or a reference to that repo's own issue or pull-request numbers leaks into it. It
  does not ship.
- **Overlays** — optional `cla.io/overlays/<skill>.md` files holding a rule specific to one skill in
  your repo, plus the machine-read `*.local.md` files beside them (such as `branch-prefix.local.md`).
  A skill reads its overlay only if it is there; no skill needs one. Facts go in `project-facts.md`, where skills read them.
  They live in YOUR repo, not in the plugin: the installed plugin tree is a read-only, version-keyed
  cache, so anything stored there would be unwritable and would vanish on the next update.
- **`cla.io/`** (repo root) — all per-repo state: `decisions/`, `feedback/`, the run ledgers
  `retro/spec-to-pr-runs.jsonl` and `retro/lite-pr-runs.jsonl`,
  `lessons-learned/`, and **`project-facts.md`** — the one home for every command, path, port,
  install step and env file a skill reads. A **staleness guard**
  (`skills/cla-setup/scripts/check_fact_paths.py`, also a program) fails
  when a path named there no longer exists.

## Installing and updating

CLA is installed from its marketplace and enabled per repo:

```bash
claude plugin marketplace add crisradu75/logic-artisan
claude plugin install cla@cris-logic-artisan --scope project
```

You get a snapshot pinned to an exact release tag. Then run `claude plugin list` and check that
`cla` shows no error (such as "isn't installed").

**Windows:** run the install from the shell your sessions launch with: Git Bash, or a Claude Code
session's own Bash tool. PowerShell's `Set-Location` rewrites path casing to the on-disk name, and
Claude Code keys an install by that exact string. A session started from a shell with different
casing for the same directory then finds `cla` "enabled in project settings but isn't installed"
(`claude plugin list` shows "✘ failed to load"), with none of `cla`'s skills or guard hooks active
and nothing else saying so. If both spellings are in use, install from each.

To take a newer release, refresh the catalog, update, then restart the session:

```bash
claude plugin marketplace update cris-logic-artisan
claude plugin update cla@cris-logic-artisan
```

**The installed tree is read-only.** Never edit it: it is a version-keyed cache, so an edit either
fails or lands somewhere the next update discards (the `ask-plugin-cache-edit` guard asks before
such an edit). A fix that belongs in the harness goes back via
**`/cla:report-upstream`**, which files it as an issue against the canonical source once you
approve the draft it shows. A fact that
belongs to your repo goes in `cla.io/`.

**Onboarding a fresh repo:** install (above) → `/cla:cla-setup` (scaffold `cla.io/`, write the economy rules files
`.claude/rules/cla-economy.md` and `.claude/cla-orchestration.md`, and populate the facts) → install the `pre-push` hook (see *Guardrails*).

### The CLA output style (opt-in)

The plugin ships an output style, `cla:CLA`: plain, direct prose, answer first, a short recap when
work finishes by default, and a `[y/n]` that names its item only when a decision is pending. Installing or
enabling the plugin does not turn it on. Skills run the same without it.

- **In one repo, for you:** run `/output-style cla:CLA`. It saves the choice to that repo's
  `.claude/settings.local.json`.
- **In one repo, for everyone:** add `"outputStyle": "cla:CLA"` to its committed
  `.claude/settings.json`.
- **In all your repos:** add `"outputStyle": "cla:CLA"` to `~/.claude/settings.json`. A repo whose
  own settings files set `outputStyle` keeps that value, so remove it there or change it.

Up to release 2.6.0 the style was applied automatically. To keep it, use one of the settings above.

### GitHub Copilot CLI

Scope is Copilot CLI only; the Copilot app and cloud agent are not supported. Commands and file
locations below are from GitHub's Copilot CLI documentation, read 2026-11-11
(*Adding custom instructions for GitHub Copilot CLI*, *Finding and installing plugins for GitHub
Copilot CLI*, *GitHub Copilot CLI plugin reference*, all on docs.github.com). What was live-tested
is under *Copilot CLI hook caveats* below (install and both helper agents validated with Copilot
CLI 1.0.105 and release `cla--v2.2.3`); the instructions file below was not.

```bash
copilot plugin marketplace add crisradu75/logic-artisan
copilot plugin install cla@cris-logic-artisan
copilot plugin marketplace update cris-logic-artisan   # re-fetch the catalog
copilot plugin update cla@cris-logic-artisan
copilot plugin list
```

- **Update.** Run `copilot plugin marketplace update cris-logic-artisan` (alias `refresh`; with no
  name it re-fetches every registered marketplace), then `copilot plugin update cla@cris-logic-artisan`.
- **Troubleshoot.** Check registration with `copilot plugin marketplace list`, installation with
  `copilot plugin list`, and, from the consuming repo, instruction discovery with
  `copilot instruction list`. `copilot plugin <subcommand> --help` lists the options. `copilot plugin disable
  cla` turns the plugin off without removing it. A marketplace cannot be removed while its plugins
  are installed; add `--force` to uninstall them too, and name the marketplace as `list` shows it.
  Installed plugins live under `~/.copilot/installed-plugins/`; a repository default is turned off
  with `"cla@cris-logic-artisan": false` under `enabledPlugins` in the uncommitted
  `.github/copilot/settings.local.json`.
- **Instructions are not shipped by the plugin.** The plugin reference lists no instructions
  component, so the plugin cannot deliver the writing convention that `output-styles/CLA.md` gives
  Claude Code. Copilot CLI instead reads instructions from files you own: in your repo
  `.github/copilot-instructions.md` (the usual choice: copy `com.github.copilot/COPILOT.md` there) or
  `AGENTS.md`, or for all your repos
  `$HOME/.copilot/copilot-instructions.md` (the docs say `COPILOT_HOME` replaces `$HOME/.copilot`).
  The docs define no precedence between these files and say to avoid conflicting instructions, so
  put the text below in one of them, not several. Copilot CLI also reads `CLAUDE.md`, `GEMINI.md`,
  `.github/instructions/**/*.instructions.md` and any directory in `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`,
  so check those do not conflict with it. After updating the plugin, refresh any copied CLA guidance
  from the updated `com.github.copilot/COPILOT.md`, preserving other repository-specific instructions.
  This changes nothing about the Claude Code output style.

```markdown
# Writing style

- Short plain sentences. Bullets, not paragraphs.
- Cut preamble, recaps and play-by-play. Never cut evidence: a file:line, a test result, real output.
- Keep real caveats and say what you do not know. Never trade correctness for brevity.
- Code, commands, paths, identifiers and error text are quoted exactly, never shortened.
```

<details>
<summary><b>Coming from 1.x?</b> What changed and the one run that migrates you</summary>

The `cla-init` and `sync-context` skills were merged into `/cla:cla-setup`. Run
it once: it reports what your `cla.io/` is missing, proposes moving facts out of overlays into
`project-facts.md` and the stories of dated incidents into `cla.io/lessons-learned/` (any rule they
state stays in the overlay), and proposes deleting overlays left with no rule. The same run:

- lists the retired ledgers it finds (`codify-runs.jsonl` among them; only `spec-to-pr-runs.jsonl`
  and `lite-pr-runs.jsonl` are written now) and deletes them on your yes;
- adds a `.gitignore` line for the `multi-lite`/`multi-pr` run notes, which are now local working
  state, and offers to untrack any notes files git already tracks. Both chainers refuse to start
  until git ignores their notes.

Also gone: `codify-retro` (`codify-learnings` now escalates a rule that failed again), and
`multi-pr`'s choice of merge policy. It has one now: merge only what a later change needs, and
leave the rest open.

`log_run.py` now refuses a `spec-to-pr` run record of the wrong shape, and `spec-to-pr-retro` skips
an old-shape record it cannot read and names it. To rewrite old records once, run the migration
script from a clone of the source repo (it does not ship):
`python3 <clone>/plugin-tests/scripts/migrate_run_records.py cla.io/retro/spec-to-pr-runs.jsonl --dry-run`,
then again without `--dry-run`.

The marketplace install is the only route in. `update-cla`, the old pull-based file-sync updater,
has been deleted; a repo still carrying a `.cla-sync-lock.json` from it can delete that too.

</details>

## Testing

**The plugin ships no tests, on purpose.** Everything in this directory is something you can
invoke, read, or have fire on your behalf. An installed plugin is a read-only, version-keyed cache
with no pytest gate over it, so a test filed here could never run in your repo.

CLA's own suite runs in the repo that develops it, as one pytest scope outside the plugin
directory: the skills' tests, the guards over the hooks and the shared library, and the source
repo's own launchers and catalog. There is no CI; that local run is the gate. **None of it is for
you to run.** To check your own repo, run the path checker, which is a program:

```bash
python3 <plugin>/skills/cla-setup/scripts/check_fact_paths.py
```

It takes one optional flag, `--repo-root <path>` (default: the repo the process is in, resolved
via git), and reports through its exit code — **`0`** clean, **`1`** violations with every offending
file, line and path named, **`2`** could-not-run, which is never a pass. Stdlib Python only; nothing
to install.

Every repo-relative path named in `cla.io/project-facts.md` or in a `cla.io/overlays/<skill>.md`
must still resolve on disk. `/cla:cla-setup` runs it once after it writes; **beyond that, you own
when it runs** — your gate, your pre-commit, or by hand. Nothing in the plugin schedules it. A path
containing a placeholder (`{...}` or `<...>`) is never checked, so write example paths with one
(`{plugin}/scripts/common.py`); a stale line whose path also ends a tracked path elsewhere carries a
hint naming where.

> **Coming from a `0.x` release?** Every release up to and including `cla--v0.10.0` shipped the
> plugin's own pytest tree, and the guidance of that era told you to wire its
> `conformance-checks/tests` directory into your local gate. **Nothing from `1.0.0` on ships that
> tree, under any name.** A gate still pointing at it either fails on a missing directory or, worse,
> passes while checking nothing. Delete that wiring. What it was guarding about YOUR repo — dead
> paths in `cla.io/` — is now `check_fact_paths.py` above.
>
> **Coming from `2.6.0` or earlier?** `check_no_project_tokens.py` no longer ships: it checks the
> plugin's own text, not your repo. If your gate calls it, remove that call.

## Layout

```
.claude/plugins/cla/
  .claude-plugin/plugin.json   manifest
  plugin.json                  GitHub Copilot CLI (Agent Plugins 1.0) manifest, smoke-tested with CLI 1.0.105
  agents/                      read-only helpers (doc-sweeper, fact-gatherer) and reviewers
  com.github.copilot/agents/   the same agents for GitHub Copilot CLI, generated from agents/
  com.github.copilot/          Copilot CLI: hooks/hooks.json wiring, agents/, and COPILOT.md (copied to repository instructions)
  hooks/                       guard hooks + hooks.json wiring; copilot-pretooluse.py and
                               copilot-posttooluse.py (Copilot CLI adapters over the same dispatchers);
                               probe-python.sh and probe-python.ps1 (interpreter probes); git/pre-push
  lib/                         log_run.py — writes the two run ledgers, spec-to-pr-runs.jsonl and lite-pr-runs.jsonl
  output-styles/               CLA.md, the Claude Code output style (opt-in)
  skills/<name>/               (references/ scripts/ present as each skill needs)
    SKILL.md                   the skill (portable procedure)
    references/                supporting refs (portable — overlays live in your cla.io/)
    scripts/                   deterministic helpers (stdlib Python)
```

### Copilot CLI hook caveats

The Copilot CLI install, one skill and both helper agents were smoke-tested against
`cla--v2.2.3` with Copilot CLI 1.0.105; the profiles omit model IDs, so Copilot inherits the
session model. Release `cla--v2.3.0` adds separate Copilot `PreToolUse`/`PostToolUse`
guard wiring without changing Claude's hooks. In autopilot, confirmation is denied because Copilot
cannot prompt.
Copilot documents hook timeouts as fail-open. Every Copilot Edit or Write whose payload has no
`file_path`, or no `new_string` (Edit) or `content` (Write), is denied, because the guards could
not check it. Edit/Write behavior is adapter-tested but not
live-tested. The adapter handles shell and file tools only, so `warn-agent-dispatch` and
`warn-agent-reply-format` do not run under Copilot CLI; Windows PowerShell wiring is untested. A live
timeout probe confirmed the hook is killed at its timeout while the tool call proceeds. Hook
timeout is 30 seconds and fail-open, so it is not a guaranteed block. Direct pushes to `main` remain protected by the
separately installed Git `pre-push` hook. Skills that require Claude-only agent delegation,
skill chaining, model routing, or permission settings are marked unsupported in their `SKILL.md`
files. `autopilot` is marked degraded instead: it follows the ship skills' instructions inline, one
item at a time, reviews its own diff, and has not been run under Copilot CLI. Skills ask their
questions in plain text, so a question needs no Claude-only tool. Other skill text may still name
Claude's `Agent` or `Skill` calls or `${CLAUDE_PLUGIN_ROOT}`; Copilot CLI does not provide those
Claude-specific interfaces or expand that placeholder for the plugin. Copilot app and cloud agent
support are out of scope.

Install, update, troubleshooting and the instructions file (Copilot CLI does not apply plugin output
styles) are under *GitHub Copilot CLI* in *Installing and updating* above.

That is the whole published tree. The suite, the mutation corpora, the pytest configuration and the
release workflow all live outside it, in the canonical source repo only — see *Testing* above.

Per-repo state lives outside the plugin, at your repo root under `cla.io/` — including
`overlays/<skill>.md`. Nothing in the plugin tree is yours to edit.

MIT licensed; see [LICENSE](https://github.com/crisradu75/logic-artisan/blob/main/LICENSE) in the
source repo.
