# CLAUDE.md

Rules for working in this repo. Reference material (layout, the script table) is in
DEVELOPER-GUIDE §11. Where a rule came from an incident, a measurement or a decision,
`docs/evidence.md` (DEVELOPER-GUIDE §12) tells that story under a heading naming the rule. Read it
before you question or change a rule.

## What this repo is

The source of **CLA — Cris Logic Artisan**, a Claude Code dev-workflow plugin. No product code:
skills, guard hooks and helper agents under `.claude/plugins/cla/`, which ships whole, through the
GitHub marketplace, to every repo that installs it. Tests and dev tools live in `plugin-tests/`,
which never ships.

- **Start sessions with `./cla`** (`cla.cmd` on Windows). It runs `claude --plugin-dir
  <repo>/.claude/plugins/cla --permission-mode auto --model sonnet --effort medium`, so you run the
  plugin you are editing. Plain `claude` gives you no `/cla:*` skills and no guard hooks.
  `--permission-mode auto` skips confirmations; the guard hooks are what stop a dangerous command.
  The session runs Sonnet; the escalate-up rule in `model-routing.md` ("Escalate-up rule (session
  below Opus)") sends the judgment-critical steps up to Opus.
- **Install the push guard once per clone.** Direct pushes to main are blocked by a git hook, not a
  Claude Code hook, and a plugin cannot install it:

  ```bash
  cp .claude/plugins/cla/hooks/git/pre-push .git/hooks/pre-push && chmod +x .git/hooks/pre-push
  ```

- Use `/cla:new-worktree` whenever work needs its own copy of the repo, before starting or partway
  through.
- Every shipped skill is invocable as `/cla:<name>`, and all but `autopilot`, `cla-setup`,
  `codify-learnings`, `multi-lite`, `multi-pr`, `right-model`, `save-permissions` and
  `spec-to-pr-retro` — which set `disable-model-invocation: true` — can also be triggered by natural
  language.

## Releasing

- Use `/release` (it lives in this repo at `.claude/skills/release/` and does not ship). It holds the
  preconditions, the five-file version edit, the changelog move and the tag command; cut a release
  only from `main`, only after the work is reviewed and merged. The "Current release" line below is
  one of the five files.
- **A published tag is never moved.** A fix after a release is a new version.
- **Never publish from a marketplace added from a local folder.** Other repos add the marketplace
  from the GitHub repo, never from a path.
- Versioning: a change that breaks how another repo uses the plugin is a major version; adding or
  removing a skill or guard is a minor; fixes and doc corrections are a patch.

**Current release: `cla--v2.7.0`.**

## Running the tests

```bash
pytest plugin-tests -q -n 4 --dist loadfile   # the gate
pytest plugin-tests                              # serial
pytest plugin-tests/tests/<area> -n 4 --dist loadfile    # one area while iterating
openspec validate --specs --strict
pytest plugin-tests/sweep                        # the docs sweep: occasional, not the gate
```

- **The docs sweep is not part of the gate** (owner decision 2026-12-10). It holds the tests that
  only check the docs agree with each other, and the rule ledger's shape check. Run it before a
  release or after a large docs change; a failure there blocks no PR.
- **`check_spec_proof.py` checks the specs of the current directory, not of its own tree.** Run a
  worktree's copy with that worktree as cwd (PowerShell `Push-Location`); `block-cd-in-bash`
  blocks `cd` in Bash. Or pass `--root <worktree>`, which checks that worktree from any cwd.

### The parallel gate

- **Use `-n 4`, never `-n auto`, and always pass `--dist loadfile`.** Four workers is the cap
  (owner decision 2026-11-18: on 4 cores, `-n 4` ran the suite in 32s against 52s at `-n 2`);
  `-n auto` would start one per core, however many there are. A `-n` without `--dist loadfile` is the trap:
  each annotate browser test file starts its own local server port and Chromium, and a plain `-n`
  run can split one file across workers, which then fight over the port. That suite skips without
  Playwright, so a green plain `-n` run can mean it never ran.
- **Trust a parallel run only when its pass AND skip counts match a serial run of the same code.**
  Some test folders skip themselves entirely, so the only sign one didn't run is a higher skip
  count. Re-check whenever you change which tests the command runs.
- `pytest-xdist` is the one test-only dependency. Without it, use the serial form.
- **When a mutation batch is run, `mutate.py` stays serial.** It reads pytest's exit code to tell
  whether a planted bug was caught. Put speed flags like `-n` on the command line, never in
  pytest's `addopts` setting, which every run picks up, `mutate.py`'s included.
- **When a mutation batch is run, never run `mutate.py` while a review agent reads the same tree.** It edits real files and puts
  them back afterwards; an agent reading mid-run sees a broken file while `git status` shows
  nothing. Run one after the other, or run `mutate.py` in a copy.

## Where things go

- **Tests never go in the plugin.** Every test, mutation batch, `mutate.py` and the pytest config
  live in `plugin-tests/`. A skill's tests go in `plugin-tests/tests/skills/<name>/`. A guard's
  mutation batch (its list of planted bugs) is named after the guard and lives under
  `plugin-tests/mutants/<area>/`, outside `tests/` so pytest never runs it as a test.
- **A test that only checks the docs agree with each other goes in `plugin-tests/sweep/docs/`.** A
  test of what a consuming repo receives (paths resolve, manifests, hook wiring, shipped scripts, a
  rule that stops an unsafe action) goes in `tests/`. When unsure, `tests/`.
- **Shipped scripts are stdlib-only Python.** A shipped import outside the standard library is a
  defect: a repo installs the plugin, not a requirements file. pytest, pytest-xdist and the opt-in
  Playwright suite stay in `plugin-tests/`, which does not ship.
- **A browser test covers only what reading the page source cannot answer** — where things sit on
  the page, what covers what, what changes at a screen width, and whether a save-and-reload leaves
  the page as it claims. Anything readable from the generated source goes in `test_render_doc.py`.
- **A script earns its place only if a command plus one sentence of prose cannot do the job
  reliably.** Add a new one to the script table in DEVELOPER-GUIDE §11 with its one-line reason.
- **A check another repo must run ships as a script, not a test.** A repo that installs the plugin
  never runs the plugin's tests.
- **Keep facts out of the shipped plugin.** `skills/`, `agents/`, `hooks/`, `output-styles/` and
  `lib/` hold only steps that work in any repo. No project-specific word and no absolute path from
  a developer's machine: `plugin-tests/scripts/check_no_project_tokens.py` fails on either. A
  repo's own facts go in its own `cla.io/project-facts.md`; a rule for one skill in that repo goes
  in an optional `cla.io/overlays/<skill>.md`. A skill reads an overlay only if it is present, and
  nothing ships or seeds one.
  A shipped file also cites no issue or PR number of this repo (it means nothing in the repo that
  installs the plugin): state the lesson in words; the same checker fails it, and `docs/evidence.md`
  says where the numbers went.
- **Quote a token cost from `plugin-tests/scripts/meter.py`, never from a word count.**
  `plugin-tests/scripts/measure_load.py` counts words; `meter.py` totals the billed tokens a
  transcript records, by model.
- **An absolute rule in shipped text states its scope and its reason in the same sentence**
  ("never X, because Y"): the model reads a bare `never` as absolute everywhere. A rule that guards
  a protected area also gets a line in `docs/rule-ledger.md`: the area and where the rule came from.
  A rule that guards none is written as guidance, not as an absolute, and gets no ledger line. The
  gate does not check the ledger; `test_rule_ledger.py` in the docs sweep checks its shape. Why:
  `docs/evidence.md`, "The rule ledger lists protected-area rules only".
- **Do not copy the checkers' lists of file types into any doc.** Read them in the code. A new kind
  of shipped file stays unchecked until someone adds it to a checker.

## Before shipping a change: five checks

A prose edit here ships like code, and nothing compiles it. Each check comes from a real escape.

1. **Inserted a step into an ordered sequence?** Read the steps before and after it in the code.
   The step after yours may check things when it starts (a clean tree, a state file, the branch).
   Make sure your step leaves them true.
2. **Rewrote a file rather than edited it?** Diff old against new and state what you dropped.
3. **Asserting a diagnosis, a measurement or a count?** For a diagnosis, look in the same place for
   cases that contradict it, not only ones that support it. For a measurement, name the command
   that produced it, in the same commit, or delete the claim. A number holds only for the code,
   platform and shell it ran on. "Unchanged" must compare two runs on the same code. "Faster" must
   name both versions. Don't repeat an old number as if it were current.
   A rate or score compared across variants uses the same inputs and the same judge on both
   sides. A figure from another input set or judge is not a comparison.
4. **Fixing a defect a review found?** For a fix to a blocking finding
   (`.claude/plugins/cla/skills/_shared/references/blocking-findings.md`), or a guard-hook rewrite:
   Break the fix and confirm a test fails, then restore it. Do
   this by hand, once per such fix. That is the whole floor. Any other fix needs only a test that
   fails without it. **A mutation batch is opt-in** (owner
   decision, 2026-10-14): run `python3 plugin-tests/mutate.py <batch.py>` (a batch is a Python file
   whose `MUTANTS` list holds small deliberate bugs) only when the owner asks for it, or when a
   guard hook, a file under `.claude/plugins/cla/hooks/`, is rewritten. A checker or a guard test
   does not trigger one. When a batch is run, run it once per PR, over the changed lines, after the
   last fix. Check the function's other return paths too: fixing one often breaks another.
5. **Changed a function's signature?** Grep for its callers across the whole repo and fix them in
   the same edit. The folder you are working in is not the whole blast radius.

- **When a batch is run, a clean mutation run (every planted bug caught) is not a reason to stop.** Plant bugs in
  every guard or checker line the PR changed, not only the line a fix meant to fix.
- **When a batch is run, a KILLED mutant is not a pass until you read the test that killed it.** A test built on a wrong
  belief catches planted bugs just as reliably. Worst when the planted bug is a simpler form of the
  code. If the simpler code is actually right, the test is protecting the bug. Rule:
  `.claude/plugins/cla/skills/_shared/references/test-quality-gates.md`, "How planting goes
  wrong".
- **When a batch is run, a SURVIVOR is not automatically a finding.** Some planted bugs make no visible difference while
  the files are correct. If no correct file can tell the real check from the broken one, add a bad
  input file instead of breaking the check. Never leave a planted bug no test can catch in a batch.

**Weigh cost against value before every check, review round or fix** (owner decision 2026-11-18).
If a step costs more than it can plausibly catch, skip it and say why in one line; when the call is
close, ask. Fix only blocking findings (`blocking-findings.md`); close the rest with a one-line reason
instead of coding them. A green or killed result is not re-run: a mutant already checked by hand is
not planted again, and a second review round runs only when a fix touched a guard's decision logic.

**Match the checking to the change, and run each gate once.** The five checks are sized for a fix
or a new component. A small addition to something already built and tested does not need them. A
green run is not more true for being repeated: re-run only to test for a flake, and then fix the
flake.

| | run |
|---|---|
| Editing one skill or area | `pytest plugin-tests/tests/<area> -n 4 --dist loadfile`, **once** |
| Fixing a defect a review found | that area, and break each blocking-finding fix (and each guard-hook rewrite) by hand once; a mutation batch only when the owner asks or a guard hook is rewritten, run once after the last fix |
| Adding a new script, skill, or hook | the five checks above, in full |
| Before opening a PR | `pytest plugin-tests -q -n 4 --dist loadfile` and `openspec validate --specs --strict`, each once |

## No CI — verification is local

- **This repo runs no CI, by design. Do not add a workflow;** if a change seems to need one, raise
  it. Merging is unguarded, so the two commands in the last table row are the whole shipping gate.
- **A green run is evidence about your machine only.** Several hooks behave differently on Windows
  and on Linux/macOS; do not claim the other platform passed.
- **After merging a change, run `ls openspec/changes/`.** Archiving is a step of `/cla:spec-to-pr`;
  merging does not do it. Anything listed there that is not still in progress needs archiving.
- **Deferred work goes in GitHub issues.** A root `TODO.md` holds leftover suggestions written by
  spec-to-pr's last step, not a backlog.
- **On Windows a long Bash command can fail** with `unexpected EOF while looking for matching quote`.
  Put a long script in a file and run it by path.
- **Close an issue from the PR body.** A squash merge closes no issue without a closing keyword
  such as `Closes #N` in the PR body.
