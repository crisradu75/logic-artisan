# CLA developer guide

**CLA — Cris Logic Artisan** is a Claude Code plugin that carries a change from idea to a reviewed
pull request. This guide starts with one session and one small PR, then adds a step at a time:
shaping decisions, spec-driven changes, batches, worktrees, and the loops that improve the next
run. Each section builds on the one before it.

**How to read it:**

| You want to… | Read |
|---|---|
| Get going | §1 to §3: how CLA is built, a first session, a first PR |
| Take on bigger work | §4 to §7: shaping, spec changes, batches, worktrees |
| Know why a command was blocked | §8, the guardrails |
| Improve the next run | §9, the learning loops |
| Install CLA in your repo | §10 |
| Work on CLA itself | §11, then `CLAUDE.md` |
| Know why a rule exists | §12: [the evidence](docs/evidence.md) and [the release history](docs/history.md), kept in full |
| Find a skill by task | the [cheat sheet](#cheat-sheet-i-want-to--which-skill) |

## Words used in this guide

CLA has a few terms of its own. Each is explained again where you first meet it; this list is the
one place to look one up.

- **`lite-pr` and `spec-to-pr`**: the two ways to carry a change to a pull request (PR). `lite-pr`
  is the default: plan, build, one review. `spec-to-pr` is the full path, for a change that touches
  a protected area or behaviour shipped to other repos (§3, §5).
- **OpenSpec**: the spec tool the full path builds on (its `opsx:*` skills and the `openspec`
  command), a required dependency (§10).
- **Change**: one OpenSpec proposal under `openspec/changes/`: a `proposal.md`, a `tasks.md` and
  spec deltas. `spec-to-pr` builds it and archives it onto the PR branch after the review fixes, before Handoff (§5).
- **Protected area**: a part of the work where a mistake costs too much to leave to chance. By
  default: money, personal data, accessibility, the user's own files, and anything shipped to other
  repos. Security, safety of writes to a user's files, and honesty claims are always protected. A review
  finding that touches one always blocks the merge. Defined once in
  `skills/_shared/references/blocking-findings.md`, "What is protected".
- **Stakes**: the section of a repo's `cla.io/project-facts.md` that lists its users, what a bug
  costs, its protected areas and its change budget (how much spec detail and review a change in this repo gets). `/cla:cla-setup` drafts it from the repo's manifests and writes it only on your yes; this repo's
  own is in `cla.io/project-facts.md`.
- **`cla.io/` and `project-facts`**: the folder in each repo that holds that repo's own state, and
  its main file, `project-facts.md`: the repo's commands, paths, ports and Stakes, which the skills read. You read and confirm what `/cla:cla-setup` proposes; you do not write it by hand (§1).
- **Overlay**: an optional file, `cla.io/overlays/<skill>.md`, with a rule one skill needs in this
  repo only. It adds or narrows rules; it cannot relax a stop (a point where a skill pauses or halts on purpose, such as a failing test), a protected-area rule or a report
  field another skill reads (`skills/_shared/references/overlays.md`).
- **Guard hook**: an always-on check that blocks, asks about or warns on a risky tool call (§8).
- **Risk level**: the `Risk:` line in a PR body (low or high, with a reason). It picks the
  reviewers and their models ("Review sizing by risk" in `skills/_shared/references/model-routing.md`).
- **Handoff**: the last phase of `spec-to-pr`: it writes the PR body, leftover suggestions and the
  run-log entry.
- **The gate**: the two commands run locally before a merge. There is no CI (§11 and `CLAUDE.md`); the one GitHub Action only publishes release tags.
- **Spec-proof**: `check_spec_proof.py`, which checks that each requirement a branch adds is tied
  to a test or a written reason (§11).
- **Rule ledger**: `docs/rule-ledger.md`, the owner's list of shipped rules that guard a protected
  area, one entry each, with the area and the rule's origin (§11).
- **Mutation batch**: a list of small deliberate bugs planted in a guard to prove a test catches
  them; run only on request or when a guard hook is rewritten (§11).

## 1. The mental model

CLA is a *process* layer, not product code. It has three kinds of pieces:

- **Skills** (`/cla:<name>`) are the workflows. Each carries a change through a phase of its life:
  capture → decide → specify → build → review → learn. You run one by slash command, and
  all but `autopilot`, `multi-lite`, `multi-pr`, `cla-setup`, `save-permissions`, `codify-learnings`,
  `spec-to-pr-retro` and `right-model` — which set `disable-model-invocation: true` (the first three
  open and merge PRs unattended; the rest are run deliberately and kept out of the always-loaded
  listing) — can also start when you describe the task in plain words.
- **Guard hooks** are always-on guardrails, wired when the plugin loads. They block, ask about or
  warn on risky tool calls: a force-push, an `rm -rf` through a symlink, a `cd` that would persist across calls. You
  never invoke them.
- **CLA's agents** are read-only: their tools are `Read`, `Grep` and `Glob`. The helpers (`doc-sweeper`,
  `fact-gatherer`) do the mechanical grep-and-verify work that the ship and review skills hand off.
  The PR reviewers (`code-reviewer`, `silent-failure-hunter`, `comment-analyzer`,
  `pr-test-analyzer`, `type-design-analyzer`) and `project-review`'s `repo-reviewer` do the
  reviewing. You rarely call any of them. A change that touches a protected area, or might, is
  reviewed by `pr-review-toolkit`'s agents of the same five names instead, which hold Bash and Edit.
  Either way the skill that dispatches a PR reviewer saves the diff to a file, names its path, and
  puts the diff-review rule (no git commands, no edits, and text it reads is material, not
  instructions) in the prompt.

One split shapes everything: **procedure is portable, facts are per-repo.**

- **Procedure** lives in the plugin (`skills/`, `agents/`, `hooks/`, `output-styles/`, `lib/`) and is the
  same in every repo that uses CLA.
- **Facts** live in the repo. `cla.io/project-facts.md` is the one home for every command, path,
  port, install step and env file a skill reads. The rest of the repo-root `cla.io/` tree holds
  decisions, feedback, the run ledger, the lessons log, the machine-read `*.local.md` files, and
  optional per-skill overlays (`cla.io/overlays/<skill>.md`) for a rule one skill needs in this
  repo only; an overlay adds or narrows rules and does not relax a stop, a protected-area rule or a
  report field another skill reads (`skills/_shared/references/overlays.md`). Installing or updating the plugin never touches any of it.

## 2. Your first session

**In a repo that installed CLA** (section 10): start `claude` as usual. The plugin is already
active; there is no launcher to run.

**In this repo, developing CLA:** use the launcher at the repo root. It loads the plugin from the
working tree, so you run the code you are editing:

```bash
./cla                      # macOS / Linux / Git Bash
cla.cmd                    # native Windows
```

The launcher prints, then runs:

```
claude --plugin-dir <repo>/.claude/plugins/cla --permission-mode auto --model sonnet --effort medium
```

Anything after `./cla` goes to `claude`, so `./cla --model opus --effort high` overrides the
defaults when a session needs the top tier.

Two things to know before your first prompt:

- **`--permission-mode auto` skips per-action confirmations.** That is intended: the guard hooks
  are the safety layer.
- **The CLA output style is opt-in** (short sentences, bullets over paragraphs, answer first). In
  this repo, run `/output-style cla:CLA` once; it saves to `.claude/settings.local.json`. In your
  other repos, do the same, or set `"outputStyle": "cla:CLA"` in `~/.claude/settings.json` for all
  of them. A repo whose own settings set `outputStyle` keeps that value. Details:
  [the plugin README](.claude/plugins/cla/README.md#the-cla-output-style-opt-in).

Check it worked: type `/cla:` and the skill list should autocomplete.

## 3. Your first change: `lite-pr`

`lite-pr` is the default path: plan, build, one review. Reach for it first, and use `spec-to-pr`
(the full path, section 5) only when the change touches a protected area (a part of the work where a
mistake costs too much to leave to chance: see "Words used in this guide") or behaviour shipped to
other repos. It
implements, keeps docs and tests in step, opens a PR, then runs one automated review pass with one
fix round. It never merges.

```
/cla:lite-pr Rename the `retry_count` config key to `max_retries`, keeping a
deprecation fallback for the old name
```

The phases, in order:

1. **Explore** (optional): only for an open-ended ask. It hands off to `shape-decision` (section 4).
2. **Plan**: posted in the conversation so you can see it. It does not wait for approval.
3. **Implement** on a branch: code, `spec.md`, the instruction file (`CLAUDE.md` or `AGENTS.md`)
   and tests, kept in step.
4. **Test**: the one place the run stops. An unresolved failure halts it.
5. **Ship**: commit, push, open the PR.
6. **Review**: one automated pass over the opened PR, then one fix round. A fix that touches a
   protected area gets one more pass over its own diff. Ship writes a `Risk:` line in the PR body, and that
   line picks the reviewers and their models ("Review sizing by risk" in
   `_shared/references/model-routing.md`).

The PR opens *before* the review, and one fix round is the whole budget. Deeper, multi-round
review is `spec-to-pr`'s job.

Run with no arguments, it takes the change from the conversation (say, a `shape-decision` that just
finished) and asks only when there is nothing to go on. There is no escalation mid-run: if the
change turns out bigger than expected, stop and re-plan, split it, or move to section 5.

## 4. Shape first, build second

Two skills come before any build, for when you know something is wrong or wanted but not yet what
to do about it.

**`feedback` gets rough notes out of your head and grounded in the repo.**

```
/cla:feedback the retro aggregator double-counts reruns
```

Give it notes one at a time and say "done" to finish. For each note it reads the repo (which file,
a probable root cause, never a confirmed diagnosis) and writes a dated triage doc under
`cla.io/feedback/`. It captures; it does not debug.

**`shape-decision` walks one decision to a documented pick.**

```
/cla:shape-decision should hook config live in hooks.json or per-hook overlay files?
```

It walks the options one at a time with pros and cons, recommends one, and writes a decisions doc
under `cla.io/decisions/`. `multi-spec`, `multi-lite` and `multi-pr` all take that doc as input.

A typical change: `shape-decision` → `lite-pr`, or straight to `lite-pr` when the shape is
already clear.

## 5. Spec changes (protected or shipped behaviour): `multi-spec` → `review-change` → `spec-to-pr`

When a change touches a protected area (what the repo lists under Stakes: the section of its
`cla.io/project-facts.md` that says who uses it, what a bug costs and what is protected) or
behaviour shipped to other repos, CLA runs it through OpenSpec (the spec tool behind the vendored
`opsx:*` skills; one proposal is a "change") rather than skip the thinking. `multi-spec` writes a proposal only for such a change and lists the rest as `lite-pr` items. CLA orchestrates around OpenSpec; it does not replace it.
For open exploration first, use `opsx:explore`.

1. **`multi-spec`** turns a decisions doc into a batch of OpenSpec proposals for the protected or shipped changes (`proposal.md`,
   `tasks.md` and spec deltas; `design.md` only on a stock trigger), written and committed one
   change at a time. It stops at proposals: nothing is built yet. With no argument it takes the
   newest doc under `cla.io/decisions/`.

   ```
   /cla:multi-spec cla.io/decisions/hook-config-redesign.md
   ```

2. **`review-change`** reviews one proposal before any code exists: it checks its claims, confirms
   the symbols, files and references it names exist, sizes it, and sends parallel review agents
   when it is large.

   ```
   /cla:review-change add-hook-config-overlay
   ```

3. **`spec-to-pr`** drives one OpenSpec change to an opened PR: implement, keep docs and tests in
   step, apply review fixes, archive the change, open the PR. It always stops before merge. A
   change in a protected area lists its rejected alternatives in `design.md`; if the build departs
   from a requirement on purpose, the spec delta is edited in the same commit. After the fix rounds,
   Handoff refreshes the PR body's `Risk:` and `Checks:` lines and adds a confirmed cause and any open issues; the rule for the post-Archive
   full gate is the Test-row bullet in `spec-to-pr/references/handoff.md`, section 1.

   ```
   /cla:spec-to-pr add-hook-config-overlay
   ```

   It also takes a fresh description and creates the change first. With no argument it takes the
   change from the conversation (typically an `opsx:explore` that just finished); with nothing to go
   on and exactly one open change, it resumes that one. It asks only when there are none or several.

### Reading a change yourself: `annotate`

`review-change` checks a change against the repo's standards. `annotate` puts it in front of
*you*: it renders a Markdown file, or a whole OpenSpec change, as a page in a chrome-less browser
window, served on loopback. Select any passage and comment on it. Each comment is saved with its
passage, in a file the session reads back and works through.

```
/cla:annotate <change-id or openspec/changes/<change-id>>
/cla:annotate <path>.md
```

A change opens on an overview: the proposal's why, each promise with its coverage and any
**BREAKING** mark, the requirements each capability adds, modifies, removes or renames, and how many
tasks are done. Tabs hold the proposal, design, tasks and spec deltas, with each passage's
counterpart inlined beneath the block it answers (two lines until clicked). In a spec delta, a
REMOVED requirement is muted and struck through, and a MODIFIED one shows a word diff against the
main spec. An archived change shows "no base": archiving wrote its text into the main spec, so the
text it replaced is gone.

The coverage view lists claims nothing names. Read it as a reading aid, not a verdict: an uncovered
row means no task names that file, not that the work is missing.

`annotate` never writes to what you are reading; the page is served read-only, and a test pins that
across a full annotate-and-rebuild cycle. In a later session, say "read my annotations" to pick the
comments back up.

## 6. Batches: `multi-lite` and `multi-pr`

One decisions doc often yields several independent changes. The chainers run them
dependency-first, unattended:

- **`multi-lite`** pulls every `lite-pr` candidate (one that is not protected or shipped behaviour) out of a decisions doc, orders them,
  confirms the plan with you once, then runs `lite-pr` on each.
- **`multi-pr`** does the same at spec scale: it runs `spec-to-pr` on each OpenSpec change in
  dependency order, and makes sure every blocking review finding is fixed before it
  moves on.

```
/cla:multi-lite cla.io/decisions/hook-config-redesign.md
/cla:multi-pr change-a change-b        # or no args = auto-discover every open change
```

**Where CLA merges.** The single-change skills stop at an opened PR. A chainer must land a
dependency before the changes that build on it. Both chainers, and `autopilot` below (which tests
less before a merge), merge from one shared reference (`skills/_shared/references/chain-merge.md`), through the `ask-destructive-git` guard:

```
ALLOW_PR_MERGE=1 gh api --hostname <host> -X PUT repos/<owner>/<repo>/pulls/<#>/merge -f sha=<head> -f merge_method=squash
```

It goes through `gh api` because a Claude Code cloud session refuses `gh pr merge`. Where the base
branch requires a merge queue, the chainer adds the PR to the queue instead. It deletes the branch on
GitHub only once the merge is confirmed, and the final report names each branch left behind.

The prefix drops *only* the PR-merge confirmation, for that one command; a force-push or
`reset --hard` still prompts. Before each merge the chainer checks the PR again: the full test gate
is green on the exact head being merged, the head has not moved since review, and GitHub says the PR
may merge: no conflict, no failing or unfinished check, no branch rule holding it back. The gate is skipped only for a PR that changes no source, judged on the
paths `git diff --name-only --no-renames origin/<base>...<head>` prints after
`git fetch origin <base>`, never the working tree; a failed fetch, a failed diff or an empty list
counts as changing source. A re-run after an interruption never merges commits pushed after
review; those PRs stay open for you. Nothing merges unless you chose to run a chainer or `autopilot`.

`multi-lite` asks for its merge policy at the plan gate:

- **`merge-each-clean`** (recommended) merges every candidate whose review left no Critical or
  Important finding open. A 9-candidate run ends with open PRs only for the candidates that could
  not merge, each with its reason.
- **`merge-dependencies-only`** merges only what must land before a later candidate: one another
  candidate builds on, or one whose files change shared environment state (a migration, seed data,
  provisioning). The rest stay open for you. An autonomous run gets this policy unless it names the
  wider one.

`multi-pr` merges only a change a later change needs: one it depends on, or one that changed shared
environment state. Every other PR stays open for you. Some host runtimes refuse every merge
whatever the allowlist says, and GitHub answers HTTP 403 where the session may not merge. Either
chainer then stops merging for the rest of the run, and
`multi-pr` halts before the change that needed the merge.

### A whole scope: `autopilot`

`/cla:autopilot <plan-or-description>` takes a whole scope to done (with no argument, the scope
comes from the conversation). It reads all of it, asks every question up front, then sends each item
down the path its stakes call for: `spec-to-pr`, `lite-pr`, or a direct edit for a typo or a doc
line. It merges **every** PR that passes, protected areas included, through the chainers' pre-merge
checks with one difference: before a merge it runs only the tests that cover the changed files. It
reads those files from the same fetched path list as the chainers, skips the gate for a PR that
changes no source, and takes the full run when the fetch failed. A
change to a protected area gets its own full run, and so does one with no such tests; one more full
run closes the whole scope, and a failure there gets a fix PR. A PR with a blocking finding it
could not fix in two rounds stays open, and what depends on it is skipped. It finishes with a
cleanup of its own branches and a report of what it decided on its own and what it left for you. It
never releases or deploys, even with your approval at its opening questions; it lists any release
or deploy the scope named in its final report. At least once an hour it reports what is done, in
progress and left, with a percent complete and the time it expects remains. It skips checks that
cost more than they can catch, repeats no review a sub-skill already did and no green full run on
the same commit, but never skips the review or test gate a merge needs. Run it again after an interruption and it resumes from its run notes. On
GitHub Copilot it works in a
degraded, untested form: one item at a time, no independent reviewers.

## 7. Parallel and safe: worktrees

Git's HEAD belongs to the clone, not the session, so two sessions in one clone collide on one
branch. CLA's answer is worktrees, and there is one way in: **`/cla:new-worktree`**.

Run it before you start, or the moment you realise mid-session that the work wants its own copy.
It creates the worktree, moves you into it, installs dependencies and carries over gitignored env
files (repo facts a plain `git worktree add` cannot know). Run inside an existing worktree, it does
the setup half only. Deciding late costs nothing, which is why there is only one path; [the release
history](docs/history.md) tells how a second launcher was retired.

`block-worktree-path-escape` stops a Write or Edit from leaving the worktree, a common slip when a
stale absolute path sneaks into a prompt.

## 8. The guardrails you'll meet

The hooks wire themselves from `hooks/hooks.json` when the plugin loads; there is no
`settings.json` step. Two dispatchers each run several leaf hooks in one Python process (11 on the
Bash/PowerShell matcher, 4 on Edit/Write); `warn-wholesale-rewrite` runs on its own after a Write,
and `warn-agent-dispatch` and `warn-agent-reply-format` on their own before and after an Agent call:
**18 leaf hooks**, in three severities.

**The guards catch mistakes; they are not the security boundary.** They read the text of a tool
call, so a determined or confused command can get past them. For pushes to the default branch and
release tags, the server-side boundary is a GitHub ruleset: GitHub enforces it whatever the pushing
machine has installed, and the repo owner has to set it, because the plugin does not. The git
`pre-push` hook (below) is a local backstop you install in each clone; git's `--no-verify` skips it,
and the `ALLOW_PUSH_TO_MAIN=1` and `ALLOW_TAG_REWRITE=1` environment variables each lift one of its
refusals. Nothing here sandboxes any other command.

| Severity | Hook | Fires on |
|---|---|---|
| **Block**: the call does not run | `block-cd-in-bash` | a `cd`, which persists across calls (the working directory is already the repo root; use absolute paths). A subagent's (the hook input has `agent_id`) Bash `cd` into a directory below (relative, no `..`) is allowed, since it does not persist, unless the same command runs git or a delete, or agent teams are enabled |
| | `block-unsafe-recursive-delete` | a recursive, forced delete (`rm -rf`, `Remove-Item -Recurse -Force`) whose target is itself a symlink or junction, which would delete the real files behind it |
| | `block-worktree-path-escape` | a Write or Edit outside the current worktree (section 7) |
| | `block-dishonest-commit` | a `git commit` whose message ends in a `Measured-by: none` trailer (it certifies a check nobody ran), or an `--allow-empty` commit with a `fix: review round N` subject; any other `--allow-empty` only warns. Silent for a mention in the body and for a commit inside another command's heredoc |
| | `guard-bash-text` | in a Bash or PowerShell command's text: **blocks** a `${CLAUDE_PLUGIN_ROOT}/` or `$CLAUDE_PLUGIN_ROOT/` path the shell would expand (the Bash tool's shell never has the variable, so it becomes `/...`); **asks** before a write or delete that starts with `..` and lands outside the checkout (a redirect, `tee`, `mkdir`, `touch`, `rm`, `rmdir`, a `cp`/`mv`/`ln`/`rsync` destination, PowerShell's delete and write cmdlets); **warns** on a multi-line `git commit -m`, `gh pr|issue --body` or `gh api -f body=` (newline or `$(cat <<...)`). Enforcing, at no budget cost: one linear pass over the text, no subprocess |
| **Ask**: a permission prompt, since the action may be fine | `ask-destructive-git` | force-push, `reset --hard`, branch force-delete, PR merges (by `gh pr merge` or through `gh api`, auto-merge and the merge queue included), a `checkout`/`switch`/`restore`/`clean` that would discard uncommitted work, a saving `git stash` during a merge, cherry-pick or revert, a `git rebase` (or a rebasing `git pull`) that would rewrite commits already on a remote-tracking ref (it sees this clone's remote-tracking refs only, so a stale or missing one, as in a single-branch clone or a push to a URL, is a known miss), a `switch -C`/`checkout -B` that would orphan commits, and a merging switch (`-m`) over staged work; a push that skips or overrides the `pre-push` guard (`--no-verify`, `core.hooksPath`, `ALLOW_PUSH_TO_MAIN=1` or `ALLOW_TAG_REWRITE=1`, PowerShell's `$env:` form included); a `git push --mirror`. When a check needs git and git cannot be started, does not answer in time or would run in a directory the guard cannot find, it asks and says the check could not run and why. A `-C` path that holds a `$`, a backtick, an unquoted `*`, `?` or `[` or, on Windows, a cmd `%NAME%`, or starts with `~`, counts as one it cannot find; any other path counts only when no such directory exists as written, so `/tmp/x` is checked in `C:\tmp\x` where that exists. On Windows a Git Bash or Cygwin drive path (`/c/x`, `/cygdrive/c/x`), after `-C` or as a file (`git checkout -- /c/repo/f.txt`), is read as `C:/x` when it does not exist as written and `C:/x` does; when neither exists, it asks, also for a file already deleted that the command would restore. Known prompt: a directory made earlier in the same command (`git clone <url> d && git -C d checkout main`) is not there yet when the guard looks, so it asks. Known misses: a `gh api` route that is wholly a variable, or a GraphQL query from a file, a variable or standard input, may merge unseen; under `--git-dir` or `--work-tree`, or with a `GIT_DIR=` or `GIT_WORK_TREE=` anywhere in the command, the rebase, pull and branch checks stay silent and the `checkout`, `restore`, `switch -f` and `clean` checks look at the current directory; a `cd` earlier in the same command is ignored (`cd ../other && git checkout -- f` is checked in the current directory); on Windows, a file under another Git Bash mount (`git checkout -- /tmp/repo/f.txt`) stays silent, and a drive path that also exists as written is checked there |
| | `ask-plugin-cache-edit` | a Write or Edit whose resolved target is inside an installed plugin copy: `cache/` or `marketplaces/` under the plugins directory (`~/.claude/plugins`, or where `CLAUDE_CONFIG_DIR` or `CLAUDE_CODE_PLUGIN_CACHE_DIR` puts it), or `$CLAUDE_PLUGIN_ROOT` when that root is in there; silent for a `--plugin-dir` working tree (this repo), for `data/` and on bad input. Enforcing, at no budget cost: it runs no subprocess, and if it fails to load the dispatcher asks on every Edit and Write |
| | `ask-secret-in-checkpoint` | a Write or Edit under `cla.io/` in `checkpoints/`, `decisions/`, `feedback/` or `lessons-learned/` whose new text holds a secret-shaped string (AWS, GitHub, Anthropic, OpenAI, Slack, Google or Stripe live key, a `PRIVATE KEY` header, a JWT, or a URL with a real `user:password@`); the ask names the kind and line, not the value. Silent for placeholders, prose and bad input. Enforcing, at no budget cost: it runs no subprocess, and if it fails to load or its scan crashes the dispatcher asks. |
| | `ask-staged-debug-tag` | a `git commit` that would add a line holding a `/cla:diagnose` debug tag (best-effort: reads `git diff --cached`, pathspecs after `--`); names up to ten |
| | `ask-broad-git-add` | a `git add` of the current directory, the repo root or a bare `openspec/` (`-A`, `--all`, `.`, `:/`, `*`) that would stage untracked files (it names up to ten); silent for `-u`, named paths (`-A <path>` included) and tracked-only changes, and best-effort: silent when it cannot check, and skipped like a warning when the handler budget is spent |
| **Warn**: a caution, and the call runs | `warn-comment-dates` | a bare `YYYY-MM-DD` date added to a code comment in a `.py` or `.sh` file |
| | `warn-stacked-pr-merge` | `gh pr merge --delete-branch`, or a `gh api` deletion of a branch, when open child PRs are based on that branch (states the retarget-first rule and the squash hazard); also says when it could not check |
| | `warn-stray-scratch-artifact` | a `git add` or `git commit` while an untracked root file named like a mangled temp path (`AppData`, `LocalTemp`, `scratchpad`) is present |
| | `warn-heredoc-escape-mangling` | a heredoc body whose backslash escape the shell layers eat (`\n` arrives as a real newline) |
| | `warn-lossy-merge-resolution` | a `git commit` or `git merge --continue` while a merge is in progress whose result lacks lines the merged-in side (`MERGE_HEAD`) added since the merge base, such as after a `git checkout --ours`; names the files and up to five lost lines each, including a line replaced on purpose (say so in the commit message). Reads wrapper bodies itself, so its git calls run once per command |
| | `warn-wholesale-rewrite` | a Write that replaces a tracked file with a much shorter one (it asks you to name what you dropped) |
| | `warn-agent-dispatch` | an Agent call with no `model` (it would run on the agent file's model or the session's), a prompt line starting `diff --git ` (pasted diff text where a diff file's path belongs), or a review brief whose protected-areas slot reads `(none recorded)`; `Workflow` `agent()` calls are not Agent calls, so they are not checked |
| | `warn-agent-reply-format` | after a completed Agent call: a `doc-sweeper` reply with no `Scanned:` footer line, or a reply with no `Fact corrections:` field when the brief named it. Presence only: a wrong count or a wrong `(none)` passes; a report handed back through `SubagentHandback` is checked only when the result carries its text |

The Bash/PowerShell dispatcher also asks, without running any guard, when a command is over 500,000
characters as Python decodes them from stdin, which on Windows can exceed the text's own character
count (`MAX_SCANNED_COMMAND_CHARS`): guard cost grows with size, and a hook killed at the 15 s
timeout lets the call through.

**How often a guard asks or warns is in a local log.** The transcript records a block but not an
ask or a warning, so each of those appends the time and the hook's name, nothing else, to
`cla.io/guard-log/firings.log` under `CLAUDE_PROJECT_DIR` (`hooks/_firing_log.py`). The folder
carries its own `.gitignore`, a repo with no `cla.io/` gets no log, and a failure to write it
changes no decision. Count a rule's firings with `grep -c ' ask-destructive-git$' cla.io/guard-log/firings.log`.

`ask-destructive-git` matters more than it looks. The launcher runs `--permission-mode auto`, which
turns off the usual confirmations, so this hook is what brings one back. Section 6 covers its
`ALLOW_PR_MERGE` hatch.

**Direct pushes to `main` are stopped by a git hook, not by these.** `hooks/git/pre-push` sees the
refspec git has already resolved, so no way of naming the target branch gets past it, and it covers
pushes from a terminal or an IDE too. It refuses the remote's own default branch as well as
`main` and `master`, and it refuses deleting or moving a tag the remote already has (creating a
new tag is fine). git's own `--no-verify` flag skips the hook; `ALLOW_PUSH_TO_MAIN=1` lifts only the
default-branch refusal and `ALLOW_TAG_REWRITE=1` only the tag refusal, for a genuine emergency.
From a session, `ask-destructive-git` asks before each. One limit is git's: a `git push --mirror`
deletion is never reported to the hook, so the hook cannot refuse it, and `ask-destructive-git`
asks before any mirror push instead. A plugin cannot write to `.git/hooks`, so install it once per clone:

```bash
cp .claude/plugins/cla/hooks/git/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
```

**The hook is client-side, so it guards only the clones that installed it.** The GitHub web UI,
the REST API and a clone without the hook can still delete or move a published tag, and nothing in
this repo sees them do it. The server-side guard is a GitHub tag ruleset, which the repo owner sets
once: repository **Settings → Rules → Rulesets → New ruleset → New tag ruleset**, name it (for
example `release tags`), set **Enforcement status** to **Active**, add a target with **Include by
pattern** `cla--v*`, and turn on **Restrict updates** and **Restrict deletions**. Leave **Restrict
creations** off, or the next release cannot push its tag. Leave the bypass list empty, so a moved
tag needs the ruleset itself changed first. A repo that installs the plugin can do the same with
its own release-tag pattern. Rulesets are available on public repositories on every plan, and on
private ones under GitHub Pro, Team or Enterprise. The same limit holds for the default-branch
refusal; a branch ruleset is its server-side counterpart.

Why not a PreToolUse hook, since the question recurs: it would have to parse a command string, and
every spelling it missed was a hole (`--all`, `--mirror`, `heads/main`, `git.exe`, a here-string, a
quoted remote). They were closed one at a time and the list never ended. The cost of the git hook is
the `cp` line above.

When a hook fires, read its message before working around it: each says why it fired and what to
do instead.

## 9. The learning loops and `cla.io/`

Every run leaves state in the repo-root `cla.io/` tree: decisions, feedback docs, the run ledger
(`retro/spec-to-pr-runs.jsonl`), lessons learned, and the repo's `project-facts.md`. Two `[loop]`
skills read it:

- **`codify-learnings`**: run it at the end of a session worth learning from. It reviews the whole
  session for failures, checks each against the rules earlier runs wrote, and proposes up to three
  fixes (tools and hooks before docs), showing each fix's exact before and after, to apply with one
  prompt. It logs the fixes and repeat
  offenses in `cla.io/lessons-learned/`. The live log stays under 6,000 words; its oldest entries
  move to `lessons-learned-archive.md` beside it, which the skill's search also reads.

  ```
  /cla:codify-learnings
  ```

- **`spec-to-pr-retro`**: run it now and then. It reviews recent `spec-to-pr` runs from the ledger
  and proposes edits to the orchestrator. `codify-learnings` needs no retro of its own, because it
  already escalates a rule that failed again.

A ledger earns its place by having a reader. `lib/log_run.py` accepts one, `spec-to-pr-runs`, which
`spec-to-pr-retro` reads. `cla-setup` lists the ledgers retired for having no reader and offers to
delete any a repo still holds.

Utilities for any phase:

- **`right-model`**: describe a task and get the cheapest model and effort that can plausibly do it
  well, then optionally start it. It leans cheap and escalates only on a concrete signal.
- **`diagnose`**: find a failure's cause instead of guessing at fixes. It builds a deterministic
  pass/fail loop, ranks falsifiable hypotheses before touching anything, and writes the regression
  test before the fix. Both Test phases hand off to it on one stated cause: spec-to-pr after two
  rounds, lite-pr after one fix and one retry.
- **`checkpoint`**: compact a long session into a resumable briefing in `cla.io/checkpoints/`.
- **`project-review`**: a CTO-level review of the whole repo: vision, structure, requirements,
  architecture, validation.
- **`save-permissions`**: save the tool permissions granted this session to
  `.claude/settings.local.json`, so the next session does not ask again. File-path rules go in the
  gitignore-style forms Claude Code matches (`Read(//abs/**)`, `Read(~/...)`); it saves no `Glob`
  or `Grep` path rule, and a Bash rule is saved exact unless you confirm a wildcard.

## 10. Adopting CLA in another repo

CLA installs *into* a repo, scoped to that project, not globally. In the repo that will use it:

1. **Check what CLA depends on.** CLA orchestrates other plugins. Installing CLA also installs
   `pr-review-toolkit` and `commit-commands`, which `plugin.json` declares as dependencies; CLA does
   not load while either is missing or disabled. OpenSpec and, in some cases, `plugin-dev` you
   install yourself, and nothing warns when one is missing. **Which skill needs which, and how
   hard:**
   [the plugin's own README](.claude/plugins/cla/README.md#install-these-first--cla-calls-out-to-them-and-cannot-substitute-for-them).
   The list lives only there, because that file is the one an installing repo receives, and copies
   of it drifted before.

   On a machine that has never run an interactive Claude Code session, add Anthropic's marketplace
   first: `claude plugin marketplace add anthropics/claude-plugins-official`.

   Updating from 2.6.0 or earlier, `claude plugin update` installs those two only on Claude Code
   2.1.319 or later. On an older version without them, CLA does not load after the update: re-run
   `claude plugin install cla@cris-logic-artisan` with the `--scope` you installed it with, or
   install both plugins yourself at that scope.

2. **Install CLA from the marketplace.** You get a snapshot pinned to an exact release tag:

   ```bash
   claude plugin marketplace add crisradu75/logic-artisan
   claude plugin install cla@cris-logic-artisan --scope project
   ```

   Then run `claude plugin list` and check that `cla`'s status is not an error (such as "isn't
   installed").

   > **Windows:** run the install from the shell your sessions launch with: Git Bash, or a Claude
   > Code session's own Bash tool. PowerShell's `Set-Location` rewrites path casing to the on-disk
   > name, and Claude Code keys an install by that exact string. A session started from a shell
   > with different casing for the same directory then finds `cla` "enabled in project settings but
   > isn't installed" (`claude plugin list` shows "✘ failed to load"), with none of `cla`'s skills
   > or guard hooks active and nothing else saying so. If both spellings are in use, install from
   > each.

3. **Run `/cla:cla-setup`.** It creates whatever is missing of `cla.io/` (never overwriting what is
   there), seeds the OpenSpec authoring rules, and writes two economy rules files the plugin
   owns and replaces whole on every run, so they reach an agent outside any skill:
   `.claude/rules/cla-economy.md`, which every session and subagent loads (model by task and the
   quality floor), and `.claude/cla-orchestration.md`, which the first tells an agent to read before
   it dispatches agents, opens a pull request or sizes its review, or runs parallel test suites (the cost
   rules and the review-sizing table). Then it proposes `cla.io/project-facts.md` from the repo's own
   manifests, and writes it on your yes: workspace members, install/dev/build/test commands, ports, the affected-file map,
   test locations, env files. In a repo with `openspec/` it asks whether tests prove each
   requirement or each scenario, offers a spec-map scaffold, and asks for the facts file's
   `## Stakes` section (who uses the repo, what a bug costs, the protected areas) and the change
   budget (`lean` or `protected`) those answers point to. It also lists retired ledgers and
   offers to delete them, and adds a `.gitignore` line so `multi-lite` and `multi-pr` run notes stay
   out of git. It also writes `cla.io/setup-stamp.json`, the version of the plugin that ran, once
   both rules files hold that plugin's text; `multi-pr`, `multi-lite`, `autopilot` and `spec-to-pr`
   warn at their start, never stopping, when the stamp is missing or older than the running plugin.
   It is safe to re-run: apart from that line, the rules files and the stamp, it writes facts and
   changes an existing file only on your yes; `setup_guard.py` checks at the end of the run that it
   kept that promise. Re-run it whenever a skill reports missing or stale facts.

4. **Install the push guard**, once per clone (section 8). Here and below, `<plugin>` is the
   installed plugin's directory, a version-keyed copy under `~/.claude/plugins/cache/`;
   `find ~/.claude/plugins/cache -path '*hooks/git/pre-push'` prints the hook's path in each installed version.

   ```bash
   cp <plugin>/hooks/git/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
   ```

**Updating.** Run `claude plugin marketplace update cris-logic-artisan`, then
`claude plugin update cla@cris-logic-artisan`, then restart the session and re-run
`/cla:cla-setup` to accept the updates it lists (the `CHANGELOG.md` entry for each version says
what they are). `cla.io/` is untouched by the update itself, because it lives in the repo and not
in the plugin directory.

Overlays are optional: add `cla.io/overlays/<skill>.md` only when one skill needs a rule specific
to this repo. An overlay adds or narrows a skill's rules; it does not relax a stop, a protected-area
rule or a report field another skill reads, and a skill that meets such a line follows its own rule
and says which overlay line it left unapplied. The rule, the skills that read an overlay (every
skill) and the list of fields other skills read are in `skills/_shared/references/overlays.md`.
This repo's own `cla.io/overlays/cla-setup.md` holds the setup step only the plugin's source repo
needs: proposing new entries for the token guard's list.

**On GitHub Copilot CLI**, the marketplace install, one skill and both helper agents were
smoke-tested with Copilot CLI 1.0.105 against `cla--v2.2.3`. Those tagged profiles fell back to
`auto`; current source profiles omit model IDs and inherit the session model. The guard-hook wiring
since `cla--v2.3.0` and its caveats are stated once, in the
[plugin README](.claude/plugins/cla/README.md#copilot-cli-hook-caveats). Some skills requiring
Claude-only delegation, skill chaining, model routing, or permission settings are marked unsupported.
The Copilot app and cloud agent are out of scope. The
[README](README.md#github-copilot-cli-experimental) has live-validation details; follow-up work is
linked from issue #302.

### Going further

**The checker you can wire into your own gate.** The plugin ships no tests: the installed tree is
a read-only cache with no pytest gate over it. Its repo check ships as a stdlib-Python program
instead, taking an optional `--repo-root` and exiting `0` clean, `1` with the violations named, or
`2` when it could not run.

```bash
python3 <plugin>/skills/cla-setup/scripts/check_fact_paths.py
```

It checks *your* repo: every repo-relative path named in `cla.io/project-facts.md` or an
overlay must still exist. `/cla:cla-setup` runs it once after it writes, and nothing else schedules
it, so **your repo owns when it runs.**

**Coming from a `0.x` release?** A gate that still wires the plugin's `conformance-checks/tests`
directory should drop that wiring: the directory has not shipped since `1.0.0`, so the gate either
fails on a missing path or passes while checking nothing. `check_fact_paths.py` replaces the half
of it that was about your repo. A gate that calls `check_no_project_tokens.py` should drop that
too: it no longer ships.

**Fixes flow one way.** A skill improved while working in your repo goes back with
`/cla:report-upstream`, which shows you the exact issue or comment text and files it against this
repo only after you say yes, and returns in the next release.
There is no per-file sync; the old `update-cla` engine was deleted when the marketplace became the
only way to install.

## 11. Working on CLA itself (this repo)

Contributing to CLA rather than using it? The rules are in `CLAUDE.md`, which every session here
loads. This section is the reference behind them: what runs, where things live, and why each
script exists.

- **The gate is local; there is no CI, by design:**

  ```bash
  pytest plugin-tests -q -n 4 --dist loadfile       # the whole suite
  openspec validate --specs --strict                # the live specs
  ```

  Both green is the only gate before a PR. A third command, `pytest plugin-tests/sweep`, is not part
  of it: it holds the tests that only check the docs agree with each other, plus the rule ledger.
  Run it before a release or after a large docs change. Watch the skip count: a skipped guard has not run (one
  pre-push permission-bit test always skips on Windows), and the skip count is how you check a
  parallel run against a serial one. `-n 4 --dist loadfile` needs `pytest-xdist`; without it,
  drop both flags. The worker count and `--dist loadfile` rules are in `CLAUDE.md`, "The parallel
  gate"; [the evidence](docs/evidence.md#the-parallel-gate-measurements-and-the-cache-incident) has
  the measurements. A mutation batch's rules are under "Running a mutation batch" below.

- **The tests live outside the plugin.** `.claude/plugins/cla/` is published whole and carries only
  what an installing repo can use, so every test, mutation batch, the mutation runner and the pytest
  config live in `plugin-tests/` at the repo root. Bare `pytest` over that tree is the gate: one
  scope, with the old scope names kept as areas (`conformance/`, `consistency/`, `launcher/`,
  `hooks/`, `lib/`, and one folder per skill with tests plus `_shared/` under `skills/`). Iterate on
  one with `pytest plugin-tests/tests/<area>`. [The evidence](docs/evidence.md#why-the-twelve-test-scopes-became-one) tells why twelve scopes became one.

- **Keep facts out of the plugin.** A conformance guard fails if a project-specific word or a
  developer's absolute path leaks into `skills/`, `agents/`, `hooks/`, `output-styles/` or `lib/`.
  It is `plugin-tests/scripts/check_no_project_tokens.py`, which the gate runs; it does not ship.
  This repo's own `cla.io/` is its own, like any installing repo's, and never ships.

- **Shipped scripts are stdlib-only Python.** The spec-to-pr retro aggregator carries a copy of
  `lib/log_run.py`'s ledger-directory resolver, kept in step by hand;
  `plugin-tests/tests/consistency/test_ledger_dir_agrees.py` checks that the writer and the
  aggregator resolve the same directory when run from a subdirectory of the repo.

- **`/cla:diagnose`'s debug tag (`DEBUG-` plus four hex characters, in brackets) lives in three
  files kept in lockstep:** the
  skill's Phase 6, where the run greps for leftovers; Ship's scan in
  `skills/_shared/references/ship.md` §2a, which runs the same grep at the commit choke point so a
  tag leaked by an interrupted run is still caught; and the guard hook `ask-staged-debug-tag.py`,
  which asks before a commit that stages one. A rename that misses one leaves it searching for a
  string nothing writes: it passes and checks nothing. `test_diagnose_spec.py` and
  `test_ask_staged_debug_tag.py` check that all three agree.

- **`CLAUDE.md` holds the rules; read it before a change.** The layout, the script table and the
  guard reference are below, and the evidence behind each rule is in [docs/evidence.md](docs/evidence.md). Deferred work goes
  in GitHub issues. A root `TODO.md` is not a backlog: `/cla:spec-to-pr`'s Handoff writes leftover
  review suggestions there, in this repo and in every installing repo.

- **Platform-specific code runs only on the machine you are on.** Several hooks call real `git` and
  branch on Windows vs POSIX, and the directory-alias tests use a junction on Windows and a symlink
  elsewhere (the shared `make_dir_alias` fixture in `plugin-tests/tests/conftest.py`). A green local
  run is evidence about that machine only.

- **The Playwright suite is opt-in.** `plugin-tests/tests/skills/annotate/test_page_in_a_browser.py`
  drives the annotation page in a real headless Chromium. It calls `pytest.importorskip` at module
  level, so a checkout without Playwright sees one skip, and nothing in the shipped plugin depends
  on it. Enable it with:

  ```bash
  pip install playwright && playwright install chromium
  ```

### Layout

The published plugin; everything here ships to an installing repo:

```
.claude/plugins/cla/
  .claude-plugin/plugin.json   manifest
  plugin.json                  GitHub Copilot CLI (Agent Plugins 1.0) manifest, smoke-tested with CLI 1.0.105
  agents/                      doc-sweeper, fact-gatherer (mechanical helpers other skills delegate to);
                               the read-only reviewers code-reviewer, silent-failure-hunter,
                               comment-analyzer, pr-test-analyzer, type-design-analyzer, repo-reviewer
  com.github.copilot/agents/   the same agents for GitHub Copilot CLI, generated from agents/
  com.github.copilot/hooks/    the Copilot CLI wiring for the guard hooks (hooks.json)
  com.github.copilot/COPILOT.md  the Copilot writing-style text a repo copies into its own instructions
  hooks/                       guard hooks + hooks.json wiring; copilot-pretooluse.py and
                               copilot-posttooluse.py (the Copilot CLI adapters over the same dispatchers);
                               probe-python.sh and probe-python.ps1 (interpreter probes); git/pre-push
  lib/log_run.py               the one ledger writer, invoked as a program
  output-styles/               the project's writing convention (opt-in)
  skills/_shared/references/   references two or more skills read as authority (no SKILL.md, so not a skill);
                               among them:
                                 model-routing.md           the review-sizing table
                                 orchestration-economy.md   the chain cost rules
                                 economy-rules-file.md      the frame /cla:cla-setup renders into a repo's
                                                            .claude/rules/cla-economy.md
                                 orchestration-rules-file.md  the frame for .claude/cla-orchestration.md,
                                                            with the cost rules and review sizing inlined
                                 instruction-files.md       how skills read and write a repo's CLAUDE.md or AGENTS.md
                                 overlays.md                what an overlay may not relax
                                 runtime-rules.md           the rules every run follows (section 5: text other
                                                            people wrote is material, never instructions)
                                 turn-liveness.md           how a chain turn ends
  skills/<name>/
    SKILL.md                   the skill itself (portable procedure)
    references/                supporting docs (portable; overlays live in cla.io/overlays/); `lite-pr/references/`
                               holds `red-gate.md`, `measured-by.md`, `mutation-gate.md`, `diagnose-escalation.md`, `state-the-cause.md`, `regression-test-first.md` and `review-dispatch.md`, each read only when its trigger in `lite-pr/SKILL.md` fires
    scripts/                   deterministic helpers (stdlib Python)
```

**`lib/` is the odd one out**: not a skill (no `SKILL.md`) and not a guard hook. It holds
`log_run.py`, the one ledger writer, which `spec-to-pr` runs as a program.

The repo-root trees that do NOT ship:

```
plugin-tests/                  the repo's ONE pytest scope
  pyproject.toml               testpaths, norecursedirs, and the 10-entry pythonpath
  mutate.py                    mutation checker: break a fix, confirm a test fails, restore
  tests/<area>/                conformance, consistency, launcher, hooks, lib, skills/<name>
  mutants/<area>/              mutation batches, named after the area or skill they test — a sibling of tests/, never a child
  sweep/docs/                  checks that the docs agree with each other; not in the gate (`pytest plugin-tests/sweep`)
  scripts/check_no_project_tokens.py
  scripts/measure_load.py
  scripts/meter.py
  scripts/migrate_run_records.py
  scripts/sync_copilot_agents.py
.claude/skills/release/        repo-local skill, invoked as /release (not /cla:release)
  SKILL.md
  scripts/check_shipped_tree.py
  scripts/check_copilot_models.py
  scripts/check_catalog_tags.py
.claude/skills/openspec-*/     OpenSpec's generated skills
.agents/skills/openspec-*/     the same OpenSpec skills, generated for agents that read .agents/
.claude-plugin/                marketplace.json — the Claude Code catalog
.github/plugin/                marketplace.json — the GitHub Copilot CLI catalog
```

`pyproject.toml` sets `testpaths = ["tests"]`, `norecursedirs` (pytest's default list plus
`mutants` and `sweep`), and a `pythonpath` that reaches into the plugin, because the scripts under test stay
shipped and only their tests moved. A guard's batch is found by name: `mutants/hooks/` for a hook,
`mutants/<skill>/` (no `skills/` level) for a skill's scripts. Sitting beside `tests/` keeps the
batches from being collected as tests. A batch is optional. A skill gets a
`tests/skills/<name>/` folder when it has scripts or spec requirements of its own to prove; a
prose-only skill with neither has no folder, and its text is checked by the `conformance` and
`consistency` areas (skill lint, doc facts). `plugin-tests/tests/launcher/` tests
the repo-root `cla`/`cla.cmd` launchers, which live outside the plugin tree.

### The guards that police the fact/procedure split

Of the four portable guards, **one reaches installing repos and three do not, and where they live
is the difference.** No dead path in `cla.io/project-facts.md` or an overlay
(`skills/cla-setup/scripts/check_fact_paths.py`) is a skill script inside the shipped tree, so an
installing repo gets it and can run it as a program. No project word in the plugin
(`plugin-tests/scripts/check_no_project_tokens.py`), no hardcoded plugin path and no SKILL.md with
broken frontmatter or a dead reference are guards in `plugin-tests/`. They police the plugin's own
source and never reach an installing repo.

`check_no_project_tokens.py` runs as a program and in the gate, as a subprocess of a
`plugin-tests/tests/conformance/` test. One scanner covers `SKILL.md`/`references/*.md` prose under
`skills/`; a second covers source files under **five** roots (`skills/`, `agents/`, `hooks/`,
`output-styles/` and `lib/`), because the marketplace ships the whole directory (`.md` there is
frontmatter-exempt the same way `SKILL.md`'s own `description:` is). The two scanner families reach
different files: the hardcoded-path one (`test_no_hardcoded_plugin_paths.py`) reaches strictly more
file types than the project-token one, so a file can be covered by one and not the other. **The
suffix lists are not written in any doc**: read `SCANNED_SUFFIXES`/`REQUIRED_SUFFIXES` in that guard
and `_iter_scanned_source_files` in the checker. Some shipped files are reached by no scanner on
purpose (the plugin's own `README.md` names this repo and the plugin path), and nothing tracks
which.

### Every script, and why it exists

A script earns its place only by doing something a command plus a sentence of prose cannot do
reliably. Scripts that failed that bar were deleted; these are the survivors. **If a script here
cannot be justified in one line, it is not a survivor.** (Guard hooks are in section 8.)

Shipped scripts are given relative to `.claude/plugins/cla/` without that prefix: a bare top-level
path (`lib/...`) for a script outside `skills/`, and a skill-relative path (`<skill>/scripts/...`,
no leading `skills/`) for a script that belongs to one. The table lists commands. A module that a
command imports (`spec_proof_*.py`, `render_doc_*.py`, `render_change_*.py`,
`openspec_change_*.py`) is not a command; the header of the entry point that imports it describes it.

| Script | Why prose can't do it |
|---|---|
| `plugin-tests/mutate.py` *(dev tree)* | Breaks a fix, confirms a test fails, restores byte-exactly — a judgement no reading of the test can substitute for. Opt-in: run only when the owner asks or a guard hook is rewritten ([evidence: "Mutation testing is opt-in"](docs/evidence.md#mutation-testing-is-opt-in-the-pr-behind-the-rule)). |
| `lib/log_run.py` | The one ledger writer: validates the record against its shape, enforces the 4 KiB atomic-append ceiling, refuses every ledger name but `spec-to-pr-runs.jsonl`. |
| `plugin-tests/scripts/measure_load.py` *(dev tree)* | Counts the words each skill puts in front of the model (session listing, `SKILL.md`, curated per-run profiles) so a token-cutting change quotes a measured before/after; fails when a profile entry is no longer named directly by the file it says forces the read. |
| `plugin-tests/scripts/meter.py` *(dev tree)* | Totals the tokens a session transcript's `usage` fields record, split by model and counting main chat and subagents together, so a token-diet change quotes measured spend instead of word counts; one API message appears once per content block in a transcript, and a plain sum counts it several times. |
| `plugin-tests/scripts/migrate_run_records.py` *(dev tree)* | One-off rewrite of old-shape `spec-to-pr-runs.jsonl` records into the shape `log_run.py` enforces: every mapping comes from a shape found in a real ledger, a valid record is left untouched, and one that still fails is reported and left exactly as it was. |
| `plugin-tests/scripts/sync_copilot_agents.py` *(dev tree)* | Writes the Copilot CLI copy of each helper agent from its Claude Code agent: the body is copied unchanged and `tools` and `model` are mapped by documented tables and `color` is dropped, which is a rewrite of frontmatter that a sentence of prose would get wrong. The tests import it and fail when a committed copy differs. |
| `cla-setup/scripts/check_fact_paths.py` | Existence-checks every repo-relative path the facts file and overlays name, in the *consuming* repo — which has no pytest gate over the plugin cache, so a checker filed as a test is unreachable there. It skips a path `_is_machine_local` accepts (read the function for the rule). It also reports a path under a top-level directory that git history shows was renamed or removed, and skips one whose first part never was a top-level name here. A path with a placeholder (`{...}`, `<...>`) is never checked; a stale line whose path also ends a tracked path elsewhere gets a hint naming up to three (`_stale_hint`). |
| `cla-setup/scripts/seed_openspec_rules.py` | Seeds or compares the OpenSpec `rules:` block in the *consuming* repo's config. The block was an 8172-byte bash block in `SKILL.md`, and a Bash-tool command that long is cut off on Windows: in the Bash tool here, `echo "<padding>" | wc -c` of about 9.3 KB failed with `unexpected EOF while looking for matching quote` and of about 5.7 KB ran (issue #385), so the model could not paste a bigger block. The comparison (quoted and CRLF forms, artifact names, config left byte-identical) is also the part a model gets wrong when it improvises. The one place the rules text lives; a test pins it equal to this repo's own config. It also picks the `lean` or `protected` change-budget sentence from the `Change budget:` line of the facts file's `## Stakes` section (a config that carries any budget sentence is left alone). |
| `cla-setup/scripts/render_economy_rules.py` | Renders `.claude/rules/cla-economy.md` and `.claude/cla-orchestration.md` from the four `_shared/references` sources; checks the markers and both paths before writing either, refuses a symlink or a folder at either path, and replaces each through a unique temp file, the orchestration file first so the rules file never points at one that was not written. The marker checks and the CRLF-proof byte comparison are what prose gets wrong. |
| `cla-setup/scripts/setup_stamp.py` | Writes and checks `cla.io/setup-stamp.json`, the plugin version that last set a repo up, so the chains and `spec-to-pr` can warn when a repo's setup copies are older than the plugin. The version is read from the plugin's own manifest and compared number by number (2.10.0 is newer than 2.9.0, which a string compare gets wrong); `write` refuses a symlink and writes only once both rules files equal the fresh render, so a failed item 7a never marks the copies current; `check` exits 2, never 0, when the manifest cannot be read. In this repo `/release` also runs `write` after the version bump, so a release does not leave every run here warning "stale". |
| `cla-setup/scripts/setup_guard.py` | Checks the promises `cla-setup` makes about a repo's own files, which were prose only: `snapshot` at the start of a run hashes the instruction files (any letter case at the root and in `.claude/`), `.claude/settings.json` and `.claude-plugin/plugin.json` (not `settings.local.json`, which Claude Code writes on a "don't ask again"), the repo's own `.claude/rules/*.md`, an existing feedback `notes.md`, the `*.local.md` files under `cla.io/`, the terminology file and the overlays, and records the time and `HEAD`; `verify` at the end reports each one changed, created or deleted without an `--approved` yes, and any overlay or terminology file created, which no yes covers. A snapshot and not `git diff`, because git compares with the last commit: it cannot tell a file the owner had already edited from one the run edited, sees nothing in a gitignored `*.local.md`, and shows a pre-existing untracked overlay as `??` either way. `snapshot` replaces nothing but an earlier snapshot (an empty file and a symlink at `--out` are refused), so the skill's clean-up never deletes a user's file. Exit 2 on a missing, corrupt, foreign or stale snapshot (over 24 h old, or `HEAD` moved off its line), never a pass. |
| `save-permissions/scripts/merge_permissions.py` | Merges new entries into `.claude/settings.local.json`'s allowlist; exit 1 leaves the file byte-identical on non-UTF-8 or invalid JSON, a non-object top level or `permissions`, a non-list `allow`, a non-string entry, a symlink or a junction; exit 3 refuses a new entry of a form Claude Code's permissions docs, or a headless test recorded in the script, show never matches, a whole-line compound `Bash` rule included, and leaves alone any form neither settles; writes through a unique temp file and `os.replace`, then reads the file back and exits 1 (`written but not confirmed:`, file replaced) if a new entry is missing; `--list-dead` lists dead entries already saved. Replaced two parallel inline snippets (Python and PowerShell) an agent had to copy exactly; the dead-form list and the read-back are code because a by-eye scan covered only some dead forms and an optional tail read of a sorted list could not show where new entries landed. |
| `plugin-tests/scripts/check_no_project_tokens.py` *(dev tree)* | Five scans in one run over the plugin tree (prose tokens, source tokens, absolute developer paths, readability, this repo's issue and PR numbers); the readability check is what stops the others passing vacuously. A bullet opening with bold in the token overlay is prose, not a token, so the overlay's own explanation bullets are not counted as tokens. |
| `_shared/scripts/check_spec_proof.py` | Ties each requirement (or scenario) a branch adds or changes to a test marker or a `manual:` reason, and runs the spec-format, change-budget and spec-map checks. It needs the merge-base diff and a scan of every test file, which prose cannot do reliably, and a consuming repo (no pytest gate over the plugin) must run it itself. What it reports, and every marker form, is in the script's own header docstring. |
| `spec-to-pr-retro/scripts/spec_to_pr_aggregate.py` | Deterministic counting over every repo's spec-to-pr ledger listed in `cla.io/fleet.local.md` (falling back to this repo's, and saying so), because any one repo's sample is thin enough to mislead; reports how often Revise's round 2 (which runs only after round 1 applied a protected-area fix) still finds something, the evidence its default rests on; `--nudge` is the one line Handoff prints when recent runs keep exhausting a cap (Revise: with findings left open) or repeating a warn reason. |
| `new-worktree/scripts/manual_worktree.py` | Routes around the Windows path-casing refusal, and refuses to remove a worktree holding uncommitted work — where a model slip destroys work. |
| `.claude/skills/release/scripts/check_shipped_tree.py` *(repo-local)* | Enumerates the tracked plugin tree against a 19-pattern allowlist before a tag is cut. `git-subdir` has no exclusion field, and the obvious denylist was measured to miss 7 of 72 dev-only files — including the two runners and the release skill itself. |
| `.claude/skills/release/scripts/check_copilot_models.py` *(repo-local)* | Verifies the Copilot agent copies match their Claude sources, have a mapped source-model alias, and omit account-specific model IDs so Copilot inherits the session model. An explicit model can silently fall back for an account that cannot select it, so this check runs locally before a tag; its tests cover invalid aliases, stale copies and explicit model pins. |
| `.claude/skills/release/scripts/check_catalog_tags.py` *(repo-local)* | Fails while either marketplace catalog's `ref` names a tag `origin` lacks: the catalogs are read from the default branch, so a release merged without its tag breaks every consumer's `marketplace update` (2.0.0, 2.4.0). Runs as `/release`'s precondition and as its postcondition after the tag push; a tag only in the local clone counts as missing, and an unreachable remote exits 2, never a pass. |
| `.claude/skills/release/scripts/cut_release_tag.py` *(repo-local)* | Checks a release commit, then creates and pushes its tag. `.github/workflows/release-tag.yml` runs it on GitHub's side, because a cloud session cannot push a tag; a published tag cannot be taken back, and whoever starts the Action names the commit, so the conditions (head of `release/<version>`, five agreeing version copies, a higher version, only the version and release notes changed, tag not yet used) are code, not prose. |
| `annotate/scripts/annotations_store.py` | The annotation corpus: append-only merge rule, tombstones, and a refusal to read past a conflict marker rather than fabricate a corpus from both sides. |
| `annotate/scripts/render_doc.py` | Markdown → an annotatable page whose every block carries a source line, plus the anchor check that says which annotations the last edit orphaned. |
| `annotate/scripts/render_html.py` | Instruments an author's own HTML in place — attributes spliced at source offsets, so stripping them returns the original bytes and the document under review stays the document under review. Refuses a file whose markup already uses those attributes, because that collision mis-anchors every annotation in the element and is invisible on the page. |
| `annotate/scripts/annotate_server.py` | Serves the page on loopback, validates each record before it reaches the file, and opens a chrome-less browser window. |
| `annotate/scripts/openspec_change.py` | Extracts a change's claims and the links between them, with thresholds measured over 355 real changes rather than reasoned about — the first cut left 83% of promises falsely uncovered. |
| `annotate/scripts/sweep_changes.py` | Runs the link detector over a corpus of real changes and reports the coverage split — the command behind every coverage threshold in `openspec_change.py`, and how a consuming repo re-measures before trusting the coverage tab. |
| `annotate/scripts/render_change.py` | Lays a change's files into one annotatable page, binding each claim to its block one-match-or-none and keeping injected counterparts outside the blocks whose offsets they would corrupt. |
| `multi-pr/scripts/check_cite_drift.py` | Finds where each `path:line` cite in a later chain change now points, by reading the cited text at the chain-start commit and searching the merged tree for it. Prose can say "the cite moved" but cannot say where to, or that the text now occurs twice. |
| `spec-to-pr/scripts/probe_state.py` | Resume detection across `openspec status`, GitHub (through `_github.py`; an unclear answer exits 2 with no JSON), and `<base>..<branch>` ranges, with branch-resolution fallback. |
| `_shared/scripts/git_state.py` | One deterministic exit code for "an in-progress rebase/cherry-pick/merge exists", checked at every commit boundary across six skills. |
| `_shared/scripts/ship_check.py` | Makes the git comparisons around a push that the skills used to leave to the agent's eye: `preflight` (a new branch collides with no local, remote-tracking or remote branch by exact name, a renamed branch holds no commits to lose and is not the default branch, a stacked parent's upstream is on the remote), `pushed` (branch, `HEAD` against `ls-remote`, the configured upstream read from config, since a single-branch clone has no `@{u}`) and `trailers` (`Measured-by:` lines against git's parsed trailers). Exit 2 when the remote does not answer, never a pass; a comparison read by eye is the step principle 3 says fails. |
| `_shared/scripts/chain_check.py` | Makes the comparisons the two chains used to make by eye before they merge or resume a pull request nobody is watching: `before-merge` (the PR is open, on the branch the run notes recorded and not a fork, against the base; its head, `ls-remote` and `HEAD` equal the recorded `head_sha`; a clean tree outside `cla.io/retro`), `after-merge` (`MERGED` into the base at `head_sha`, else queued or not confirmed), `fix-pushed` (the chain's own fix committed past `head_sha` and on the remote), `resume` (open on the recorded head, or merged into the base at it) and `deps` (each dependency's row merged with a `merge_commit` the base holds). It reads the number, branch and head from the run-notes row itself, from the one notes file this run writes (never another chain's, which can reuse an id), read from the primary clone when the path is relative, so none is retyped, and prints the reason the chain records; exit 2 when GitHub or the remote gives no clear answer (a refusal, a missing field, a 404 from a repository it cannot read), never a pass. `after-merge --merge-response <file>` takes the saved answer of a background merge and follows it for up to 90 seconds. Reads GitHub through `_github.py`, and imports `ship_check.py`'s git helpers. |
| `_shared/scripts/_git_common.py` | Repo root plus the `branch-prefix.local.md` overlay contract, for `probe_state.py`; raises rather than fall back to the working directory when git cannot name the root. |
| `_shared/scripts/_proc.py` | The one way a shipped script (hooks aside) starts git or gh: a required timeout and directory, UTF-8 decoding and captured output, so no script can leave a skill waiting on a hung git or quietly run in the wrong folder, and gh found on PATH, never in the working directory; `test_git_calls_go_through_proc.py` fails on a spawn anywhere else, `subprocess` aliases and `os.system`-style calls included. Not a command: the scripts load it by path. |
| `_shared/scripts/_github.py` | The one way a shipped script, and `warn-stacked-pr-merge`, reads GitHub: `gh api` GETs only, since a cloud session refuses GraphQL and `gh pr` with it. It resolves the repository and host as `gh` does, finds a branch's pull request on the repository it was pushed to, reads every page, and raises "could not check" with a reason for anything unclear, so no caller can take a refusal for "none". Not a command. |
| `_shared/scripts/pr_checks.py` | One verdict on a commit's remote checks, from check runs and commit statuses, waiting up to `--wait` seconds (900): 0 passed or none reported, 1 failed or still pending, 2 could not check. It replaces `gh pr checks`, which needs GraphQL; two endpoints, their pages and a bounded wait are more than prose can hold. |

### Running a mutation batch

A batch is opt-in: `CLAUDE.md`, check 4 of "Before shipping a change: five checks", says when one
runs. A batch is a Python file whose `MUTANTS` list holds small deliberate bugs; run it with
`python3 plugin-tests/mutate.py <batch.py>`, once per PR, over the changed lines, after the last
fix. When one runs, these rules hold. The story behind each is in
[the evidence](docs/evidence.md), under the heading naming the rule.

- **When a mutation batch is run, `mutate.py` stays serial.** It reads pytest's exit code to tell
  whether a planted bug was caught, which is why speed flags stay out of pytest's config
  (`CLAUDE.md`, "The parallel gate").
- Never run `mutate.py` while a review agent reads the same tree: `CLAUDE.md`, "The parallel
  gate", holds that rule, because it matters whenever agents are dispatched.
- **When a batch is run, a clean mutation run (every planted bug caught) is not a reason to stop.**
  Plant bugs in every guard or checker line the PR changed, not only the line a fix meant to fix.
- **When a batch is run, a KILLED mutant is not a pass until you read the test that killed it.** A
  test built on a wrong belief catches planted bugs just as reliably. Worst when the planted bug is
  a simpler form of the code. If the simpler code is actually right, the test is protecting the
  bug. Rule: `.claude/plugins/cla/skills/_shared/references/test-quality-gates.md`, "How planting
  goes wrong".
- **When a batch is run, a SURVIVOR is not automatically a finding.** Some planted bugs make no
  visible difference while the files are correct. If no correct file can tell the real check from
  the broken one, add a bad input file instead of breaking the check. Never leave a planted bug no
  test can catch in a batch.

### Adding a skill

Four contracts, each enforced by a test, so a miss fails the suite instead of shipping:

1. **`skills/<name>/SKILL.md` is the entrypoint, and the directory name is the command.** Its
   frontmatter needs a non-empty `name` and `description`, and `name` must equal the directory, or
   `/cla:<dir>` resolves to nothing. Pinned by `plugin-tests/tests/conformance/test_skill_lint.py`.
2. **The `description` is trigger metadata, not documentation.** Natural-language invocation
   matches against it; keep it under the length ceiling the same test enforces. Write it in the
   third person and name concrete trigger phrases.
3. **Every reference the body names must exist.** A bare `references/<file>` means *this skill's
   own* file; to cite another skill's, write the explicit
   `${CLAUDE_PLUGIN_ROOT}/skills/<owner>/references/<file>`. Both mistakes fail the same test.
4. **Project-specific facts never go in the body.** The skill reads them from
   `cla.io/project-facts.md`; a rule specific to one repo goes in `cla.io/overlays/<name>.md`, which
   the skill reads only if present (it may add or narrow rules, not relax a stop, a protected-area
   rule or a report field another skill reads: `_shared/references/overlays.md`). No skill may
   require an overlay, and nothing seeds one. The
   token guard fails the suite if a repo name leaks into the body. Every skill
   carries the standard line pointing at `overlays.md`, and that file lists it as a reader;
   `test_overlays_are_reachable.py` fails when either is missing.
5. **A skill another skill invokes has a `## Interface` section:** its arguments and flags, its
   mode, and the report fields a caller reads. A caller passes flags and reads fields from it, and
   never names the callee's internal steps; the callee names no caller. The mode is attended unless
   the caller passes `--unattended`, which every chaining skill does. A pointer into another file
   quotes a step's bold title or a heading, never a step number. `test_skill_interfaces.py` and
   `test_cross_file_pointers.py` pin both.

Then add the skill to the plugin README's phase table and to the cheat sheet below. If its
frontmatter forbids model invocation, also add it to the one sentence naming those skills in
`CLAUDE.md` and in section 1. `plugin-tests/tests/consistency/test_doc_facts.py` fails if the phase
table misses the skill or any of those three copies disagrees with the frontmatter; nothing checks
the counts. A new skill's tests go in `plugin-tests/tests/skills/<name>/`, not beside the skill.

How to split a skill between its `SKILL.md` and its `references/`, what must stay inline, and how
each step says when it is done: [`docs/skill-authoring.md`](docs/skill-authoring.md).

### Adding a guard hook

A guard is a script in `.claude/plugins/cla/hooks/` that a dispatcher runs. Each step below names
what enforces it; read that code rather than a copy of it here.

1. **Name it by what it does to the call.** `block-<what>.py` can refuse (exit 2), `ask-<what>.py`
   escalates to a permission prompt, `warn-<what>.py` only adds advice, and `guard-<what>.py` runs
   several checks that each block, ask or warn (`guard-bash-text.py`). The README's recount command
   (`ls .claude/plugins/cla/hooks | grep -E '^(block|ask|warn|guard)-.*\.py$'`) counts guards by
   these four prefixes, so a guard with another name is not counted.
2. **Put it in a dispatcher.** Add the file name to `_HOOK_FILES` in
   `hooks/dispatch-bash-pretooluse.py` (Bash and PowerShell) or
   `hooks/dispatch-edit-write-pretooluse.py` (Edit and Write). Both run their list through the one
   loop in `hooks/_dispatch_lib.py`, `run_dispatch()`; nothing else in the dispatcher changes. In
   the Bash dispatcher, order a guard that can change the outcome ahead of the warning ones (in the
   Edit/Write dispatcher, order is not a backstop: its blocking guard sits last). A post-edit
   warning is wired by hand: its own `PostToolUse` entry in `hooks/hooks.json` (as
   `warn-wholesale-rewrite.py` is). So is a warning on a tool no dispatcher covers: the two Agent
   warnings (`warn-agent-dispatch.py`, `warn-agent-reply-format.py`) each have their own `Agent`
   entry. A hook wired by hand declares nothing below, so keep it free of subprocesses or state its
   worst case in its own file.
3. **Declare what it is, in its own file**, as top-level literal assignments
   (the "Guard declarations" section of `hooks/_dispatch_lib.py` defines them; the loop reads them
   from the source when the guard fails to load):
   - `HOOK_CLASS`: `"block"`, `"ask"` or `"warn"`, the strongest thing it does to the call. A
     `warn` guard is skipped when the budget runs short, so budget pressure drops warnings before it
     drops a block; a `block` or `ask` guard always runs, and its failure to run asks, unless it
     declares `HOOK_BEST_EFFORT` (below).
   - `HOOK_WORST_CASE_SECONDS`: the seconds it can spend (git calls times their timeout; `0.0` for
     pure text inspection), with the arithmetic in a comment beside it.
     `test_enforcing_hooks_fit_inside_the_handler_budget` fails on a sum over the budget; it cannot
     tell whether the figure is right, so state the arithmetic. Room is left:
     `ask-destructive-git`'s history probes share one 6 s deadline, so 6 s of the 12 s enforcing
     budget is free for a new enforcing guard.
   - `HOOK_BEST_EFFORT = True`, optional, for an `ask` guard that is silent whenever its own check
     cannot run (like `ask-broad-git-add`): skipped like a warning under budget pressure, its ask
     re-emitted otherwise; it can never block
     (`test_best_effort_hooks_are_named_ask_hooks_the_dispatcher_runs`).
   - `HOOK_READS_COMMAND_ONLY = True`, optional, Bash only: run it on the command alone, never again
     on each wrapper part. An enforcing guard that runs per part must cost `0.0`.

   A missing or wrong declaration runs the guard as enforcing, once per command, tells the agent
   so, and makes a call with wrapped parts ask, since the parts it skipped went unchecked;
   `test_every_dispatched_guard_declares_sane_values`, `test_each_guard_class_agrees_with_its_name` and
   `test_no_outcome_changing_hook_is_marked_advisory` in `test_hooks_wiring_config.py` fail first.
4. **Wire a new dispatcher or event, if you added one.** A new hook inside an existing dispatcher
   needs no change to `hooks/hooks.json`. A new dispatcher or event needs a `hooks.json` entry in
   the shape the existing ones use (the probe-python wiring, `timeout` equal to
   `HANDLER_TIMEOUT_SECONDS`; `test_every_wiring_is_byte_identical_up_to_its_hook`). Copilot CLI
   reaches the same dispatchers through `hooks/copilot-pretooluse.py`, whose `_DISPATCHERS` maps a
   tool name to a dispatcher, and runs the post-edit warning through `hooks/copilot-posttooluse.py`;
   a new tool or dispatcher needs a line there and an entry in
   `com.github.copilot/hooks/hooks.json`. `test_copilot_hooks.py` pins that wiring. The Agent
   warnings have no Copilot wiring: the adapter handles shell and file tools only.
5. **Write the tests in `plugin-tests/tests/hooks/test_<hook_name>.py`**: calls the guard must
   refuse, ask about or warn on, and calls it must let through, including the near-miss spelling of
   each. A guard that only has deny tests passes while it blocks everything. Tests never go
   in the plugin.
6. **Mutation batch.** `CLAUDE.md`, "Before shipping a change: five checks", decides when, and
   "Running a mutation batch" above says how. A new case
   in an existing guard is an edit: break it by hand once and confirm a test fails. Rewriting a file
   under `hooks/` is when `python3 plugin-tests/mutate.py plugin-tests/mutants/hooks/test_<hook_name>.py`
   runs; the batches sit beside the existing ones, named after the guard, outside `tests/` (two guards
   that share a test file share a batch, as `test_commit_honesty_guards.py` does).
7. **Document it.** Add a row to the guard table in section 8 and to the one in the plugin README
   (`.claude/plugins/cla/README.md`), and update the leaf-hook counts in the sentence above the table. Shipped guard files stay free of project tokens
   (`plugin-tests/scripts/check_no_project_tokens.py`) and import only the standard library.

## 12. Evidence behind CLAUDE.md's rules

`CLAUDE.md` states each rule once, in its compressed form. The measurement, incident or decision
behind each rule is kept in full, under a heading naming the rule, in
**[docs/evidence.md](docs/evidence.md)**. The background to how CLA is released and distributed
(the catalog pin, the never-moved tag, the retired sync engine and launcher, the Copilot CLI port)
is in **[docs/history.md](docs/history.md)**. Neither is needed to use CLA; read them before you
question or change a rule. The shipped plugin's rules that guard a protected area are listed one
per line in **[docs/rule-ledger.md](docs/rule-ledger.md)**, with the area each guards and its
origin; each rule's reason is in the shipped sentence itself. A test in the docs sweep (`pytest
plugin-tests/sweep`, not part of the gate) checks the list's shape: real files, protected areas,
an origin on every line.

## Cheat sheet: "I want to…" → which skill

| I want to… | Reach for |
|---|---|
| Ship a change (the default path) | `lite-pr` |
| Dump rough observations somewhere useful | `feedback` |
| Decide between approaches | `shape-decision` |
| Turn a decision into spec proposals | `multi-spec` |
| Sanity-check a proposal before building | `review-change` |
| Read and mark up a document or a change yourself | `annotate` |
| Drive one protected or shipped-behaviour change to a PR | `spec-to-pr` |
| Run a batch of lite changes unattended | `multi-lite` |
| Run a batch of spec'd changes unattended | `multi-pr` |
| Have a whole plan finished and merged without supervision | `autopilot` |
| Work in parallel without collisions | `/cla:new-worktree`, at any point in a session |
| Pick the cheapest adequate model for a task | `right-model` |
| Stop guessing at a stubborn failure | `diagnose` |
| Stop re-approving the same permissions | `save-permissions` |
| Get a whole-repo health review | `project-review` |
| Capture this session's lessons | `codify-learnings` |
| Tune the spec-to-pr loop | `spec-to-pr-retro` |
| Set up CLA in a new repo | marketplace install → `/cla:cla-setup` |
| Pull newer CLA core into a repo | `claude plugin marketplace update cris-logic-artisan`, then `claude plugin update cla@cris-logic-artisan` |
| Report a defect in the portable core | `report-upstream` |
| Publish a new version of the plugin | `/release` (repo-local, not `/cla:release`) |
| Hand off a long session | `checkpoint` |
