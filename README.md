# CLA — Cris Logic Artisan

**A Claude Code plugin that takes a change from idea to a reviewed pull request, with guardrails
on, and learns from each run.**

CLA holds no product code. It is the *process* layer: skills (packaged steps you run with a slash
command) that run the workflow, guard hooks (checks that run before a tool call and block, ask
about or warn on a risky command), and helper agents (small agents that do the mechanical
checking, such as that docs and code references still point at real files). You install it into a
repo; the repo keeps its own facts.

```
/cla:lite-pr Rename the `retry_count` config key to `max_retries`, keeping a fallback for the old name
```

That one line plans the change, implements it on a branch, keeps docs and tests in step, runs the
tests, opens the PR, then reviews it and fixes what the review found. It never merges.

**See a real run:** [PR #365](https://github.com/crisradu75/logic-artisan/pull/365), where
`spec-to-pr` (the full path, for a bigger change) added a checker that ties each requirement to a test. Its body records
the risk level (how much review the change needs), two review rounds that found 12 issues, each fix
broken by hand to prove a test catches it, and, plainly, the one check that was not run to
completion.

## Words you'll meet

- **`lite-pr` and `spec-to-pr`**: the two ways to take a change to a PR. `lite-pr` is the default;
  `spec-to-pr` is the full path, built on OpenSpec (a spec-writing tool CLA works with: each non-trivial change is written up as a small spec before it is built), for a change in a
  protected area.
- **Protected area**: a part of the work where a mistake costs too much to leave to chance, such as
  money, personal data, the user's own files or anything shipped to other repos. A review finding
  that touches one always blocks the merge.
- **Stakes**: the section of your repo's `cla.io/project-facts.md` (`cla.io/` is the folder in your repo where CLA keeps its per-repo files: facts, decisions, notes) that says who uses it, what a bug
  costs, which areas are protected and the change budget (how much spec detail and review a change
  gets).
- **`project-facts`**: your repo's own file of commands, paths, ports and Stakes. It lives in
  `cla.io/`, the folder where CLA keeps your repo's state, never in the plugin. You read and
  confirm what `/cla:cla-setup` proposes; you do not write it by hand.
- **Overlay**: an optional `cla.io/overlays/<skill>.md` with a rule for one skill in your repo
  only. It can add or narrow rules, not relax a stop (a point where a skill pauses or halts on purpose,
  such as a failing test).

The [developer guide's glossary](DEVELOPER-GUIDE.md#words-used-in-this-guide) lists every term and
where it is specified.

## Why CLA

- **Right-sized process.** A small change goes straight to `lite-pr`. A big one goes through an
  OpenSpec proposal (a written spec of the change), a pre-build review and `spec-to-pr`. Batches of either run unattended.
- **Review built in.** Every PR gets an automated review pass, sized by the risk the change
  declares.
- **Guardrails always on.** Eighteen hooks block, ask about or warn on risky tool calls: a
  force-push or a rebase of pushed commits, an `rm -rf` through a symlink, a broad `git add`, a
  secret in a checkpoint, a commit that claims a check nobody ran, a file rewritten shorter. They
  catch mistakes and sandbox nothing. For pushes to the default branch and release tags, the
  server-side boundary is a GitHub ruleset the repo owner has to set; the git `pre-push` hook is a
  local backstop you install.
- **Portable procedure, local facts.** The plugin carries only steps that work in any repo. Each
  repo's commands, paths and ports live in its own `cla.io/project-facts.md`.
- **It learns.** `codify-learnings` turns a session's failures into fixes, and `spec-to-pr-retro`
  tunes the `spec-to-pr` workflow from its log of past runs.

## The workflow at a glance

```
idea ─► feedback / shape-decision ─┬─► lite-pr ─────────────────────────────► PR   small change
                                   └─► multi-spec ─► review-change ─► spec-to-pr ─► PR   big change
        batches: multi-lite (small) · multi-pr (big changes)
        a whole plan, unattended to the end: autopilot
        after a session: codify-learnings · periodically: spec-to-pr-retro
```

In short: `multi-spec` writes specs for several changes, `review-change` checks one before it is built, `multi-lite` and `multi-pr` run batches, `autopilot` takes a whole plan to merged, `codify-learnings` turns a session's failures into fixes.

Every skill runs as `/cla:<name>`. The [developer guide](DEVELOPER-GUIDE.md) walks them one
step at a time; its [cheat sheet](DEVELOPER-GUIDE.md#cheat-sheet-i-want-to--which-skill) maps
"I want to…" to a skill.

## Engineering highlights

**20 skills · 18 guard hooks · 6,000 tests · 75 mutation batches (tests that check the tests) · 25 live OpenSpec specs ·
stdlib-only shipped Python**

Each decision below rests on a measurement, a recorded incident or an owner decision. Most are told
in full in [docs/evidence.md](docs/evidence.md) and [docs/history.md](docs/history.md):

- **A git hook, not a parser, guards `main`.** A Claude Code hook would have to parse each push
  command, and every spelling it missed was a hole. The `pre-push` hook reads the target branch git has
  already resolved, so no way of naming the target branch gets past it; it also refuses deleting
  or moving a tag the remote already has, so a published release tag stays put. `--no-verify`
  skips it, and the documented overrides `ALLOW_PUSH_TO_MAIN=1` and `ALLOW_TAG_REWRITE=1` each lift
  one refusal; a session is asked first. A `git push --mirror` deletion never reaches the hook
  ([DEVELOPER-GUIDE §8](DEVELOPER-GUIDE.md#8-the-guardrails-youll-meet)). The hook is client-side:
  it guards only a clone that installed it, so the GitHub web UI, the API or an unhooked clone can
  still delete or move a tag. The server-side guard is a GitHub tag ruleset that restricts updates
  and deletions of `cla--v*`; setting it is the owner's call
  ([DEVELOPER-GUIDE §8](DEVELOPER-GUIDE.md#8-the-guardrails-youll-meet) gives the settings).
- **An allowlist decides what ships.** The obvious denylist was measured to miss 7 of 72 dev-only
  files, including the release skill itself. An 18-pattern allowlist is checked before every tag
  ([the script](.claude/skills/release/scripts/check_shipped_tree.py) records the measurement).
- **A flaky parallel run was investigated, not retried.** Plain `pytest -n auto` failed 3 tests
  once and passed on the next run. The suspect shared state, a cache the tests wrote in the
  developer's own home directory, was found and removed; the write-up says plainly that the cause
  was never proven ([the story](docs/evidence.md#the-parallel-gate-measurements-and-the-cache-incident)).
- **Browser tests where string tests went blind.** 19 of 21 simulated regressions of the annotation
  page survived all 46 string-level tests, so a small opt-in Playwright suite covers layout
  ([why](docs/evidence.md#why-the-playwright-suite-earns-its-exception)).
- **Mutation testing kept where it pays.** On one PR, review found 16 issues and mutation runs 2 test
  gaps, and one killed mutant was defending a wrong behaviour. Mutation runs are now opt-in, kept
  for guard hooks ([the evidence](docs/evidence.md#mutation-testing-is-opt-in-the-pr-behind-the-rule)).
- **Features are deleted when the data says so.** A guard that kept work inside its git worktree (a separate checkout of the repo) recorded 0 blocks
  across 127 session transcripts and was removed, with the launcher that existed to dodge it.
- **No CI, by decision.** The local gate (the test run that must pass before a PR opens) is the gate, and its consequences are written down: a
  green run speaks only for the platform it ran on
  ([the decision](docs/evidence.md#no-ci-the-decision-behind-the-rule)).

<details>
<summary>Where the numbers come from (counted 2026-11-19 on <code>main</code> after #546 to #565 merged, with #561 and the codify-learnings fixes applied)</summary>

```bash
git ls-files .claude/plugins/cla/skills | cut -d/ -f5 | grep -v '^_' | sort -u | wc -l   # skills (tracked only)
ls .claude/plugins/cla/hooks | grep -E '^(block|ask|warn|guard)-.*\.py$' | wc -l    # guard hooks
pytest plugin-tests --collect-only -q | tail -1                            # tests
find plugin-tests/mutants -name '*.py' | wc -l                             # mutation batches
ls openspec/specs | wc -l                                                  # live specs
```

Stdlib-only: `plugin-tests/tests/conformance/test_shipped_imports_are_stdlib.py` checks every
import in the Python files under `.claude/plugins/cla/` against `sys.stdlib_module_names`. The
numbers move as the code does; re-run the commands rather than quoting them.

</details>

## Quick start (Claude Code)

0. **Prerequisites:** Claude Code, `git`, Python 3.8 or later on `PATH`, and the GitHub CLI
   `gh`, signed in (`gh auth status`). On Windows, Git Bash. Every guard hook runs on that
   Python: without it each hook prints "guard hooks are NOT running" and lets the call through.
1. **Install OpenSpec.** The spec path needs it, and `plugin-dev` is needed in some cases.
   `pr-review-toolkit` and `commit-commands` install with CLA. The list, with which skill needs
   which, is in
   [the plugin README](.claude/plugins/cla/README.md#install-these-first--cla-calls-out-to-them-and-cannot-substitute-for-them).
   Updating from 2.6.0 or earlier needs Claude Code 2.1.319 or later; on an older one, if CLA
   stops loading, re-run `claude plugin install cla@cris-logic-artisan` with your original
   `--scope`, or install both plugins yourself.
2. **Install CLA into the repo:**

   ```bash
   claude plugin marketplace add crisradu75/logic-artisan
   ```

   ```bash
   claude plugin install cla@cris-logic-artisan --scope project
   ```

   Then run `claude plugin list` and check that `cla` shows no error.
3. **Set the repo up:** run `/cla:cla-setup` in a session. It creates `cla.io/`, then proposes the
   repo's facts from its own manifests and writes them on your yes.
4. **Install the push guard**, once per clone. A plugin cannot write to `.git/hooks`. The command is
   in [Adopting CLA in another repo](DEVELOPER-GUIDE.md#10-adopting-cla-in-another-repo).

<details>
<summary><b>Windows:</b> install from the shell your sessions launch with</summary>

Use Git Bash, or a Claude Code session's own Bash tool. PowerShell's `Set-Location` rewrites path
casing to the on-disk name, and Claude Code keys an install by that exact string. A session started
from a shell with different casing for the same directory then finds `cla` "enabled in project
settings but isn't installed" (`claude plugin list` shows "✘ failed to load"), with no skills or
guard hooks active and nothing else saying so. If both spellings are in use, install from each.

</details>

**Updating:** `claude plugin marketplace update cris-logic-artisan`, then
`claude plugin update cla@cris-logic-artisan`, then restart the session. An update never touches
`cla.io/`, which lives in the repo, not in the plugin.

## GitHub Copilot CLI (experimental)

**Copilot CLI only**: nothing here targets the Copilot app or the cloud agent. Install and smoke
checks below: validated with Copilot CLI 1.0.105 against release `cla--v2.2.3`.

```bash
copilot plugin marketplace add crisradu75/logic-artisan
copilot plugin install cla@cris-logic-artisan
```

Update, troubleshooting and a Copilot-side writing-style stand-in are in the "GitHub Copilot CLI"
subsection of the [plugin README](.claude/plugins/cla/README.md).

Guard hooks are wired for Copilot CLI since `cla--v2.3.0`; their limits (fail-open timeout,
autopilot denies confirmations, untested PowerShell wiring) are in the
[plugin README hook-caveats section](.claude/plugins/cla/README.md#copilot-cli-hook-caveats).

<details>
<summary>What was live-tested, and how (Copilot CLI 1.0.105 and 1.0.109)</summary>

Validated in that run:

- Marketplace registration and browsing succeeded, and installation listed 19 skills.
- The `/cla:right-model` skill and helper agents `cla:doc-sweeper` and `cla:fact-gatherer` were
  invoked. This was a smoke check, not an end-to-end test of every skill or agent workflow.
- The `cla--v2.2.3` agent profiles fell back to `auto` because their declared models were unavailable;
  current profiles omit model IDs so both agents inherit the Copilot CLI session model without a
  fallback warning.

**Follow-up live validation (2026-11-12, Copilot CLI 1.0.109, local working-tree plugin):**
both helper agents were invoked with `cla:`-qualified names. `doc-sweeper` searched `README.md`;
`fact-gatherer` read `shape-decision/SKILL.md` and checked a claim. Both used their read/search
tools, completed without model-fallback warnings, and ran with shell, write and edit tools denied.
The `/cla:shape-decision` workflow was also invoked: it read its question-format reference and
presented its first decision question in ordinary conversation, without changing files. Example
invocation:

```bash
copilot --no-auto-update --no-color --plugin-dir .claude/plugins/cla \
  --deny-tool shell --deny-tool write --deny-tool edit \
  -p '/cla:shape-decision For a purely abstract preference, should a short project title or a descriptive title be preferred? Do not change files; start the workflow.'
```

**Guard-hook support (`cla--v2.3.0`):** the plugin has separate Copilot Agent Plugins 1.0
`PreToolUse`/`PostToolUse` wiring for the CLA guards; Claude's hook configuration is unchanged.
Live checks with Copilot CLI 1.0.105 covered an allowed command, a blocked `cd`, a destructive-git
confirmation (denied by autopilot, which cannot prompt), and a warning. The
[plugin README hook-caveats section](.claude/plugins/cla/README.md#copilot-cli-hook-caveats)
centralizes support limits, including the fail-open timeout and unsupported workflows.

The timeout probe used a temporary plugin with a `PreToolUse` hook set to `timeoutSec: 1` that
wrote a start marker, slept 8 seconds, then wrote a completion marker. The command
`copilot --no-auto-update --no-color --plugin-dir <temp>/plugin --allow-all-tools --output-format
json --silent -C <temp> -p 'Use Bash to run exactly: echo COPILOT_TIMEOUT_PROBE. Then report the
output.'` exited 0: the start marker existed, the completion marker did not, and the command output
was present. This confirms that a timed-out hook does not block the tool call. Edit/Write hook
behavior is adapter-tested but was not live-tested; Windows PowerShell wiring is also untested.
The hook wiring first ships in `cla--v2.3.0`; the smoke test above predates it. Follow-up work is
tracked from issue #302.

</details>

The Claude Code install above is unchanged by any of this.

## Documentation

| Read | When you want |
|---|---|
| [DEVELOPER-GUIDE.md](DEVELOPER-GUIDE.md) | To learn CLA step by step: first session, first PR, every step up to batches, separate worktrees (checkouts), guardrails, adopting it in a repo |
| [The plugin README](.claude/plugins/cla/README.md) | Every skill by life-cycle phase, the guardrails, and the dependency list (the file an installing repo receives) |
| [CLAUDE.md](CLAUDE.md) | The rules for working in this repo (Claude Code reads it too) |
| [docs/evidence.md](docs/evidence.md) | The measurement, incident or decision behind each rule |
| [docs/history.md](docs/history.md) | How CLA is released and distributed, and what was retired and why |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each release |

## Working on CLA itself

Here you run the plugin from the working tree, not from the marketplace, so a session uses the
code you are editing:

```bash
./cla           # claude --plugin-dir <repo>/.claude/plugins/cla --permission-mode auto --model sonnet --effort medium
```

Use `cla.cmd` on native Windows; both resolve their own path, so any working directory works.
`--permission-mode auto` skips confirmation prompts, so the guard
hooks are the safety layer. Without the launcher the skills and hooks are inert files: no
`/cla:*` commands, no guards. Run `/cla:new-worktree` whenever work needs its own copy of the repo.

**The gate.** There is no CI, by design. These two commands, run locally, are the whole check
before a merge:

```bash
pytest plugin-tests -q -n 4 --dist loadfile
```

```bash
openspec validate --specs --strict
```

`-n 4 --dist loadfile` needs `pytest-xdist` (`pip install pytest-xdist`); without it, drop both
flags. A `-n` without `--dist loadfile` is a
trap; CLAUDE.md, "The parallel gate", says why. Run one area with
`pytest plugin-tests/tests/<area>`: `conformance`, `consistency`, `launcher`, `hooks`, `lib` or
`skills/<name>`.

**What ships.** Only `.claude/plugins/cla/` is published. The tests live outside it, in
`plugin-tests/`, because an installing repo receives the whole plugin directory and can use only
what is in it.

```
cla (+ .cmd twin)              session launcher for THIS repo (loads the plugin from the tree)
.claude-plugin/                marketplace.json — the Claude Code catalog
.github/plugin/                marketplace.json — the GitHub Copilot CLI catalog
cla.io/                        this repo's own per-repo state (facts, decisions, feedback, retro ledgers)
openspec/                      OpenSpec config + specs for this repo's own changes
plugin-tests/                  the plugin's tests — one pytest scope, NOT published
.claude/skills/release/        repo-local skill invoked as /release — NOT published
.claude/plugins/cla/           everything below here IS published, and nothing else is
  .claude-plugin/plugin.json   manifest
  README.md                    the harness's scope + capabilities, by life-cycle phase
  skills/                      the workflow skills (spec-to-pr, lite-pr, multi-*, reviews, retro loops, …)
  skills/_shared/              references + scripts that several skills share (not a skill)
  agents/                      helper agents (doc-sweeper, fact-gatherer)
  hooks/                       always-on guard hooks (blocks, asks, warns) + dispatchers
  lib/log_run.py               writes the one run ledger (spec-to-pr-runs.jsonl), invoked as a program
  output-styles/               the project's writing convention (force-for-plugin: true)
```

**Facts stay out of the plugin.** This repo's own `cla.io/` is its own, like any installing repo's,
and never ships. `skills/_shared/scripts/check_no_project_tokens.py` fails if a project-specific
word or a developer's absolute path leaks into the plugin. It is a program, not a test, so an
installing repo can run it too.

The full contributor reference (layout, every script and why it exists, adding a skill) is
[DEVELOPER-GUIDE §11](DEVELOPER-GUIDE.md#11-working-on-cla-itself-this-repo).

---

MIT licensed — see [LICENSE](LICENSE). The plugin manifests say so from release 2.2.2;
`cla--v2.2.1` and earlier still read `UNLICENSED`.
