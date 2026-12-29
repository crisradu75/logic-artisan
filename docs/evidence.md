# Evidence behind CLAUDE.md's rules

Part of the [CLA developer guide](../DEVELOPER-GUIDE.md), section 12.

`CLAUDE.md` states each rule once, in its compressed form, and points here from its first
paragraph for the measurement, incident or decision that produced it. Kept verbatim so the evidence
survives; each heading names the rule it backs. Where `CLAUDE.md` compressed a rule when it became
rules-only (change `claude-md-rules-only`), the full earlier wording is kept here too, so nothing the
compression left out is lost. The rules for running a mutation batch (`mutate.py` stays serial,
never beside a reading agent, and how to read a clean run, a killed mutant and a survivor) moved
from `CLAUDE.md` to DEVELOPER-GUIDE §11, "Running a mutation batch"; their stories stay here.

### The parallel gate: measurements and the cache incident

**Measured on this repo 2026-09-05:** serial 296.6s and `-n auto --dist loadfile` 149.6s
(2.0x). The pass count moved several times inside the branch that measured it and is deliberately not repeated here — run the command; `--collect-only -q` gives the total without executing anything. Plain `-n auto` ran 84.9s and 100.9s on
two consecutive invocations of the same tree — and **the first of those failed 3 tests
the other two forms passed**, all in `tests/hooks/test_hooks_wiring.py`
(`test_wiring_refuses_when_the_probe_is_unusable`, the `truncated` cases). The second
invocation was green. So the plain `-n auto` trap CLAUDE.md describes is not a hypothetical any more; it is the most
recent measurement, and the failure did not reproduce on demand, which is the whole
problem with it.

The mechanism was never proven, but the shared state it named was real and is now gone.
Those tests built their environment with `_inherited_env`, which copies the real `HOME`,
so the probe resolved its cache to the **developer's own** `~/.cache/cla/pyexe` and wrote
it — one shared mutable file, several xdist workers, and `--dist loadfile` keeps that
file's tests on one worker, which fits only plain `-n auto` failing. An autouse fixture in
`plugin-tests/tests/hooks/conftest.py` now relocates it per test via `CLA_PROBE_CACHE`.

**State this carefully.** The failure never reproduced on demand, so no run count proves
it fixed, and none is offered as if it did. What is measured is narrower and is the
reason the change is worth having anyway: deleting `~/.cache/cla/pyexe` and running the
full suite used to recreate it and now does not. A test suite writing a developer's home
directory was a defect on its own terms, whatever it did to the scheduler.

**Numbers here go stale, and this paragraph has been stale before.** Re-measure rather
than quoting it; the counts above move with every test added.

**The rules' full wording, as `CLAUDE.md` carried it before the rules-only compression.**
`loadfile` pins every test in a file to one worker. Without it a module's tests are split across
workers, and `tests/skills/annotate/test_page_in_a_browser.py` has module-scoped fixtures that own
a loopback server port and a Chromium process — two workers building those race for the port.
That suite skips wherever Playwright is absent, which is exactly why a green plain `-n auto` here
is not evidence: it means those tests did not run.

A parallel run is trusted only when its pass AND skip counts match a serial run of the same tree.
Skip counts matter here specifically: `tests/consistency/` and `tests/launcher/` skip their whole
scope conditionally, and the annotate browser suite skips without Playwright — so a dropped scope
shows up as a skip-count change and nowhere else. The check is necessary, not sufficient: it
catches gross divergence, not a test passing for the wrong reason.

### Why `mutate.py` stays serial

It shells out as `pytest -q -x <targets>` and reads the exit code to decide killed vs survived — a
judgement its own docstring says every check exists to protect. This is why `-n` is NOT in an
`addopts` key: `addopts` applies to every invocation, so putting it there would silently change how
the mutation runner executes.

### Why `--dist loadfile` is worth its premium

The peer repo `claude-plugins` hit the same class of
failure from a different cause and recorded the rule as "the full-suite pass is luck
about which worker gets which file, not evidence of safety". The premium over plain
`-n auto` was 18s when first measured and about 50-65s on 2026-09-05; either way it is
the whole price of not finding out the hard way, and the run above is what finding out
looks like.

**Worker cap, 2026-11-18** (owner decision): raised from `-n 2` to `-n 4`. Measured on Linux,
4 cores, on the tree of the PR that raised it, each 3228 passed and 14 skipped:
`pytest plugin-tests -q -n <N> --dist loadfile` took 52.0s at 2, 38.1s at 3 and 31.9s at 4.
Not measured on Windows.

### Why the twelve test scopes became one

The twelve-scope split existed for exactly one reason — pytest's default import mode cannot hold
two test modules with the same basename — and the collision set is now empty. Measured with
`git ls-files '.claude/plugins/cla/**/tests/*.py' | xargs -n1 basename | sort | uniq -d`, the only
duplicate is `conftest.py`, which pytest special-cases per directory. (Note for anyone re-deriving
this: the split's usual justification named a second collision on `scripts/log_run.py`, which
`git ls-files | grep log_run` shows never existed — one module, one test. The measurement, not the
folklore.)

### Why the Playwright suite earns its exception

Keep it to what a string cannot answer — geometry, stacking, what a breakpoint does to the flow,
whether a round-trip leaves the page in the state it claims. Anything checkable by reading the
generated source belongs in `test_render_doc.py`, which is cheaper and always runs.

**Why it earns the exception.** Every other check on the annotation page is a string grep
against generated HTML and JS, which is all a stdlib suite can do. During the
review of the margin change, a reviewer simulated 21 plausible regressions
against the rendered page and **19 survived all 46 tests then covering it** — and
two defects that shipped in that change were found only by driving a browser: an
open drawer laid on top of the margin at 1440px, and a note drawn at
`top:-135.78px` beside nothing for a block on a hidden tab. Neither has a string
to grep for. Its mutant batch re-breaks six such regressions and all six die
(`plugin-tests/mutants/annotate/test_page_in_a_browser.py`).

### The five checks: the shape every escape had

The plugin's behaviour lives mostly in markdown, so a prose edit ships like code but nothing
compiles it. Every defect that reached review in this repo had one shape: the artifact was checked,
the system it lands in was not.

### Check 1: what an inserted step inherits

**The rule's wording before the plain-language rewrite.** A phase added between two others
inherits whatever the next one asserts on entry — a clean-tree check, a state file, a branch
assumption.

### Check 2: why a rewrite is diffed

A rewrite silently loses rules an edit would have preserved; "it reads better" is not evidence that
nothing went missing.

### Check 3: the escapes that produced it

**The rule's full wording before the rules-only compression.** Two halves, and the second is the
one that keeps escaping. For a **diagnosis**, search the same source for counterexamples before
shipping it, not just for supporting cases — a table of three examples proves nothing if three
counterexamples sit in the same file. For a **measurement** — "measured", "verified", "zero
violations", any number — name the command that produced it, in the same commit. If you cannot name
one, you did not measure it: delete the claim or go run it. Reasoning that feels like measurement is
the most expensive thing in this repo, because it ships with a measurement's authority. **And a
measurement is evidence about the tree and conditions it ran on, nothing else.** A pair asserting
sameness — "unchanged", "same counts", "no regression" — must come from one tree, and say so;
measured on two it asserts a third claim, that conditions matched, with no command behind it. A
before/after delta is the exception, not a violation: "faster", "up exactly N" are two trees by
construction, so name both. Re-asserting an earlier number as current is the same defect with one
run missing, and a number true under one platform, shell or edition is not true generally until
someone runs the others.

Measured 2026-09-12, three times in one session: a firing count restated as 84 that re-ran at 86 (test runs had moved it); a gap table that went stale inside the change that invalidated it, claiming 33% headroom where 2.4% remained; and a `Remove-Item` failure measured on Windows PowerShell 5.1 and reported as universal, where the tool actually runs pwsh 7.6.6 and the command works. Recorded in `cla.io/lessons-learned/lessons-learned.md` (2026-08-14): review caught six such claims in one session, and in one of them the comment's own text contained the token it declared absent. Two more were invented blockers — "widening the scan roots fails on the test fixtures" survived until someone widened the scan roots and got zero violations. A seventh was caught by the merge check on the PR that added this very rule: a commit count nobody had run, in three files including the hook written to measure it.

### Check 4: the fix's second branch

A fix is a change like any other and earns the same evidence the original code needed; "the
reviewer's finding is now handled" is not that evidence. A fix also has a second branch nobody
looks at: correcting one return path of a function commonly breaks another, which is how
`lint_profile` traded a silent no-op on the default path for the identical no-op on the overlay
path.

### Mutation testing is opt-in: the PR behind the rule

Decided by the owner on 2026-10-14. A mutation batch (`mutate.py` planting bugs and confirming a
test catches each) is no longer a required step anywhere. It runs only when the owner asks for it,
or when a guard hook under `.claude/plugins/cla/hooks/` is rewritten. The floor that stays
everywhere is breaking each review fix by hand once and confirming a test fails, then restoring it.
The rules about reading the killing test and running `mutate.py` serially, never beside a reading
agent, still apply whenever a batch is run. This supersedes the story below.

The evidence is PR #365 ("feat: spec-proof-checker", merged as `f929ac2`). The facts about that PR
below are from its body (`gh pr view 365`). Its body reports an earlier version of the batch run with 40 of 40
killed. The batch was then extended to 67 mutants, and that run was stopped by the owner before it
finished, on the decision that mutation testing is opt-in. The extended batch was never run to
completion against the final code (`plugin-tests/mutants/_shared/test_check_spec_proof.py`). The
review found its defects without it: round 1 found 5 and the single review over the whole diff
found 7 Important, and each fix was broken by hand once with a test failing. The evidence for
PR #320 in the superseded section below (from its own `gh pr view 320` figures) shows the same
shape: 2 test gaps against 16 review findings. The owner's stated reason (2026-10-14, not from
either PR body) was that each batch run is serial and blocks the agent for a long time, and that
the cost is "prohibitively expensive as a validation process with no clear benefit".

### Superseded: mutation runs only for guards and checkers: the PR behind the rule

*Superseded by "Mutation testing is opt-in" above; kept for its evidence.* Check 4 used to require a mutation batch for every review fix. It now requires one only in a guard
hook or a checker, once per PR, after the last fix. Every other fix needs one test that fails
without it, shown by breaking the fix by hand.

**The rule's wording before this change.** Check 4: "Break the fix and confirm a test fails:
`python3 plugin-tests/mutate.py <batch.py>`". The table row for a review fix: "that area, plus a
mutation batch over what the fix touches". The clean-run bullet: "Plant bugs in everything the fix
touches, not only the line it meant to fix."

The evidence is PR #320 ("annotate: make the change page readable for a human reviewer", merged
2026-10-09, merge commit `ca3b13a`). Every number below is from its body (`gh pr view 320`) or from
`git show 18bb37c`. Most of its code is the annotate change page, which renders documents. That
code is not a guard or a checker.

- **Review found the defects.** The first review round had 2 critical and 11 important findings.
  The second had 3 important findings. The fixes follow OpenSpec 1.14.1's own `dist/` code. The PR
  body credits no defect to a mutation run.
- **Mutation runs found 2 test gaps.** Each was a mutant that survived and got a new test: the
  "listed under New Capabilities" rule at the first push, and an "unknown" capability shown as
  "modified" in the first fix round.
- **One killed mutant protected a wrong behaviour.** The batch at the first push held "a MODIFIED
  header matches the main spec only with identical spacing", which replaced
  `" ".join(name.split())` with `return name`. A test killed it, and that run reported 26 of 26
  killed. The simpler form was the right one: OpenSpec's `normalizeRequirementName` counts inner
  spacing. Review found it as critical 1. This is the false reassurance "A killed mutant" below
  describes. `git show 18bb37c -- plugin-tests/mutants/annotate/test_openspec_change.py` shows the
  mutant replaced.
- **The batches were re-run in each round.** They ran serially, as `mutate.py` must. The runs
  covered 78 mutants at the first push, 111 after the first fix round and 135 after the second.

So outside the guards and checkers, each round paid for serial batch runs. Against 16 review
findings, the runs found 2 test gaps, and they reported one wrong test as a pass. A guard is
different: a broken one fails silently, and a planted bug is the cheap way to see it fail.

The stories behind check 4 and the clean-run, survivor and concurrent-run rules are all about
guards or checkers. That is why the rule keeps mutation runs for them. (The "A killed mutant" case
came from a consuming repo; its rule applies whenever a batch runs.) `1cf09da` and `0027bc7` ("A
clean mutation run") changed two guard hooks since deleted, warn-lint-on-edit and
block-direct-push-to-main. `lint_profile` (check 4) was in warn-lint-on-edit. `check_labels_agree` ("A survivor") is a consistency guard test, and
`check_script_drift` ("Concurrent mutation runs") was a guard, since deleted.

### Check 5: the escape that produced it

Check 5 is check 4's second-branch problem one level up: there, the other branch is inside the
function; here, it is in a file you were not looking at. Running the one scope you work in green is
what makes the omission feel finished.

Measured 2026-08-23 — `scan()` in `check_fact_paths.py` gained a third return value, the three callers in `tests/conformance/` were updated, that scope passed, and a fourth caller in `tests/consistency/` went red only when the full suite ran. One `grep -rn "<name>(" ` would have found it before the first edit.

### A clean mutation run: the commits behind the rule

Measured on this repo: commits `1cf09da` and `0027bc7` each
recorded "three mutations checked, all caught" and each shipped a critical that a later
review found — the mutants covered the branch the author was reasoning about, not the
branch they got wrong.

### A killed mutant: the case behind the rule

The kill proves the suite reacts to that edit; it proves neither the code nor the test right. A
test written from a wrong mental model kills mutants exactly as reliably as a correct one, and the
green result reads as confirmation. Worst where the mutant is the *simpler* form of the code: if the
simpler form is correct, the test defending the original is defending the defect, and the gate pins
it while reporting green.

Reported from a
consuming repo (issue #193), where the assertion killing a column-offset mutant was
itself the defect: the mutant died, the gate reported green, and the wrong belief
reached a PR. A review agent reasoning from the type's stated invariant caught it
there; no gate did.

### A survivor: the batch behind the rule

Some mutants cannot be killed, because the edit is unobservable in a correct tree — a floor
constant that only binds when something is missing, or two expressions that agree on every input
the real files reach. **Where a guard's two candidate rules agree on all correct inputs, mutate the
input, not the guard** (DEVELOPER-GUIDE §11, "Running a mutation batch", now says it as "add a bad
input file instead of breaking the check"). Never leave one in a batch: a survivor nobody acts on trains the next reader to skip the
whole list.

Measured 2026-08-28 with
`python3 plugin-tests/mutate.py plugin-tests/mutants/consistency/test_check_labels_agree.py`
over a then-nine-mutant batch (since deleted with the other consistency batches): two survived and neither could have done otherwise. The
`defined - _delegated_labels() - covered` one was fixed by mutating the *prose* the guard
reads instead of the guard, which does discriminate and is killed; the `_MIN_MARKED_LINES`
floor constant was deleted from the batch with the reason recorded in it.

(The batch is in git history only.)

### Concurrent mutation runs: the flake behind the rule

Recorded after
a guard flaked 3-of-5 runs under a concurrent batch, and reproduced twice on 2026-08-28
during the review of the commit that added CLAUDE.md's rule — one agent read a mutated
`check_script_drift.py`, another aborted at preflight on a leftover `.mutate-backup`.

### Matching the checking to the change

The five checks are priced for a *fix* or a new component — the cases where being wrong is
expensive and invisible. An increment to something already built and already tested does not earn
them, and paying them anyway is not caution, it is waste with the shape of rigour.

### Repeated green runs: the session behind the rule

Recorded
2026-08-22, after adding a navigation rail to `annotate` cost five full scope runs, a whole
sweep of the entire suite, and an unrelated change to a server, for an edit whose real gate
was one 13-second run over that one area and looking at the page. (The runner those runs
used is gone; the lesson is about the count, not the command.)

### Unarchived merges: the measurement behind the rule

Measured 2026-08-28: three fully-implemented merged changes had accumulated unarchived (merged without Archive), and `openspec/specs/cla-plugin/spec.md` was missing 11 requirements — the shipped skills carried behaviour no live spec described.

### The scan roots: why five

It was eight until the dev tree moved out; the three `*-checks/` entries then named directories that no longer exist, and a stale root is worse than a missing one, because the guard refuses to run at all rather than quietly scanning less.

### The coverage lists: why they are not restated

They were spelled out in CLAUDE.md's architecture paragraph and went stale inside the very change that widened them — twice, once in the widening and once in the fix, each time three lines below a sentence saying not to restate them.

Both used to be written out as a list and a count, and both went stale while nothing noticed — the defect issue #178 named.

### No CI: the decision behind the rule

Not an incident — an owner decision. CI existed briefly: `.github/workflows/tests.yml` ran pytest on
ubuntu and windows × Python 3.11/3.13 plus the Node suite, added in #18. It was deleted in #24
(commit `b444dd2`, "This repo does not want CI"), which also wrote down the two consequences
CLAUDE.md still carries: code that differs by platform is exercised only on the machine you are on,
and nothing gates a merge, so the local run before opening a PR is the only gate.
`git log --oneline -- .github/workflows` shows both commits.

**The one workflow since, `release-tag.yml` (owner decision, 2026-12-29).** Releases 2.0.0 and 2.4.0
waited for the owner to push the tag by hand, and 2.9.0 was run on the owner's PC, because a Claude Code
cloud session's GitHub proxy rejects a tag push
([its documented limits](https://code.claude.com/docs/en/cloud-environments#github-proxy)). The owner
asked for everything except the Windows tests to work from the cloud. The Action runs no tests and
gates no merge, so the decision above stands: it checks one release commit and tags it. The owner
approves each release in the conversation and chose no second approval on GitHub.

### Which tests skip, and where: the inventory behind "a green run is evidence about your machine only"

Recorded 2026-11-12, after a full run reported 8 skips with nobody able to say which. Not a
gate and not a count to maintain: it shows what a skip count of 8 can consist of, so a different
count on another machine can be read.

**Method.** Skip sites found with a grep for `skipif`, `pytest.skip`, `importorskip`,
`collect_ignore` and `pytest_collection_modifyitems` over `plugin-tests`. Skip reasons were read
by running `python -m pytest plugin-tests/tests/<file> -q -rs -p no:cacheprovider`, serially, one
file at a time, on Windows 11 under PowerShell/Git Bash. At the time of writing, 16 files were run and they
hold 8 skips, the 8 below. The full suite was not run for this, so **the 8 is the main session's
figure, not one measured here**: the 16 files add up to the same number, but the files not run (the
three `consistency/test_cla_setup_*` files, `test_run_notes_stay_local.py`, the `conformance`
project-facts, no-project-tokens and stdlib-imports files, and the `launcher` folder) were not
run, so a further skip there is not ruled out, and the attribution is a match on count, not a proof.

| Test(s) | Skips when | Windows | Linux / macOS |
|---|---|---|---|
| `test_pre_push_is_installed.py:88` | `sys.platform == "win32"`: checks POSIX permission bits | skips | runs |
| `test_block_unsafe_recursive_delete.py:562`, the file-symlink case | the process may not create a file symlink (`WinError 1314`, no privilege) | skips unless run elevated or with Developer Mode | runs unless the symlink cannot be created |
| `test_ask_destructive_git.py:1975` | `_INAPPLICABLE` table: a construct has no site in that command (no flag, no token after the flag, only `--`) | skips | skips: same on every platform |

Other skip sites that did not fire on this machine, from the grep and the files that were run:
the directory-alias cases (`tests/conftest.py:42-56`, fire only when neither a symlink nor a
junction can be made), `bash`/PowerShell/`sh` absent (`test_pre_push.py`,
`test_hooks_wiring.py`, `test_copilot_hooks.py`, the bash-needing `cla-setup` and `consistency` files),
no Playwright or Chromium (`test_page_in_a_browser.py`), a case-sensitive file system
(`test_block_worktree_path_escape.py:282,312`, so they skip on Linux), the Windows-only long-path
test in `tests/skills/_shared/test_check_spec_proof.py:1380` (skips on Linux/macOS), the `test_cla_launcher.py:41`
`cmd.exe` case (skips off Windows), and the two `conftest.py` files that skip a whole folder when
the plugin is an installed copy rather than this repo's working tree. These are why the count differs between machines: expect a different one on
Linux or macOS, and treat the figure above as Windows-only.

**Linux, 2026-11-19.** A full parallel run (`pytest plugin-tests -q -n 4 --dist loadfile -rs`) on
`main` at `d27a0ea` with the project-review follow-up PRs merged reported 14 skips. The reasons
come from the run's own `-rs` lines, not from a grep:

| Test(s) | Skips | Why, on Linux |
|---|---|---|
| `test_ask_destructive_git.py`, the `_INAPPLICABLE` table | 6 | a construct has no site in that command; the same on every platform |
| `test_block_worktree_path_escape.py`, two cases | 2 | the file system is case-sensitive |
| `test_manual_worktree.py`, two cases | 2 | the file system is case-sensitive; a backslash is a legal filename character |
| `test_copilot_hooks.py`, the PowerShell wiring | 1 | PowerShell is not installed |
| `test_cla_launcher.py`, the `cmd.exe` case | 1 | `cmd.exe` parse semantics, Windows only |
| `test_check_spec_proof.py`, the long-path case | 1 | only Windows' 260-character path limit exercises it |
| `test_page_in_a_browser.py` | 1 | Playwright is not installed (opt-in) |

So on Linux the Windows-only paths (PowerShell wiring, `cmd.exe`, long paths, case-insensitive
file systems) have no execution evidence, and the browser gate runs only where Playwright is
installed.

### Stdlib-only shipped scripts: why

No incident either; the reason is the rule's own. A repo installs the plugin as a copied folder and
never runs a `pip install` for it, so a third-party import in a shipped script fails on the first
machine that lacks the package. The rule is as old as this repo's first CLAUDE.md (`85af744`, #2:
"All scripts are stdlib-only Python"). The one exception, the Playwright browser suite, is test-only
and opt-in; its case is under "Why the Playwright suite earns its exception" above.

### Guard decisions of 2026-11-04: five kept as they are

The project review of 2026-10-30 left open questions about guards (issue #444). The owner
decided on 2026-11-04. Items 1 to 4 and 6 stay as they are, and item 5 stays opt-in. Item 7, a push to a URL, is being
fixed in a separate change and is not recorded here. Each is a decision, not an incident.

**Reviewers keep Bash and Edit.** *Narrowed 2026-12-10: it now holds for a change that touches a
protected area. Other changes go to CLA's own reviewers, limited to Read, Grep and Glob, for cost.
The owner kept the toolkit ones for protected areas because a reviewer with no shell cannot run a
command to check a finding. On one diff reviewed twice by both pairs
(PR 587 at `a64b117b`, `code-reviewer` and `silent-failure-hunter`, all on Opus), `meter.py` gave a
first turn of about 11,900 tokens per read-only reviewer against about 39,000 per toolkit one.* The
original decision: the `pr-review-toolkit` reviewers are not ours, and they hold
Bash and Edit. The diff-review rule in each prompt forbids git commands and file edits, and
`model-routing.md:39-42` calls that rule "the only safeguard, an accepted risk".
`_shared/references/subagent-brief.md`, "What the brief cannot do", says a worker briefed a third time should move
to `.claude/agents/` with a `tools:` allowlist. At the time, the same file stated the risk ("an
accepted risk; prose is the whole safeguard") and held the rule itself; the diff-review rule now
lives in `subagent-brief-read-only.md`, "The diff-review rule". Issue #444
records that the cost was already accepted in #426. Keeping it is fine because the dispatching phase hands each reviewer a diff file outside the working tree
(`model-routing.md:39-41`), so the reviewer has no reason to run git at all.

**The merge prompt keeps naming `ALLOW_PR_MERGE=1`.** When a merge is the only reason to ask, the
prompt tells the reader to prefix that one command (`ask-destructive-git.py:1200-1204`). The prefix
is scoped: it counts only when it heads the merge's own simple command, and a later segment or
quoted text cannot authorize an earlier merge (`ask-destructive-git.py:766-781`). It also drops
only the merge reason, so a force-push in the same command still asks
(`ask-destructive-git.py:1163-1176`). The accepted weakness: the agent being guarded can type the
prefix. The hint makes that easier. The owner chose to keep the hint over honouring only a launch-time
setting, which would also have changed `chain-merge.md`.

**Commands inside backticks or `"$(...)"` stay invisible to `ask-destructive-git`.** The guard
scans the command after `strip_quoted_spans` has blanked every quoted and backtick span
(`ask-destructive-git.py:897`; `_dispatch_lib.py:484-525`, since moved to `_shell_text.py`). A command inside such a span is blanked
with it. An unquoted `$(...)` is not blanked, so it is still scanned. The accepted weakness: a
`gh pr merge` or a `git push --no-verify` inside backticks or inside a double-quoted `$(...)` runs
with no ask. The owner decided to leave it. No incident count
is known.

**`pushd` and `Set-Location` stay unblocked.** `block-cd-in-bash` leaves `pushd`/`popd` and
PowerShell's location cmdlets alone (`block-cd-in-bash.py:17-18`, `:88-90`). `CLAUDE.md` names
`Push-Location` for running a worktree's checks (`CLAUDE.md:66-67`), and the guard's comment calls
its paired form with `Pop-Location` the way to do it (`block-cd-in-bash.py:88-90`). A
guard that tells paired from unpaired is fragile, so none was added. The accepted risk: an
unpaired one moves the session to another folder for every later command. No incident count is
known.

**No expected-skip table and no `CLA_REQUIRE_CONSISTENCY` canary.** The control stays what
`CLAUDE.md` says: trust a parallel run only when its pass and skip counts match a serial run of
the same code. A higher skip count is how a dropped area shows. The cost: that check is a human
step, not a failure.

One more item, mutation batches for the `warn-*` hooks, stays opt-in under the 2026-10-14 decision
(see "Mutation testing is opt-in" above).

### The guard dispatchers never exit non-zero to report a failed guard

`hooks/_dispatch_lib.py`'s docstring once told the dispatchers to exit with a code other than 0 or
2 whenever a guard failed, so Claude Code would print its `<hook> hook error` notice. Neither
dispatcher ever did, and the docstring was corrected to match them: a non-zero exit makes Claude
Code discard the hook's stdout, which turns a pending `ask` into an allow, and it shows only the
first line of the merged stderr. A comment in each dispatcher then went on citing the deleted
requirement for a release, so both carried a copy of this story until the dispatchers were merged
into one shared loop (change `one-dispatcher`). What they do instead: exit 0, report a failed
warning guard as `additionalContext`, and turn a failed enforcing guard into an `ask`, the one
channel that reaches the user and costs nothing when the call was fine.

### Releasing: the history behind the rules

The never-move-a-tag rule, the no-local-marketplace rule, and why a release is a five-file edit
are each told in [the release and distribution history](history.md).

### Shipped files cite no tracker numbers

`check_no_project_tokens.py` check (e) fails a shipped file that cites this repo's issue or PR
number: the number opens nothing in the repo that installs the plugin. Measured with that check's
pattern over the tree before the rewrite (`check_no_project_tokens.py`, then shipped under `skills/_shared/scripts/`,
2026-11-19): 33 citing lines in 16 files, 20 of them outside the guard hooks. The sentences now state
the lesson; the numbers they carried, for anyone who needs the tracker entry:

- Chain stalls with nothing in flight (the idle-turn rule in `multi-pr`, `multi-lite`,
  `multi-spec`): issue 130, a chain that lost about 4.5 hours with 4 of 6 changes unstarted.
- Blockers filed as issues and bounded retries (`multi-pr`): issues 284 and 287. Prompts for
  force-style git mid-chain: issue 281.
- Carried obligations and `--inherits` (`multi-pr`, `spec-to-pr`): issues 98, 100 and 102.
  Cite-drift recheck: issue 272.
- Post-check and the withdrawn ticked-task scan (`spec-to-pr`): issues 111 and 105. Sweep that
  reported zero stale references over 9 real hits: issue 279.
- Review-fix weight worked case (`lite-pr`): PR 186. Stale cross-references between sibling
  changes (`multi-spec`): PR 119.
- Annotate server connection-reset race: issue 187. Fact-path checker anchoring: issues 52 and 53,
  PR 158. Hook wiring rationale moved into `probe-python.sh`: issue 254.
- Still cited in the guard hooks, to be rewritten there: issues 123, 184, 218, 220, 221, 236, 398,
  PR 64, PR 231 and the regex-cost fix 526.

### The rule ledger lists protected-area rules only

**What it was.** From 2026-11-18, `docs/rule-ledger.md` held one entry for every whole-word `never`,
`always`, `must` or `mustn't` in the shipped prose. Each entry carried a verdict (`keep`, `guidance`,
`remove?`, `not-a-rule`) and an exact fragment of the shipped line. `test_rule_ledger.py` failed when
a keyword sat outside every fragment, or when a fragment no longer occurred exactly once in its file.

**The guidance that changed it.** Anthropic's prompting guide for its newest models
(platform.claude.com, "Prompting Claude Fable 5.2", read again 2026-12-16) says, under "Keep caution
from piling up": "The model treats an instruction that contains 'never' as absolute." It advises
writing the exception and the responsibility into the rule ("ask for approval before deleting files"
rather than "never delete files"). Under "Review prompts and harnesses designed for earlier models"
it says: "delete cautions whose reason no longer holds, and rewrite absolute rules with their scope
and reason."

**The audit finding, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`ledger-rework`). The ledger held 682 entries: 457 `keep`, 64 `guidance` and 161 `not-a-rule`.
Almost a quarter of it recorded words that were not instructions at all ("a check that has never
been seen to fail proves nothing"). The keyword scan also pushed the wrong way. Rewording a rule from
"never X" to "do X only when Y, because Z", which is what the guidance asks for, meant editing or
deleting a ledger entry whose fragment was an exact quote. Keeping the bare keyword cost nothing.
So the check rewarded keeping an absolute over giving it its scope and reason.

**The owner decision, 2026-12-16.** The ledger lists only rules that guard a protected area: one
line each, with the area and the origin. The rule's reason lives in the shipped sentence itself.
The summary describes the rule rather than quoting it, so a rewording breaks nothing. The test checks
only the shape: real files, protected areas, an origin on every line. The 161 `not-a-rule` and 64
`guidance` entries were removed. The 27 `keep` entries whose origin says `none found` (in full or in
part) were reviewed, and all guard a protected area, so all stayed. Where one rule had been split
across several fragments, or the same rule was copied into several prompts of one file, the entries
were merged: 457 `keep` entries became 443 lines, under 78 file headings instead of 90. Counted
by splitting each `- ` line under a `## ` heading on ` | ` and tallying the first field, over the
ledger before the change (commit 43ec5fa6) and after it.

### Prose diffs are high risk only when they touch a protected rule

**The old rule.** The risk-sized-review change (2026-10-11) made every prose-dominant diff high
risk, with `plugin-dev:skill-reviewer` on Opus beside the two bug-hunters. Its reasoning lived in
`model-routing.md` under "Artifact-class override": the routing table tiers by reviewer archetype
(bug-hunters on Opus because a missed bug ships, rubric-appliers on Sonnet because the rubric
carries the judgment), and that split assumes the artifact is code. In this plugin a `SKILL.md` edit
ships like code and nothing compiles it, so the skill reviewer held the place `code-reviewer` holds
for a Python diff. The signal list also named "changes to agent instructions" outright.

**The owner decision, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`economy-and-output-style`). A prose diff is high risk only when it touches a protected-area rule, a
guard hook, a checker or an agent definition. Other skill prose takes the low-risk docs row.
"Unsure means high" stays. The skill reviewer still joins a high-risk prose-dominant diff. The
prompt-diet batch rewrites most shipped skills, and under the old rule every one of those PRs would
have paid for three Opus reviewers whatever it touched.

**Before and after on the last ten merged PRs** (`gh pr list --state merged --limit 10`, files from
`gh pr diff <n> --name-only`, 2026-12-16):

| PR | Old | New | Deciding file |
|---|---|---|---|
| #601 rule ledger | high (checker; CLAUDE.md) | high | `plugin-tests/sweep/docs/test_rule_ledger.py` (checker) |
| #600 decisions file | low, docs | low, docs | `cla.io/decisions/prompt-diet-2026-12-16.md` |
| #599 TODO note | low, docs | low, docs | `TODO.md` |
| #598 setup refresh | high (agent instructions) | high | `.claude/rules/cla-economy.md` (states protected rules) |
| #597 release 2.7.0 | high (CLAUDE.md is agent instructions) | low, code | `CLAUDE.md` (release line only); manifests |
| #596 stale counts | low, docs | low, docs | `DEVELOPER-GUIDE.md`, `README.md` |
| #595 docs sweep | high (checkers; CLAUDE.md) | high | `plugin-tests/sweep/docs/*` (checkers moved) |
| #594 token checker | high (checker; skills) | high | `plugin-tests/scripts/check_no_project_tokens.py` |
| #593 opt-in style | high (checker; output style) | high | `.claude/skills/release/scripts/check_shipped_tree.py` |
| #592 guard logging | high (guard hooks) | high | `.claude/plugins/cla/hooks/*` |

Only #601 and #600 carry a `Risk:` line; the other "old" levels apply the old rule to the file list.
One PR in ten moves. The batch the decision was made for, skill-prose diets, is where it moves most.

### The output style: guidance in plain prose, a default recap, a question only when one is pending

**The old rules.** `output-styles/CLA.md` set sentence mechanics as rules: one instruction per
sentence, "a dash, colon, or parenthetical does not end a sentence", find and split the longest
sentence before sending, active voice and simple tenses. It required a three-line recap ending in a
`[y/n]` on every piece of interactive work, and listed what to delete and what to keep as two lists
with a rule for when they collide.

**The guidance and the decision, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`economy-and-output-style`). The audit read Anthropic's prompting guidance for its newest models:
rigid style rules make prose choppy, and absolute rules should carry their scope and reason. The
owner decided: plain-prose guidance replaces the sentence rules; the closing recap is a default; a
`[y/n]` appears only when a decision is actually pending. At the end of an autonomous run the
reflexive next-step question is dropped, because it waits on a reader who is not there; a pending
decision or an irreversible action awaiting the owner is still asked (review of PR #602). The `[y/n]`-naming and bare-"y" rules came
from issues #448 and #449 (PR #450) and stay, now with their reasons in the sentence. "Never skip a
verification step" became "report each verification step you ran and name any required check you
did not run, with why", in `CLA.md` and `COPILOT.md` alike: the old wording read as an instruction to
run more checks, which the newest models already over-do, and the second half keeps a skipped check
from going unmentioned.
`COPILOT.md` now asks questions in plain text, with the options, their effects and a recommended
pick, as every skill will.

### Economy rules 7 and 12: the debris snapshot and `gh pr checks` in a repo with no CI

Rule 12 told an orchestrator to run `gh pr checks` to learn whether a PR is green. In a repo with
no CI there are no checks, so the command reports nothing (this repo's `TODO.md` recorded the gap).
The rule keeps `gh pr checks`, read with care: "no checks reported" may only mean none have
registered yet just after a push, so it waits once and queries again; still none means no CI runs
for that PR; any other error leaves the state unknown, never green. `gh pr view` still answers
open or merged. Rule 7's debris snapshot said "when you run the tests", which read as every run;
it now runs around the last test run on the final commit, and a re-run after a review fix takes
its own snapshot. Owner decision 2026-12-16, same decisions file, narrowed
in the review of PR #602.

### Shared references: rules stated once, stories moved here

**The decision, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`shared-references-diet`). Anthropic's prompting guidance for its newest models says instructions
written for earlier models can raise cost or stop having an effect, that an absolute rule should
carry its scope and reason, that a caution whose reason no longer holds should go, and that an
instruction that only re-checks makes the model over-verify. The item cut `_shared/references` by
measurement (`measure_load.py`'s `count_words`, before and after in the PR body) and moved each
dated story behind a shared rule here, under a heading naming the rule. What moved where:

- `skill-authoring.md` left the shipped plugin for `docs/skill-authoring.md`: no skill read it at
  runtime, and its rules guide this repo's own authors. Its ledger lines went with it, since the
  ledger lists shipped rules only.
- `past-offenses.md` (the enforcement-tier vocabulary) merged into
  `spec-to-pr/references/design-tradeoffs.md`, the one file read when revising a skill.
- The `git add -A` rule is stated once, with both reasons, in `bash-discipline.md`; `ship.md`,
  `conflict-resolution.md`, `spec-to-pr`, `multi-pr`, `multi-lite` and `multi-spec` point to it.
- The read-only block for a dispatched agent is kept once, in `subagent-brief-read-only.md` (the
  rest of the brief's slot 3).
  `review-change`'s three agent prompts inject it. The diff-review sentence is the exception: it
  stays verbatim in `lite-pr` Review and `spec-to-pr`'s `revise.md`, because for a reviewer that
  holds Bash and Edit it is the only restraint, and a skill keeps its own load-bearing rule inline.
  `test_reviewer_dispatch.py` holds each copy equal to the shared one.
- `bash-discipline.md`'s conflict section moved into `conflict-resolution.md`, which already held the
  side table and the marker reading. Two parts it held alone moved with it: the staged-diff check
  before `--continue`, and the cherry-pick row (the old table lumped cherry-pick with rebase, but
  in a cherry-pick `--ours` is the current branch). The bash-discipline section is now a pointer.
- The `${CLAUDE_PLUGIN_ROOT}` short form in each skill was shortened; the full rule stays in
  `plugin-root.md`, and the short form keeps its reason and both ways to find the root (the
  skill's base directory, or any plugin file already read), because a skill needs it before it
  opens any reference.

### spec-to-pr and multi-pr: rules stated once, stories moved here

**The decision, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`spec-to-pr-multi-pr-diet`), on the same guidance as the shared-references item above. Each rule the
two skills stated in several places is now stated once, with its reason, and the other places point
to it: the "changed paths" recipe (Implement; Test reuses it), the merge line (`handoff.md` §4), the
PR-body mirror and the three Deferred subsections (`handoff.md`), the `openspec validate --specs`
outcomes (`archive.md`; multi-pr's step 4b points there), the base-drift honesty line, "a blocking
finding never exits unaddressed or silently evaporates", the defect-gone evidence rule, and
multi-pr's merge rule, resume rules and `-D` rule. What left the shipped text, and why:

- **Capability overlap (discover-and-gate.md, the overlap matrix).** Measured on one batch in a repo
  consuming the plugin: change 4 hit it twice. Its delta would have deleted an exception clause a
  sibling had just merged into one capability, and two scenarios plus an ownership record from
  another. It was caught only because that change's own task list happened to warn, which is luck,
  not a check. The matrix rule stays; the story is here.
- **Shared-state edge (discover-and-gate.md 1b).** Measured on a six-change chain in a consuming
  repo: change 1 was listed `depends_on: []` and no sibling named it, so the confirmed policy
  pointed at leaving its PR open. Its migration was already applied and checksummed on the shared
  development database, and a guard comparing database state against the working tree fails hard
  when the database has applied a migration whose file is absent from the branch, so the next five
  changes would each have failed a gate that had nothing to do with their own work. The
  orchestrator caught it by reasoning mid-chain; nothing in Phase 1 asked. Why the edge is still
  established under both autonomy modes: an unattended run is where it was measured to cost the most.
- **Bounded-window autonomy.** A real shape, seen on two separate chains: the user answers the gate
  live, then leaves and expects the run to finish. The rule (no mid-chain question outside the
  closed blocker list once they leave) stays in `discover-and-gate.md`.
- **Full-severity policy.** It was the earlier default. A real run once needed it mid-flight, which
  then meant a retroactive follow-up PR against an already-merged change; that is why the gate still
  offers it.
- **Step 4b, the live-spec validation before a merge.** Placement is the point: spec-to-pr's own
  Archive already validated at its commit, so 4b covers what comes after it returns, step 4's fix
  rounds and any hand-resolved conflict in a materialized spec. The measured instance was a
  hand-filled TBD `## Purpose`, with no delta involved.
- **The halt enumeration.** Phase 4 never runs on a halt, so a bare "change 3 failed because X"
  leaves the reader to work out what happened to the other changes; a partially applied chain then
  reads as a cleanly stopped one. The rule keeps that reason in one line.
- **"Prefer landing on the still-open PR"** (change-loop step 4) was dropped: step 4 already lands
  the fix on the same branch, so the preference only repeated it.
- **Revise's `Workflow` script.** The opted-in fan-out keeps a three-line script (dispatch, drop
  `no_diff`, merge) plus a prose description of the schema and the deduplication; the longer worked
  script repeated what the description says.
- **spec-to-pr's openspec CLI subcommand list** was cut to the one fact a run needs (there is no
  `openspec apply` subcommand; apply is a skill), since the full list goes stale with each CLI
  release.
- **archive.md's "No re-review" section** became one closing sentence of §3 (the archive commit is
  not re-reviewed: Revise's cap is spent, and the archive is mechanical), since no other file states
  it for the archive commit; `handoff.md` §6 states the same only for the run-log commit.

### lite-pr, multi-lite, multi-spec and review-change: rules stated once, stories moved here

**The decision, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`lite-pr-family-diet`), on the same guidance as the two items above. lite-pr's stop list is stated
once, in Autonomy; its Scope and "does not do" sections went (the intro and Review step 4 hold
their rules). multi-lite's and multi-spec's "does not do" and resume sections became one place
each (`candidate-loop.md` step 2 and "Resuming"; multi-spec's Resume section). review-change's
dispatch prompts take their shared lines (the complete-text line, the `[Open]` line, the
hidden-claims check) from one definition each. What left the shipped text, and why:

- **lite-pr's fix-weight line (`review-fix-weight.md`, deleted).** Worked case: a guard hook gained
  a detection rule. The feature commit (`0d409fa`, 474 insertions) was reviewed by three agents,
  who returned five criticals; the fix commit (`e57902d`, 590 insertions) went through the mutation
  gate with both suites green, and the run reported review complete. Nobody had read the fix
  commit, which was larger than the reviewed one. Reviewing it found five more criticals, one
  predating the PR and silently disarming two unrelated guards. Review step 5 keeps the rule: name
  both sizes, say so when there is no fix commit, and flag hardest a fix near the size of the
  change. It adds no review round.
- **The Measured-by blank line.** Measured on a controlled pair: a blank line before the
  attribution lines took three written `Measured-by:` trailers to 0 parsed, and `git log --grep`
  does not notice, because it scans the whole message. `ship_check.py trailers` holds the
  comparison; `measured-by.md` keeps the check.
- **A guard with no failing test.** This repo has shipped a guard whose only test would have passed
  had the function returned nothing at all, which is why `regression-test-first.md` asks for the
  test to go red against the unfixed code, or for a non-vacuity test.
- **The decisions file is committed.** An untracked decisions doc destroyed in an `rm -rf`
  worktree-junction incident had to be reconstructed by hand and only then committed; that is why
  `cla.io/decisions/*` is committed and the multi-spec plan file sits beside it.
- **multi-lite's run log.** `phase4-and-log.md` used to also append to
  `cla.io/retro/multi-lite-runs.jsonl`. That ledger held 4 records across five repos and no skill
  read it, so it was deleted with two other unread chain ledgers.
- **review-gate.md's `B1` label.** The batch-only check was first labelled `0j`, collided with the
  checklist's own `0j`, moved to `0m`, which was the next label the checklist would take. An
  orchestrator that already ran the checklist's check of that name reads "add it" as done and skips
  the one check the batch gate exists for, so the label sits outside the `0[a-z]` namespace.
- **lite-pr Review's self-read step.** It used to re-read each fix's diff and grep the same file for
  other reads of the input the fix guarded, with the reason that a vaguer "check sibling instances"
  prompt is easy to satisfy without grepping. The re-read half only re-checked the fix and went;
  the sibling grep widens the fix, so it stays as one sentence in Review step 1.
- **The batch gate's precedent.** One real follow-up commit fixed a stale cross-reference between
  two changes of one batch six times over: a rescoped change left a sibling's caveat describing the
  old model.

### The fourteen smaller skills: rules stated once, stories moved here

**The decision, 2026-12-16** (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`small-skills-diet`), on the same guidance as the three items above. Each rule these skills stated in
several places is now stated once, with its reason: cla-setup's never-clobber contract (its
Non-goals list and item 7a's instruction-file line folded into it), annotate's
document-never-written rule (the intro, with the hash test), feedback's ownership of `notes.md`,
and checkpoint's two "not" lists. What left the shipped text, and why:

- **diagnose's origin story.** The intro said why the skill exists (feedback withholds `Edit` and
  `Bash`; the Test phases bound how many fixes a red gate gets, not how it reasons). That is
  context, not a step; the skill keeps one sentence on the plausible edit it stops.
- **The debug-tag lockstep.** Why the tag lives in three files (Ship's scan catches a tag leaked by
  an interrupted run; the hook asks before a commit) is a maintainer's concern, so it moved to
  DEVELOPER-GUIDE §11. The skill keeps the rule and the three homes in one line.
- **shape-decision's model signal, quote ceremony and second cold check.** The signal asked the user
  to switch model mid-run. It was cut as low-value prose, and the trade-off is accepted:
  shape-decision now runs at the session's model, since the escalate-up rule in `model-routing.md`
  does not cover it. The evidence rule stays one sentence (a quoted fragment, or the axis is Partial); the rules on
  ranges, bare question numbers and multi-axis Noted lines, and the cold check's second pass, went.
- **new-worktree's history.** The "verified live" story of `$CLAUDE_PROJECT_DIR` and
  `--show-toplevel` became the conclusion it supports (use `--git-common-dir`), and the
  `git reflog`/`git fsck` recovery tip went. The copy-before-delete line stays: it guards the
  user's work.
- **codify-learnings' failure prompts**, fifteen merged into eight: platform divergence and doc
  drift into "Blast radius", wrong distribution into "Silent failure", guessing at a cause into
  "Done without proof", asked or assumed wrongly into "Not asked for, or not asked", the unchecked
  agent into "Secondary source first", friction into "Pushback and friction".
- **report-upstream's "will not do" list** and **right-model's in-prompt reasoning keyword**: the
  first repeated the intro and step 1; the second named a mechanism the skill cannot check, which
  the docs change under it.
- **autopilot's Copilot section** moved to `autopilot/references/copilot.md`; project-review's
  model rationale and run-thin paragraph became pointers to `model-routing.md` and
  `runtime-rules.md`.

Kept against the decisions file, because each verifies a delegate's claim, widens a fix or confirms
a write to a user's file: codify-learnings' consent lines and the heading count around a
lessons-log archive move, save-permissions' read-back after the merge, and new-worktree's
copy-before-delete.

### The turn-liveness rule is written once

Each chain skill (`multi-pr`, `multi-lite`, `multi-spec`, `autopilot`, `spec-to-pr`) and each seam
between two units restated the whole rule: the same-message line, the pending-event test, "announcing
is not a mechanism", and the two legitimate turn ends. Issue #130 (a chain lost about 4.5 hours with
4 of 6 changes unstarted, because a turn ended on a status line) is why the rule exists, and the
seam is where it bites, because the reference holding the loop has been closed there. The diet keeps
the same-message line and a pointer at every skill and seam, and the full rule once in
`turn-liveness.md`; `test_orchestrators_state_turn_liveness.py` now pins that split. With questions
asked in plain text (below), a question to the user is a legitimate turn end: the user's reply is the
pending event that re-invokes the session. That made a question a second way to end a turn, so the
shared file limits it: a question goes out only for a blocker the skill names as the user's, since in
an unattended run it stops the run until the user returns.

### Questions to the user are asked in plain text

Owner decision, 2026-12-16 (same decisions file): no skill uses `AskUserQuestion`. A question names
the item, gives each option with its effect, and recommends one, one decision at a time. The reason
is `shape-decision/references/question-form.md`, "Asked in plain text": the tool's four-option
cap and short label slots cannot carry the pros, cons and recommendation a decision needs. The shared
rule is `runtime-rules.md` section 6; `precheck.md`, `turn-liveness.md` and `git_state.py`'s
docstring converted in this item, and each skill converts its own files in its own item.

### Escalate-up and the bug-hunters on Opus: the cost reasoning

`model-routing.md` stated its session-model branches three times and carried this rationale inline;
the rule is now one section ("Escalate-up rule (session below Opus)"). The reasoning it held: on a
session below Opus, a normal `spec-to-pr` run pays an extra `opus` dispatch for Propose authoring and
for each Agent-1-class review dispatch (plus a verdict second on RETHINK or a Critical-bearing FIX
FIRST) on every run, not occasionally; the alternative is a design review at the cheaper tier. On a
high-risk diff, `code-reviewer` and `silent-failure-hunter` run on `opus` because a cheaper model
emits more phantom findings (plausible but wrong bugs): each costs a verification read at the session
model and, if it slips triage, a misleading fix commit and a revert, which eats the saving, while a
missed bug there is costly. A low-risk diff accepts a Sonnet reviewer because a miss there is cheap.
The `routing.revise_findings_by_tier` telemetry is the standing check on that bet.

### A delegate's long gate runs in the foreground: the stalls behind the rule

`subagent-brief-returns.md`, "A gate that outlives your turn". In one chain four delegates backgrounded a long
gate and ended their turn; only one of the four ever returned again, and two returned a sentence
saying they were standing by for a completion notification that could not reach them, because a
dispatched agent's turn ending is its return. All four came from the same bait: when a long gate hits
the tool's own timeout, the error text recommends re-running in the background. Nothing the
orchestrator observes tells a gate run in the foreground from one backgrounded and summarised
plausibly, so the enforcement is the evidence requirement (`done` needs the gate's real output), and
the orchestrator classifies a return with no status token as `blocked`.

### A dispatched agent changes no repository state: the two losses

`subagent-brief-read-only.md`, the rest of the brief's slot 3. The forbidden git verbs split two ways. Moving HEAD (`checkout`, `switch`,
`branch`, `worktree add`) is recoverable: the orchestrator switches back. Overwriting or recording over
tracked files (`checkout -- <path>`, `restore`, `reset`, `commit`, `push`, a direct edit or revert) is
not: there is no reflog for content that was never committed, and the agent cannot see whether the
file held an hour of someone's work. `stash` does both. A review agent once ran `git checkout --`
over three files carrying about 344 uncommitted insertions and reported success; the work survived on
timing alone. A process the agent did not start, and a build or cache directory it did not create, are
a third kind: a resource the orchestrator is using.

### A dispatch that builds or fixes gets the editing block

Until 2026-12-18 every dispatch but a diff reviewer got the read-only block, builders included, and
that block says "edit or revert a file directly" is forbidden. A builder could edit only through a
slot-2 grant the block never mentioned, so every implement and fix brief contradicted itself: a
delegate that obeyed did nothing, and one that ignored it learned the block was optional, its revert
ban included. The shared-layer-tidy review raised it; the owner's decision split the rule. Readers
keep the read-only block. Builders and fixers get the editing block, which lifts only the edit ban,
and only for the files in the brief's scope, and keeps every other ban, the revert ban on its own
files included, since `git checkout --` on a file it edited also wipes what someone else left
uncommitted there. An earlier proposal, to reword the one block to "revert or discard uncommitted
content" for everyone, was turned down because it weakened what a reviewer is told.

### Gate tests: the incidents behind test-quality-gates.md

The rules in `test-quality-gates.md` each came from a case where a green run proved nothing. The
cases, kept here when the file was cut to its rules:

- **An alarm that cannot fire at its real volume.** Three shapes, measured in one six-change run in a
  repo consuming this plugin: a rate floor that required 200 samples in a job seeing 113–190 a night;
  a threshold derived from the share of items missing a *term* while the code it guarded counted
  missing *records*; and an alarm over a combined counter that would not see three of four terms
  retired (one category stops while the total stays in the thousands) and would also have fired on
  about half of all two-item batches, because only 30% of real items carried what it counted.
- **Planting decided three cases in one session**, each in about 60 seconds: a conformance gate that
  had silently stopped running (a planted project token left the suite green), an allowlist that
  accepted the shape it was written to reject (a planted dev asset scanned clean), and a non-vacuity
  check whose assertion was tautological (it hard-coded the value it derived). None was found by
  reading.
- **A killed mutant that pinned the bug**, in a consuming repo, 2026-08-31: an accessor computed a
  column offset conditionally, a mutant replaced it with the constant, and an assertion that two
  derived values were equal killed it. That equality was the defect; the constant was correct. A
  review agent reasoning from the type's stated invariant caught it later, not any gate.
- **A mirror test over the guard's source.** Extracting the comparison as a pure function and feeding
  it synthetic inputs immediately surfaced a real bug: a loop read a module-level constant instead of
  its own parameter, so the function ignored its first argument.
- **A guard copied from a sibling** printed `OK` with the forbidden import on line 2 of a file in the
  very tree its scope had been widened to cover; the fix matched the import's path tail instead of a
  prefix that held only for the original tree.
- **Planting blind to the input space.** On this plugin's destructive-git hook every plant was caught,
  and the hook matched three of the eight ways the operation can be spelled, because the plants came
  from the existing regex; one line of the tool's manual named the other five.
- **N rules × M constructs.** A guard whose rules were written per command went through three review
  rounds finding 5, 5 and 4 real bypasses, each after the first the same displacement shape, and came
  back clean of that class once a matrix replaced the case list.

### Reviewers report every defect, tagged; the caller filters

Owner decision, 2026-12-16 (`cla.io/decisions/prompt-diet-2026-12-16.md`, item
`reviewer-agents-recall`). The five diff reviewers (`code-reviewer`, `silent-failure-hunter`,
`comment-analyzer`, `pr-test-analyzer`, `type-design-analyzer`) were written precision-first: report
a finding only when it can be grounded, say nothing about a plausible defect ("worse than a miss"),
skip pre-existing problems, and in `comment-analyzer` "Critical is reserved", with most findings
pushed down to Important or Suggestion. Anthropic's prompting guidance for its newest models says
that telling a reviewer to report only high-severity or high-confidence findings makes it
under-report, and that the better shape is to let it report and filter downstream. So each reviewer
now reports every real defect it finds, each citing its line and tagged `confidence: grounded` or
`confidence: suspected`, plus `pre-existing` for one the change did not cause (definitions below).
The filter is stated once, in
`_shared/references/blocking-findings.md`, "Grounded, suspected and pre-existing": only a grounded
finding that is not pre-existing can block a merge or count as blocking in a fix round; the rest go
to the report or `TODO.md` with their tags. Two rules keep the protected areas whole. The
orchestrator itself (never the filter agent, which reads no files) opens the cited code for each
suspected or pre-existing finding that names a protected area, and each suspected Critical, and a
confirmed one blocks. A finding with no tag, or an unknown tag value, counts as grounded, because a
protected-area change is reviewed by the `pr-review-toolkit` agents, which do not use these tags,
and dropping their findings as unconfirmed would open exactly the gap the filter guards.

Round 1 of the item's own review sharpened two definitions. The first draft called a defect
pre-existing when it "sits in code the change did not introduce": a location test. But the reviewers'
checklists ask for exactly the breaks a change causes elsewhere (a caller now broken, code relying on
a loosened check, a comment left stale), and those sit in untouched lines, so they would have been
tagged pre-existing and stopped blocking. Pre-existing now means reachable the same way on the base
revision; a defect the change causes, exposes or makes worse is not, in any line. And "grounded"
meant "you read the code that shows it", which two reviewers could apply differently; it now means
the reviewer cited the line and traced the failing input or path through code it read, and any
assumption about unread code or runtime behaviour makes the finding suspected. The same round
added the fail-safe for an unknown tag value and the rule that every non-blocking finding is
recorded with its tags, since a suspected Critical had been written nowhere. The before/after
comparison on real PR diffs is the owner gate on this item and is recorded in its PR.

The same item calmed `doc-sweeper` and `fact-gatherer`, whose contracts were written in capitals
("MUST", "worthless", "this is your entire value"), and gave each rule its reason instead. The
zero-files rule in `doc-sweeper` keeps its origin here: a sweep once reported zero hits over a
surface it had not searched, because a supplied glob matched no file and was skipped in silence.
That is why an unresolved path is named in the footer.
