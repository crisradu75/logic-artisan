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
`spec-to-pr` (the full path, for a change to a protected area or to behaviour shipped to other repos) added a checker that ties each requirement to a test. Its body records
the risk level (how much review the change needs), two review rounds that found 12 issues, each fix
broken by hand to prove a test catches it, and, plainly, the one check that was not run to
completion.

## Words you'll meet

CLA has a few terms of its own (`lite-pr`, `spec-to-pr`, protected area, Stakes, `project-facts`,
overlay). The [developer guide's glossary](DEVELOPER-GUIDE.md#words-used-in-this-guide) is the one
place that defines them and says where each is specified.

## Why CLA

- **Right-sized process.** A change goes straight to `lite-pr` unless it touches a protected area
  (money, personal data, security, the user's own files and the like) or behaviour shipped to other
  repos. Those go through an OpenSpec proposal (a written spec of the change), a pre-build review
  and `spec-to-pr`, however small they are. Batches of either run unattended.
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
idea ─► feedback / shape-decision ─┬─► lite-pr ─────────────────────────────► PR   most changes
                                   └─► multi-spec ─► review-change ─► spec-to-pr ─► PR   protected area or shipped behaviour
        batches: multi-lite (lite-pr runs) · multi-pr (spec-to-pr runs)
        a whole plan, unattended to the end: autopilot
        after a session: codify-learnings · periodically: spec-to-pr-retro
```

In short: `multi-spec` writes specs for several changes, `review-change` checks one before it is built, `multi-lite` and `multi-pr` run batches, `autopilot` takes a whole plan to merged, `codify-learnings` turns a session's failures into fixes.

Every skill runs as `/cla:<name>`. The [developer guide](DEVELOPER-GUIDE.md) walks them one
step at a time; its [cheat sheet](DEVELOPER-GUIDE.md#cheat-sheet-i-want-to--which-skill) maps
"I want to…" to a skill.

## Engineering highlights

**20 skills · 18 guard hooks · 7,000 tests · 76 mutation batches (tests that check the tests) · 27 live OpenSpec specs ·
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
  files, including the release skill itself. A 19-pattern allowlist is checked before every tag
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
- **No CI, by decision.** One GitHub Action exists, and it only publishes release tags. The local gate (the test run that must pass before a PR opens) is the gate, and its consequences are written down: a
  green run speaks only for the platform it ran on
  ([the decision](docs/evidence.md#no-ci-the-decision-behind-the-rule)).

<details>
<summary>Where the numbers come from (counted 2026-12-19 on <code>main</code> after #656 merged; the commit and pull request counts on 2026-12-23; the tests on 2026-12-24, 7,054 collected)</summary>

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

The commit and pull request counts in [How this was built](#how-this-was-built) were counted on
2026-12-23, with `main` at `48574d61`:

```bash
git log 48574d61 --format='%an|%(trailers:key=Co-Authored-By,valueonly,separator=%x2C)' | grep -c Claude   # commits by or with Claude
git rev-list --count 48574d61                                                                           # all commits
gh pr list --repo crisradu75/logic-artisan --state merged --search "merged:<=2026-12-23" --limit 2000 --json number --jq length   # merged PRs
```

</details>

## How this was built

Cris Radu built CLA with Claude Code, and develops CLA with CLA: `./cla` starts a session on the
plugin in the working tree, with its skills and guard hooks on. Agents write and review; the owner
decides, and [docs/evidence.md](docs/evidence.md) records many of those decisions by date. As of
2026-12-23, 611 of the 746 commits on `main` name Claude as author or co-author, and 485 pull
requests have been merged. Failures feed back: `codify-learnings` turns a session's failures into
fixes, and `spec-to-pr-retro` tunes `spec-to-pr` from its log of past runs.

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

Live-tested on Copilot CLI 1.0.105 and 1.0.109: install, `/cla:right-model`, and the helper agents
`cla:doc-sweeper` and `cla:fact-gatherer` (the `cla--v2.2.3` profiles fell back to `auto`; current
ones inherit the session model). The full record is in
[docs/history.md](docs/history.md#copilot-cli-live-validation).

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
| [CONTRIBUTING.md](CONTRIBUTING.md) | To send a change: setup, the gate and pull request rules |
| [SECURITY.md](SECURITY.md) | To report a vulnerability, and to know what the guard hooks do not protect against |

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

The full tree, the published part and the repo-root trees that do not ship, is in
[DEVELOPER-GUIDE, Layout](DEVELOPER-GUIDE.md#layout).

**Facts stay out of the plugin.** This repo's own `cla.io/` is its own, like any installing repo's,
and never ships. `plugin-tests/scripts/check_no_project_tokens.py` fails if a project-specific
word or a developer's absolute path leaks into the plugin. The gate runs it; it does not ship.

The full contributor reference (layout, every script and why it exists, adding a skill) is
[DEVELOPER-GUIDE §11](DEVELOPER-GUIDE.md#11-working-on-cla-itself-this-repo).

---

MIT licensed — see [LICENSE](LICENSE). The plugin manifests say so from release 2.2.2;
`cla--v2.2.1` and earlier still read `UNLICENSED`.
