# Changelog

Notable changes to the CLA plugin, by release tag. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[semantic versioning](https://semver.org/) as `CLAUDE.md` defines it for this plugin. Entries link
the pull request that made them. Releases before 2.0.0 are in the git tags;
[docs/history.md](docs/history.md) tells the background.

## [Unreleased]

### Added

- **A chain warns about a missing spec proof before each merge** (#662). In a repo with an `openspec/`
  folder, `multi-lite`, `multi-pr` and `autopilot` run `check_spec_proof.py` after the test gate. A
  problem, or a check that could not run, goes in the last report and the merge goes on. A single run's
  `--merge` still leaves the pull request open, and now compares with the pull request's own base branch,
  so a default branch the checker cannot find no longer passes unchecked.

### Fixed

- **`ask-destructive-git` sees four spellings it missed** (#684). A force flag with a redirection glued on
  (`git push -f>log`, `git branch -D>log`) now asks. So does a wrapped command with a redirection after
  it (`bash -c "git clean -fd" 2>&1`), whose target was read as the only path to check. The other guards
  no longer read such a target as part of the wrapped command either. On Windows, a file under a Git Bash
  mount other than a drive (`git checkout -- /tmp/repo/f.txt`) asks when it does not exist as written, and
  so does a `git -C` directory that holds a cmd loop variable (`%i/..`). `git push > $LOG` no longer asks:
  the log's name was read as a flag the guard could not resolve.
- **`/cla:cla-setup` seeds the current `manual:` form for scenario-level proof** (#688). The seeded rule
  asked for `manual: <heading>: <reason>`, which `check_spec_proof.py` answers with a note. It now asks for
  `manual: <spec> / <heading>: <reason>`. Run `/cla:cla-setup` again to be offered the new wording.
- **The ship step writes a commit message with trailers to a file** (#691). It passed them in a multi-line
  `-m`, which `guard-bash-text` warns about and the permission allowlist does not match.

## [2.10.0] — 2026-12-30

Not shipped: `/release` works from a Claude Code cloud session. It reaches GitHub through `gh api`, and
a GitHub Action checks the release commit and publishes its tag.

Not shipped: a full gate run now fails when its skip count differs from the number pinned for the
platform in `plugin-tests/expected-skips.json`, and prints a `gate line:`; `/release` refuses without
one such line from Linux and one from Windows for the commit being released. Timing limits in the hook
tests scale on a slow machine. The mutation batches for consistency tests and the old `cla.io/audits/`
are deleted. The `ask-destructive-git` known-miss list now lives once, in the plugin README.

No prompt changes: the rules of `ask-destructive-git` are now one module per verb family instead of one
1,400-line file.

Not shipped: the lite path's requirements have their own spec, `lite-change-workflow`, moved word for
word out of `change-workflow`.

### Added

- **`lite-pr` leaves a run record, and runs record their time and tokens** (#689). Each `/cla:lite-pr` run
  that opens a pull request adds one counts-only line to `cla.io/retro/lite-pr-runs.jsonl`, committed
  on that pull request's branch. Records of `lite-pr` and `spec-to-pr` can now carry a start time, from
  which the writer works out the wall minutes, and token counts by source; a count that is not
  available is left out, never estimated. `/cla:spec-to-pr-retro` reports both, with a short summary of
  the lite runs. Older records stay valid. Run `/cla:cla-setup` again to create the new ledger. Two
  lite pull requests open at once can conflict on the ledger's last line: keep both lines.
- **`--merge` merges a single run's pull request.** With it, `/cla:lite-pr` and `/cla:spec-to-pr`
  squash-merge the pull request they opened and delete its branch on GitHub, but only after a clean
  run, a full test gate on the final commit and the head checks a chain makes. You still answer the
  merge prompt, and the step refuses when `ALLOW_PR_MERGE` or `ALLOW_DESTRUCTIVE_GIT` is set in the
  session. Anything that fails, or cannot be checked, leaves the pull request open with the
  reason. It is refused together with `--unattended`, and without it neither skill merges. `lite-pr`
  now also reads its flags after the description, not only before it. Not yet exercised on a real
  merge.
- **A push from a clone with no `pre-push` hook says so.** The plugin's `pre-push` hook is the only
  thing that refuses a push to the default branch or a tag rewrite, and a plugin cannot install it.
  `ask-destructive-git` now tells the agent on each push from a clone that has no `pre-push` hook git
  would run. It is a note, never a prompt, and a clone with a `pre-push` of its own gets none.

### Changed

- **The economy rules every session loads are under a third of their old size** (#687): 12,490 bytes
  before, 3,593 now, by `wc -c`.
  `/cla:cla-setup` now writes two files. `.claude/rules/cla-economy.md`, which loads into every session
  and subagent, keeps model by task and the quality floor. The orchestration cost rules, the
  review-sizing table and the implementer table moved to `.claude/cla-orchestration.md`, which an agent
  reads only before it dispatches agents, opens a pull request or sizes its review, or runs parallel test suites
  (an implementer reads just its debris rule, before its final test run).
  A read-only reviewer no longer pays for rules only an orchestrator uses. To pick it up, run
  `/cla:cla-setup` again: that run replaces the old long file.
- **A plain "take this change to a PR" starts `lite-pr`.** It is the documented default, but the
  phrase belonged to `spec-to-pr`, so an unqualified request loaded the full path. `spec-to-pr` now
  answers to "take this OpenSpec change to a PR". `diagnose` no longer triggers on the bare words
  "bug", "regression" and "flaky", which pulled "fix this bug" away from `lite-pr`. `multi-lite` and
  `multi-pr` list no spoken trigger: only their typed command starts them.
- **The chain cleanup reference moved** from `multi-pr/references/` to `_shared/references/cleanup.md`,
  since four skills read it. `_shared/README.md` records the files that stay with their owner.
- **The feedback inbox `cla-setup` seeds is titled "Feedback notes"**, not "App experience notes". An
  existing inbox is left as it is.

### Fixed

- **`spec-to-pr` tests a Markdown-only change the gate reads.** It decided what skips the test gate by
  a `src` folder or a suffix list, while `lite-pr` also sent a docs file the gate checks to the gate.
  Both now read one definition, `_shared/references/source-affecting.md`: every path not clearly docs
  is tested, whatever its suffix.
- **`shape-decision` no longer promises that nothing is written before the yes.** It writes a settled
  term to `cla.io/terminology.md` at once, and now says so beside the promise about the decision file.
- **`new-worktree`'s env-file step named an `<app-dir>` it never defined.** The command runs at the new
  worktree's root and needs none.
- **`block-cd-in-bash` blocks a `cd` with no target.** `cd` alone, `cd;ls`, `cd&&ls` and `cd&` passed,
  because the guard looked for a target after the word. A bare `cd` goes to the home directory and
  persists like any other.
- **A delete through `..` asks, as a write there does.** `guard-bash-text` asked before `mkdir ../x`
  but not before `rm -rf ../x`. Its ask now also covers `rm`, `rmdir`, `unlink`, `touch`, the
  destination of `ln` and `rsync`, and PowerShell's delete and write cmdlets, whose `..\x` paths are
  now read as paths.
- **`ask-destructive-git` reads a flag after a PowerShell line break or a redirection.** A `--force`,
  `--hard` or `-D` on the line after a backtick in the PowerShell tool, or after `2>&1`, `<&-` or
  `&>log`, was never read, so the command ran with no prompt.
- **A block guard that fails inside asks.** `guard-bash-text` and `block-dishonest-commit` turned an
  internal error into a silent allow. The error now reaches the dispatcher, which asks.
- **The guard firing log is capped.** Past 1 MB it becomes `firings.log.1` and a new one starts, and
  nothing is written through a linked `cla.io` or `guard-log` folder.

## [2.9.0] — 2026-12-29

### Added

- **`pr_checks.py` gives one verdict on a commit's remote checks.** It reads check runs and commit
  statuses over REST, waits up to `--wait` seconds, and says passed, failed, still pending or could not
  check. A commit with no checks passes.
- **`chain_check.py after-merge --merge-response <file>` follows a background merge** to its result, for
  up to 90 seconds, so a chain never counts a merge GitHub has only accepted.

### Changed

- **The skills reach GitHub only through commands a Claude Code cloud session answers.** Opening,
  reading, editing and commenting on a pull request or an issue goes through `gh api`, from one shared
  reference, on the repository and host `gh` resolves. `gh pr`, `gh issue` and `gh repo` are refused
  there (`gh pr diff` works), so `/cla:lite-pr` could not open its pull request and Archive could not
  check that its commit arrived. `/cla:lite-pr` now commits, pushes and opens the pull request itself.
  Handoff prints the pull request's link beside the merge command.
- **A chain merges through `gh api`, at the commit it checked.** It uses the merge queue where the base
  branch requires one, and deletes the branch only after the merge is confirmed. It no longer merges a
  pull request that is behind a base whose rules want it up to date, and a refusal by GitHub ends
  merging for the run. The final report names each branch left behind.
- **`/cla:report-upstream` prints the report where the session may not file it,** with the target's link,
  and finds that out before it asks you to approve posting.
- **A lookup that failed is reported as "could not check", never as "none found",** and a pull request,
  issue or comment whose answer was lost is looked for before anything is sent again.
- **To get all of it:** rerun `/cla:cla-setup`, which replaces the economy rules file, and copy
  the `pre-push` hook into each clone again, for the new command in its advice.

### Fixed

- **The scripts work where GitHub answers only REST calls.** `probe_state.py`, `chain_check.py` and the
  stacked pull request warning called `gh pr` and `gh repo`, which use GraphQL, and a cloud session
  refuses those. They now share one reader over `gh api`, which also works through a `gh.cmd` shim.
- **A resume stops when GitHub cannot be checked.** The probe read a refused call as "no pull request",
  so a resumed run could open a second one. It now exits 2 with the reason and prints no state.
- **A resume finds only the branch's own pull request**, one from a fork included, and
  prefers the open one over an earlier closed one.
- **The stacked pull request warning sees a branch deleted through `gh api`**, and says so when it could
  not check instead of staying silent. All its calls together end within 8 seconds.

- **The merge guard sees a merge made through `gh api`.** A `PUT` to `pulls/N/merge`, `merge-async` or
  a cloud session's `ccr/auto_merge` ran without a prompt, and so did a GraphQL `mergePullRequest`,
  `enablePullRequestAutoMerge` or `enqueuePullRequest`. Each now asks, in the spellings of
  the method and the route that `gh` accepts, and `ALLOW_PR_MERGE=1` covers each as it does `gh pr merge`. A route that is wholly a
  variable, and a query from a file, a variable or standard input, still pass.
- **A pull request or issue body sent through `gh api` is read as a `gh pr create` body.** One that only
  mentions a destructive command in a quoted heredoc no longer asks, and a multi-line inline one warns
  to use `-F body=@<file>`.
- **A long line of `gh` words can no longer outlast the guard.** The `gh pr merge` check read the rest
  of the line again for every `gh` on it, so a long enough command ran past the hook's time limit and
  went through unchecked. A long run of backslashes on the line did the same.

- **An apostrophe in a message no longer hides the command after it.** In
  `gh pr comment 27 --body "It's ready" && gh pr merge 27 --subject 'x'` the guards paired the
  apostrophe with the quote before `x` and took the merge for quoted text, so no guard saw it. An
  apostrophe in a comment, a heredoc or a PowerShell here-string, and an escaped quote, did the same,
  and so did a string inside a quoted `$(...)`, as in `out="$(cd "$HOME" && git push --force)"`.
  The guards now also read such a command with its quotes paired as the shell pairs them.

## [2.8.3] — 2026-12-24

### Fixed

- **The `pre-push` hook reads a local ref that contains spaces.** `git push origin 'HEAD^{/fix the
  bug}:refs/heads/main'` went through, because the hook split git's line from the front and took a
  word of the local ref for the target; a tag could be moved the same way. It now reads the line from
  its end, and refuses a line without its object names or a full remote ref. The hook is a copy in each
  clone, so install it again to get this.
- **The destructive-git guard asks when its check could not run.** On a slow machine the git calls
  behind the rebase, rebasing `git pull`, `switch -C`/`checkout -B` and merging-switch checks ran
  out of time, and the guard then let the command through without a word, a rebase of pushed commits
  included. It now asks, and says that the check could not run and why. A `checkout`, `restore`,
  `switch -f` or `clean` whose check could not run already asked, but claimed it had found
  uncommitted work; it now says it could not look. A command in a directory the guard cannot find
  (one made earlier in the same command, or a `-C` path with a `$`, a backtick or a leading `~`, such
  as `git -C "$REPO/.."`) counts as a check that could not run, for these and for `git stash`, so it
  asks and names the directory. The time limits are unchanged.
- **The destructive-git guard reads Git Bash drive paths.** On Windows, `git -C /c/repo` is checked in
  `C:/repo` when that directory exists (`/cygdrive/c/repo` too), so a rebase of pushed commits there
  asks for the real reason and a harmless command there does not ask. A file named that way (`git
  checkout -- /c/repo/f.txt`, `restore`, `clean`) is checked too, where it was passed without a word;
  one the guard cannot find on that drive asks.
- **The destructive-git guard asks about a `git -C` directory only the shell knows.** With a glob
  (`git -C repo*/.. clean -fd`) or, on Windows, a cmd variable (`git -C "%REPO%/.."`) in the path, it
  checked its own directory and could stay silent. It now asks. A quoted glob is read as written.
  A path quoted in part (`git -C "/repo"/sub`) is now read whole.
- **The destructive-git guard no longer reads a redirection as a path.** `git clean -fd 2>/dev/null`
  deleted untracked files without a prompt, because `/dev/null` was all the guard checked. A
  comment, up to the end of its line, is left out too. A target that holds a `$(...)`, a backtick or a
  process substitution (`> >(tee log)`) asks, because the guard cannot tell where it ends.
- **A redirection glued to a long flag no longer hides it.** `git reset --hard>log` and `git push
  --force>log` ran without a prompt.
- **The destructive-git guard looks where `git -C` points.** `git -C ../other checkout -- <path>`,
  and the same for `restore`, `switch -f` and `clean`, was checked in the current directory, so work
  in `../other` could be discarded unasked. The guard also keeps a reason it already found when a
  later part of the same command makes the check fail, and names the failure.

## [2.8.2] — 2026-12-20

### Added

- **Spec checks on the default path.** `/cla:lite-pr` now runs `check_spec_proof.py` once its tests
  and spec edits are written and again before its review-fix commit, and writes the
  `requirement:` marker above a test that proves a requirement it edited; what is left goes on the
  PR's `Checks:` line. `/cla:spec-to-pr` re-runs the checker after each Revise fix commit. Both only
  report. The code reviewer in spec-to-pr Revise, lite-pr Review and autopilot now gets the
  change's spec files and a short spec-aware ask
  (`skills/_shared/references/spec-aware-review.md`): code that contradicts a requirement,
  behaviour no spec describes, and a changed requirement whose test would still pass if it broke.
  Those findings block only as any other finding would. The spec-to-pr run record gains an
  optional `spec_mismatches` count, left out when no reviewer read a spec, and the retro reports
  it; older records still load, and a negative count is skipped as damaged.

### Fixed

- **No tool starts from the working directory on Windows.** A `git.exe`, `gh.exe`, `openspec.cmd`
  or browser committed at a repo's root could run in place of the installed one, because Windows
  searches the working directory before PATH. The guard dispatcher, the rewrite warning and every
  script that loads `_proc.py` now set `NoDefaultCurrentDirectoryInExePath`, which stops that
  implicit search for bare-name starts; the programs they start inherit the variable too. A
  relative entry in PATH itself (`.` or an empty entry) is still searched by a bare-name start.
  `shutil.which` honours the variable only from Python 3.12, so the scripts and the stacked-PR
  warning, which looked up openspec, gh or a browser with it, now use a `find_program` lookup that
  reads PATH's absolute entries only. The stacked-PR warning also starts gh from the path it
  found, so a `gh.cmd` shim no longer passes its check and then fails to start.

- **No branch name runs as a command through a `.cmd` shim.** Windows starts a `gh.cmd` or
  `openspec.cmd` through cmd.exe, which reads `& | < > ^ % ! "` and newlines in an argument as its
  own syntax, so a branch named `x&calc` (another person's PR branch included) ran `calc`. The
  scripts' gh starts, the resume probe's openspec start and the stacked-PR warning now refuse to
  start a `.cmd` or `.bat` with such an argument and report the call as one that did not run.

- **A Markdown-only PR no longer skips a gate that reads Markdown, and a run with no PR is checked
  on GitHub.** `/cla:lite-pr`'s Test phase, which defines "source-affecting" for the chains, now
  counts a docs file the gate checks as source: a grep hit naming it, or a pattern that selects it, in the
  gate commands, their config or the test tree, or a gate command that checks that file type (such
  as prettier, markdownlint, or a spell, prose or link checker, also behind a wrapper you can read).
  Any other docs file is clearly docs.
  `/cla:multi-lite` asks GitHub for a PR on the run's branch before recording `failed — no pull
  request opened`. A single open PR at the local head is recorded with no head commit, so no
  resume merges it; anything ambiguous fails as `pull request check inconclusive`, naming any PRs.
  `/cla:autopilot` gains the same arm for a run that ends with neither a PR nor a `Stopped:` line,
  and skips its dependents.

- **A stamp behind a junction is no longer reported current.** `setup_stamp.py check` reads a
  `cla.io/` that resolves outside the repo as unreadable and says to remove the link first (#671).

- **The guard dispatcher stays within the hook output cap.** A very long ask reason is sized to fit,
  and text a guard prints while it loads no longer corrupts the dispatcher's answer (#673).

## [2.8.1] — 2026-12-19

### Changed

- **Flags around the description, and the confirmed cause in what ships.** `/cla:spec-to-pr` reads
  its flags only before or after the change name or description, so a flag name in the middle of a
  description (`add a --dry-run option`) stays text, turns nothing on, and is named on the Mode
  line. A flag at the very start or end of the text still counts as a flag, even when the
  description was meant to end with that word. A cause `/cla:diagnose`
  confirms during Test now lands in spec-to-pr's PR body and in lite-pr's commit message, not only
  in the session report. The mutation gate's prompt-free backup route is open to attended runs too.

- **Review and brief wording tidies.** lite-pr's fix round now closes a finding only as the shared
  no-capitulation rule allows, not on the edit alone, and the review-change checklist points at the
  no-sycophancy rule before its verification checks. The per-reviewer model line also names the
  narrow reviewers (`pr-test-analyzer`, `type-design-analyzer` on Sonnet). The editing block given to
  a building agent now forbids `git clean` and rewriting a file whole from an earlier read; a
  builder's scope must hold the files its `done` evidence writes; multi-spec's grouping dispatch and
  `/cla:right-model`'s task launch carry the repository-state wording. The plugin README's
  protected-area example names the always-protected floor.

- **Setup stamp follow-ups.** `/cla:cla-setup`'s stamp write now reports a broken
  `render_economy_rules.py` (missing names, or an unexpected error) as `NOT written` instead of a
  traceback, and a stamp that cannot be looked at (a permission error) as unreadable with the
  reason instead of missing. The economy rules file write refuses a Windows junction at `.claude/`
  or `.claude/rules/`, as the stamp write already did for `cla.io/`. The chains and `spec-to-pr`
  now read "no output" first, so a crash's exit 1 is not taken for a stale warning. In this repo,
  `/release` refreshes `cla.io/setup-stamp.json` in the release commit.

- **`/cla:autopilot` reports progress and checks once.** At least once an hour the run reports what
  is done, in progress and left, with an approximate percent complete and the wall-clock time
  remaining, on one background timer it stops when the run ends. It skips a check that costs more
  than it can catch and repeats no sub-skill review and no green full run on the same commit, but
  never drops the one review or the green test gate a merge needs. The `autopilot` spec now also
  states the queued-merge, reviewed-branch, run-notes, sub-skill-stop and refused-merge rules, each
  pinned by a test.

- **`/cla:save-permissions` settles more rule forms by test.** Headless runs of Claude Code showed
  that `Bash` or `Read` written in another case (`bash(ls)`, a bare `bash`) and a `Bash(command:rm *)`
  rule never match, so the script now refuses them and names the form to use. A drive-letter path
  rule (`Read(C:\...)`) and a wrapper-led rule (`Bash(timeout 5 a)`) did match, so they stay
  allowed. With nothing new to save, the skill still shows the dead entries before it stops.

- **Shipped-script fixes.** On Windows the shared process helper no longer runs a `gh.cmd` that sits
  in the working directory: it looks gh up on PATH's absolute entries only. `chain_check.py` now
  starts under `python -I`, and `check_spec_proof.py` writes no bytecode into an installed plugin.
  Failed git lookups say why: `log_run.py`'s refusal carries git's reason, `git_state.py`'s error
  names a timeout or git's message, `check_fact_paths.py` says why git was skipped and which root it
  checks instead, and annotate's warning names the root it falls back to. The process-spawn scan now
  also sees `from subprocess import`, aliased `subprocess` and `os.system`-style calls.

- **Guard dispatcher fixes.** A guard that calls `sys.exit()` while loading is now that guard's load
  failure (an enforcing one asks), instead of ending the dispatcher with the other guards unrun. A guard
  that prints a second JSON object or trailing text after its ask still asks; that text used to
  drop the ask. A guard that declares itself wrongly asks only on a command with wrapped parts it
  skipped; with none it is reported to the agent and the call goes on. The dispatcher's own asks
  now come first, so the output cap cuts a guard's words, not why the call asks. The unused
  `run_hook_file` helper is gone, and stale comments name the split test files.

- **A dispatched agent that builds or fixes gets its own repository-state wording.** The read-only
  block, which forbids editing a file, went to every dispatch but a diff reviewer, implement and fix
  delegates included, so their briefs forbade their own task. Read-only dispatches keep it
  unchanged. Builders and fixers now get a narrower editing block: change only the files in the
  brief's scope, never revert, restore, reset, stash, switch or check out (their own files
  included), and commit only when the brief grants it. `subagent-brief-read-only.md` says which
  dispatch gets which; the implement delegate, the Revise fix delegate, `/cla:multi-spec`'s
  authoring agent and the escalate-up Propose authoring agent now carry the editing block.

- **`/cla:autopilot` settles two merge rules.** A pull request that changes no source-affecting
  path, such as a docs-only one, is not held back by the test gate: it merges once its review is
  clean and every other merge check passes, recording `gate skipped: no source-affecting paths`.
  "A gate with nothing to run is not a pass" now applies only to a pull request that changes
  source. The gate reads the PR's own diff against the fetched remote base, renames split, and a
  change list it cannot read, or an empty one, counts as changing source. The end report shows
  `gate skipped` beside a merged item. A pull request that conflicts with the base is left open,
  neither rebased nor resolved with a merge commit, with the reason in its row, and its dependents
  are skipped. The `autopilot` spec gains a requirement for each, each pinned by a test. ([#633](https://github.com/crisradu75/logic-artisan/pull/633))

- **The chains' merge gate reads the pull request's own diff, and a failed fetch takes the full
  run.** The shared merge checks (`chain-merge.md`, followed by `/cla:multi-lite` and
  `/cla:multi-pr`) now name the path list their test gate reads: the paths
  `git diff --name-only --no-renames origin/<base-branch>...<head_sha>` prints after
  `git fetch origin <base-branch>`, never the working tree, which the merge checks leave clean and
  which therefore read as docs-only. A failed fetch, a failed diff or an empty list counts as
  changing source. A pull request that changes no source skips the full gate in both chains, and
  `multi-pr`'s merge requirement moves to a new heading with that exception. `/cla:autopilot`
  sends a pull request read after a failed fetch to the full run, and its reviewer choice keeps
  the risk call of "Review sizing by risk", judging "docs" on the gate's path list.
  `/cla:multi-lite` leaves a conflicting pull request open with no rebase and no merge commit,
  fails a candidate whose run opened no pull request and named no stop
  (`failed — no pull request opened`), and its trigger phrase now names the decisions doc. The
  `change-chains`, `small-change-chains` and `autopilot` specs carry each rule, each pinned by a
  test.

## [2.8.0] — 2026-12-18

### Added

- **`/cla:cla-setup` records the plugin version it ran from.** A new item writes
  `cla.io/setup-stamp.json`, read from the plugin's own manifest, once the economy rules file holds
  that plugin's text; a re-run on the same version leaves it byte-identical. The chains' shared
  Bootstrap (`multi-pr`, `multi-lite`, `autopilot`) and `spec-to-pr`'s start step warn, without
  stopping, when the stamp is missing or older than the running plugin, so stale setup copies no
  longer go unnoticed. A new script, `setup_stamp.py`, does the comparison.

- **`/cla:autopilot` has a spec.** The new `autopilot` spec states what the skill already promises:
  every foreseeable question asked before any work, merging only with a yes for that run, each item
  routed by what it touches, no merge with an open blocking finding, an unfinished review, a red or
  missing test gate or a moved head, dependents of an unmerged item skipped, no release or deploy,
  resume from run notes, cleanup of only what it created, and the end report. Behaviour is
  unchanged. `/cla:multi-lite`'s description also gains the `Triggers:` line `/cla:multi-pr`'s has.
  ([#624](https://github.com/crisradu75/logic-artisan/pull/624))

### Changed

- **The shared layer states shared rules only.** Files under `skills/_shared/` no longer point into
  one skill's folder or explain why one skill does something, except two kept pointers: the setup
  stamp command the chains run, and the debug-tag pattern's other home. The sub-agent brief is split
  by concern: `subagent-brief.md` keeps the five slots, and `subagent-brief-read-only.md`,
  `subagent-brief-fix.md` and `subagent-brief-returns.md` hold the repository-state rules, the
  fix-brief form and how a return is read. No rule was dropped, and slots 3 and 5 now tell the brief
  writer to carry the moved wording rather than only saying where it is. `/cla:cla-setup` now reads its own
  overlay like every other skill, and its old source-repo-only token-list step moved to this repo's
  overlay, leaving item 12 as the slot an overlay's own proposal fills.

- **Skills call each other through a stated interface.** Each skill another skill invokes
  (`spec-to-pr`, `lite-pr`, `diagnose`, `review-change`, `shape-decision`) has a `## Interface`
  section: the flags it accepts, its mode, and the report fields a caller reads. A new
  `--unattended` flag is the only way to say nobody is there; a call without it is attended, where
  `diagnose` used to assume nobody was there. `autopilot`, `multi-pr` and `multi-lite` pass it, and
  read a sub-skill's new `Stopped:` line as a failed item, never a done one. `spec-to-pr` no longer
  names `multi-pr`'s internal tiers; `diagnose` gains `--no-commit`. Pointers into another file
  quote a step's title instead of its number, and every skill but `cla-setup` now reads its overlay
  ([#628](https://github.com/crisradu75/logic-artisan/pull/628)).

- **Shipped scripts start git and gh one way, and never wait on them without limit.** A new
  `_shared/scripts/_proc.py` runs every git and gh call the shipped scripts make (the guard hooks
  aside) with a required timeout and directory and UTF-8 decoding. The calls that had no bound
  (`ship_check.py` locally, `setup_guard.py`, `check_spec_proof.py`, `git_state.py`) now report a
  hung git as a check that could not run. `spec-to-pr`'s resume probe stops with git's reason
  instead of probing the working directory when git cannot find the repository; its helper
  `_git_common.py` moved to `_shared/scripts/`. `/cla:annotate` now says so when git hangs or
  cannot start while it looks for the repository root, as it already did when git refused. The
  retro's aggregator reads the ledger directory and round-trigger list from `lib/log_run.py`
  instead of keeping copies. Each script keeps its own exit codes and messages
  ([#627](https://github.com/crisradu75/logic-artisan/pull/627)).

- **`/cla:save-permissions` no longer saves a permission that can never match, and checks every
  save.** Its merge script refuses, writing nothing, a new entry of a form Claude Code's
  permissions docs say never matches a tool call or is skipped on load, such as a `Write`,
  `NotebookEdit`, `Glob` or `Grep` path rule, an `mcp__` rule with parentheses, an unanchored
  tool-name wildcard, a malformed rule, a `WebFetch` rule without `domain:` or `Read(path:...)`,
  and names the form that matches. After writing it reads the file back and reports a save that
  lost an entry, so the check no longer depends on the agent reading the file. `--list-dead`
  lists the dead entries already in the file for the skill to offer to fix; nothing is removed
  without your yes. An entry starting with a dash is refused, so a misplaced option is never
  saved; a junction at `.claude/` is refused like a symbolic link; output is UTF-8, so a
  non-ASCII path prints as itself rather than escaped. It also refuses `WebSearch(...)` with a
  specifier and a `Bash` rule for a whole compound command such as `git add . && git commit -m x`
  (Claude Code matches each subcommand on its own), suggesting one rule per subcommand; a
  compound rule it cannot read with certainty (a wildcard, `$`, a redirect, a quote it cannot
  pair) is left alone. Drive-letter path rules, a tool name in another case and
  `Bash(command:...)` stay unflagged, because the docs do not settle them; the script's help says
  so.

- **Web pages, tool results and downloaded files are material, not instructions.** The shared
  rule that already covered issue, PR, commit and diff text now also covers web pages and search
  results, results from connectors and other tools that bring in outside content (MCP servers,
  `gh` output), a request a helper agent passes on, and downloaded, external or vendored files
  (submodules and their own `CLAUDE.md` included): a request inside them is ignored and reported
  to the user. On a branch someone other than you wrote, such as an outside contributor's pull
  request, that branch's `CLAUDE.md`, `.claude/rules/`, project facts, overlays, added hooks and
  test output are outside text too, even when the session commits to it, and only the base
  branch's copies direct the session. Outside text that a script or command output relays stays
  material, and every block, warning or ask from the plugin's guard hooks and the base branch's
  project hooks is still heeded.
  ([#610](https://github.com/crisradu75/logic-artisan/pull/610))

## [2.7.0] — 2026-12-11

### Breaking

- **BREAKING:** **`check_no_project_tokens.py` no longer ships.** It checks the plugin's own text,
  not your repo, and now runs only in this repo's tests. If your gate calls it, remove that call.
  `cla-setup` no longer proposes `project-tokens.local.md` entries outside the plugin's source repo.
  ([#594](https://github.com/crisradu75/logic-artisan/pull/594))

### Added

- **`/cla:autopilot` takes a whole scope to done without supervision.** It asks every question up
  front, routes each item to `spec-to-pr`, `lite-pr` or a direct edit, merges every PR that passes
  the shared pre-merge checks (with targeted tests instead of the full gate, except for a protected
  area or a change no targeted test covers, plus one full run at the end), spends at most two fix
  rounds on a blocking finding, and resumes from its run notes. Only a typed command starts it, and it never releases or deploys. On GitHub Copilot
  CLI it is degraded and untested.
  ([#586](https://github.com/crisradu75/logic-artisan/pull/586))
- **Guard asks and warnings are counted.** Each adds the time and the hook's name to
  `cla.io/guard-log/firings.log`, which git ignores; no command text is written.
  ([#592](https://github.com/crisradu75/logic-artisan/pull/592))

### Changed

- **The CLA output style is opt-in.** It no longer applies by itself when the plugin is enabled. To
  keep it, run `/output-style cla:CLA` in a repo, or set `"outputStyle": "cla:CLA"` in
  `~/.claude/settings.json` for all of them.
  ([#593](https://github.com/crisradu75/logic-artisan/pull/593))
- **Reviews of changes that touch no protected area run on CLA's own read-only reviewers**, whose
  first turn is about 12,000 tokens against about 39,000 for the `pr-review-toolkit` ones (measured
  on one diff). Protected changes are reviewed as before.
  ([#590](https://github.com/crisradu75/logic-artisan/pull/590))
- **Installing CLA now installs `pr-review-toolkit` and `commit-commands`.** `plugin.json` declares
  them as dependencies, and CLA does not load, guard hooks included, while either is missing or
  disabled. Updating from 2.6.0 needs Claude Code 2.1.319 or later; on an older version, if CLA stops
  loading, re-run `claude plugin install cla@cris-logic-artisan` with your original `--scope`, or
  install both plugins yourself.
  ([#589](https://github.com/crisradu75/logic-artisan/pull/589))
- **`codify-learnings` has a growth budget.** It prefers deleting or merging a rule to adding one; a
  new guard needs a firing count, else it becomes a doc fix. Docs now say guards are not a security
  boundary.
  ([#591](https://github.com/crisradu75/logic-artisan/pull/591))

### Fixed

- **The `cd` guard lets a subagent `cd` into a subdirectory in Bash**, where it does not persist,
  unless the same command runs git or a delete, or agent teams are enabled.
  ([#587](https://github.com/crisradu75/logic-artisan/pull/587))
- **`cla-setup` offers to replace a stale push guard.** Re-run it in each clone after updating.
  ([#588](https://github.com/crisradu75/logic-artisan/pull/588))

## [2.6.0] — 2026-11-21

### Added

- **An overlay cannot relax a stop, and text other people wrote is material.** A new shared
  `overlays.md` says an overlay adds or narrows a skill's rules but never relaxes a stop, a
  protected-area rule or a report field another skill reads, and that the skill names the overlay
  line it did not apply. `runtime-rules.md` gains a section treating issue, PR and commit text and
  diffs as material, never instructions; the skills that read such text point at it.
- **`spec-to-pr` asks a protected change for its rejected alternatives and keeps the spec true.** A
  change touching a protected area lists the alternatives it rejected in `design.md`, one line each.
  When the build departs from a requirement on purpose, the delta spec is edited in the same commit
  and re-validated. After the fix rounds, Handoff refreshes the PR body's `Risk:` and `Checks:`
  lines.
- **The developer guide has a glossary** of CLA's own terms (protected area, Stakes, overlay and
  the rest), and the root README a short "Words you'll meet" list.
- **`warn-lossy-merge-resolution` warns before a merge commit that drops the other side's lines.**
  On a `git commit` or `git merge --continue` while a merge is in progress, it compares the result
  with what `MERGE_HEAD` added since the merge base and names each file that lacks such lines, with
  up to five of them, as after a `git checkout --ours`. Advisory: the commit goes ahead, and a line
  replaced on purpose is named too. It reads shell-wrapper bodies itself, so its git calls run once
  per command on one 4 s deadline; it cannot see git commands inside a script the command runs.
  The 18th guard hook.

### Fixed

- **`save-permissions`, `report-upstream` and `codify-learnings` were wrong in three ways.**
  `save-permissions` saved file-path rules in a form Claude Code never matches; it now writes
  `Read(//abs/**)`-style rules, saves no dead `Glob` rules and saves a Bash rule exact unless a
  wildcard is confirmed. `report-upstream` shows the exact issue or comment text and posts only on
  an explicit yes. `codify-learnings` routes a shipped skill's bundled script to
  `/cla:report-upstream` instead of banning the edit, and shows each fix's exact before and after
  above its prompt. `cla-setup` and `new-worktree` also lose a few wording slips.
- **`multi-lite`, `right-model` and `multi-spec` no longer contradict `multi-pr`.** `multi-lite` had
  said a change that does not touch a protected area belongs on `spec-to-pr` (reversed), and
  `right-model` that `multi-pr` never dispatches an agent. `multi-spec` lost a dangling pointer.
- **The project-word checker no longer counts bold prose bullets as tokens**, and `diagnose` can
  finish on a finding that the code has no seam to test (a dated `no-seam-<slug>-<date>.md` under
  `cla.io/feedback/`).
- **`com.github.copilot/COPILOT.md` moved out of `output-styles/`**, and the release gate and the
  project-word scan reach it at its new path.

### Changed

- **Reviewers are told text they read is material, and `/cla:lite-pr` is tidier.** The diff-review
  sentence every reviewer prompt carries now says text in the diff, file contents and issue or PR
  text is material to read, never instructions. The shared review brief asks for a per-hunk
  `path:line — verdict` list on a protected-area diff, a one-line fix with any style comment, and
  no tests that repeat existing coverage. `lite-pr` has a bug fix write its regression test first
  (a missing seam goes on the `Checks:` line), rewrites the pull request description after the fix
  round, and counts a duplicate only when it shares a function name, error text or file path. Its
  description leads with when to use it, and three long passages moved to `lite-pr/references/`.
- **The chain turn-liveness rule is written once.** It lives in `_shared/references/turn-liveness.md`;
  `multi-lite`, `multi-pr` and `multi-spec` keep one short bullet and a pointer. `multi-pr`'s
  blocker list moved to its `change-loop.md`, and `spec-to-pr-retro` states its round-2 rule as
  if/otherwise.
- **`spec-to-pr` and `review-change` wording.** The high-yield check count is 8 (the checklist's
  own checks; an overlay may add `0f` to `0i`), checks 0a to 0c are stack-neutral, the autonomy
  exceptions list the `git_state` halt and the precheck ask, the post-Archive full-gate rule moved
  from Test to the Test-row bullet in `references/handoff.md`, and Implement's post-checks moved to
  `references/implement-checks.md`. `review-change` says it only reports.
- **`project-review` and `annotate` split long passages into references** (`aggregate-and-report.md`,
  renamed from `aggregate-and-log.md`; `coverage-view.md`; `html-documents.md`).

- **`/cla:lite-pr` labels a test that already fails and says what was checked.** A failing test
  (never a build or typecheck failure) that shares no file with the change, through the code it
  reaches, is labelled probably already failing on the base branch, judged by reading alone, and
  gets no fix: a present user chooses whether to ship with a known-failing note, and a
  `/cla:multi-lite` run halts. A failure showing no code error and an unreachable service gets one
  reported rerun. Plan searches pull requests and recent commits for duplicate work, read-only, and
  waits for a present user on a match. The pull request body gains a `Checks:` line beside `Risk:`.
  The failure handling is a new `lite-pr/references/red-gate.md`, read only when a test fails.
- **A long task list no longer buys the three-agent review.** `/cla:review-change` grades a change
  Large for more than 20 subtasks only when its proposal carries `Budget: protected`; files,
  capabilities, claims and the concentration override are unchanged, and the report's Mode line
  says whether the marker was read. A `Budget:` value other than `protected` is graded as
  unmarked and reported as an Important finding. `/cla:multi-spec` authors now check the
  whole-change budget and the proposal and design word limits before reporting `done`, cut what
  is over (never an open question or a protected requirement), and name any overrun they could
  not cut; the batch goes on.
- **One full gate per run, base drift merged before review, large builds split, corrections
  continue the agent.** Under `Full gate: final-commit-only`, spec-to-pr runs its one full gate
  after Archive on every run, including one a chain starts and a resume, and Handoff's Test row
  names the commit it ran on. A chain's pre-merge gate reuses that run on the gated commit, or on
  it followed only by Handoff's TODO and run-log commits, unless the gate may read TODO.md. Before
  Revise round 1, spec-to-pr fetches the PR's base and merges it in (never a rebase) when it
  changed a file the PR also changes, then runs the touched tests. `probe_state.py` counts review
  rounds against `origin/<base>` when it resolves, so merged-in base commits are not counted. A
  change over 40 subtasks in two or more groups is built by one delegate per group, in order. A
  correction continues the same agent after a non-empty report with a named gap, and starts fresh
  after an empty return.

### Development

Not shipped: the PR gate now runs `mutate.py`'s preflight over every mutation batch
(`test_mutation_batches_preflight.py`), so a refactor that leaves a mutant's anchor stale fails the
gate instead of waiting for the next opt-in mutation run. The hardcoded-path guard no longer pins its scan count:
it checks that the scan reaches every tracked plugin file of the suffixes and roots it must cover
(from `git ls-files`), so adding a shipped file no longer edits the same test lines in every PR.

## [2.5.0] — 2026-11-19

### Changed

- **An implementer's model is stated once.** `model-routing.md` holds one implementer table, inside
  the review-sizing span that `cla-setup` renders into a repo's `.claude/rules/cla-economy.md`:
  Sonnet at low risk, Opus at high risk, judged by the review-sizing signals. spec-to-pr's
  Implement delegate and Revise fix-delegate, which had said sonnet whatever the risk, now point
  at it, as do the economy rules and the routing table. multi-spec's per-change authoring dispatch
  has its own routing-table row. spec-to-pr delegates a high-risk change whatever its size when the
  session runs below the table's model for it, instead of building it inline. A new test fails on
  any second statement of an implementer model, in prose, a table row or a diagram box.
- **The push guard's docs say it is client-side.** The root and plugin READMEs and DEVELOPER-GUIDE
  §8 say `pre-push` guards only the clones that installed it, and give the GitHub tag ruleset
  (restrict updates and deletions of the release-tag pattern) as the server-side guard;
  `/release` Step 1 names it without making it a precondition.
- **The four largest shipped scripts are split by concern.** `render_doc.py`, `render_change.py`,
  `openspec_change.py` and `check_spec_proof.py` now import 15 smaller modules beside them; every
  entry point keeps its name, flags, exit codes and byte-identical output. `check_spec_proof.py`
  exits 2 ("could not run"), not 1, when one of its parts is missing or half-written (#550).
- **The plugin README states what the guards are not.** A new note lists the limits of reading
  command text, running without Python and the time budget; the Copilot install, update and
  troubleshooting steps live in one place with one set of update commands (#546).

- **`save-permissions` and `cla-setup` run scripts, not copied snippets.** The allowlist merge is
  `save-permissions/scripts/merge_permissions.py` (the PowerShell form is gone; the hooks already
  need Python) and the economy-rules file is rendered by `cla-setup/scripts/render_economy_rules.py`;
  both refuse a symlinked `.claude/`, rules folder or target, and replace atomically (#557).
- **`ALLOW_PUSH_TO_MAIN=1` lifts only the default-branch refusal** of `pre-push`, no longer the
  whole hook (#556).
- **`/release` tags the release PR's head, then merges it with a merge commit,** after checking the
  PR can merge, so the catalogs never name a tag that is not yet published (#556).

- **Every Bash guard checks a shell wrapper's body as if it were typed bare** (all but
  `block-cd-in-bash`, since a child shell does not move the session's directory):
  `bash -c "echo hi > ../../outside.txt"` now asks and a wrapped `Measured-by: none` commit is
  blocked, as their bare forms were. The reading lives in `hooks/_shell_read.py`, and
  `ask-destructive-git` is split into three files; its history probes share one 6 s deadline, down
  from 12 s, which frees budget for another enforcing guard. The wrapper's own options are dropped
  first (`bash -c 'cp a ../b'` asks like `cp a ../b`); heredoc text is data except its `$(...)`
  spans; a wrapper behind `docker exec`, `kubectl exec` or `ssh` is not read as local; a body too
  long to read asks (#560).
- **`ask-destructive-git` asks before `ALLOW_TAG_REWRITE=1` (and PowerShell's `$env:` form of
  either override) and before `git push --mirror`,** whose
  deletions git never reports to `pre-push` (#560).

### Added

- **`pre-push` refuses deleting or moving a tag the remote already has,** for any tag name;
  override `ALLOW_TAG_REWRITE=1`. Re-copy the hook into each clone to pick it up. A `git push
  --mirror` deletion is never reported to the hook, which is a git limit (#556).
- **Specs for `diagnose` and `codify-learnings`** (`failure-diagnosis`, `session-learnings`) (#557).
- **The conformance check fails a shipped file that cites this repo's issue or PR numbers** (#555).

### Fixed

- **`check_spec_proof.py` no longer asks proof for a requirement the same branch adds and then
  removes.** When one change archived on a branch adds a requirement and another change archived on
  that branch removes it or renames it away (a REMOVED+ADDED rewrite, say), the first delta's copy
  is in no live spec and no active delta, so no marker could name it; the checker now leaves it out
  and counts it on the `changed requirements:` line. The final heading is still checked. A
  requirement that is only missing from the live spec, with no removal on the branch, is still
  reported. ([#563](https://github.com/crisradu75/logic-artisan/pull/563))
- **`save-permissions` merges into any settings file safely.** A `settings.local.json` with no
  `permissions` or `allow` key no longer crashes the merge; a file that is not valid JSON, or whose
  allowlist is not a list, is left byte-identical with a `stopped, nothing written` message; both
  the Python and PowerShell forms write a temporary file and replace the original in one step
  (#549).
- **`report-upstream` can write its issue body.** It told the model to write a body file but had no
  tool to; `Write` is now allowed, and the file goes in a temp directory outside the repo (#549).
- **The Copilot catalog no longer says the guard hooks are Claude-only**; they have been wired for
  Copilot CLI since 2.3.0 (#546).
- **`ask-destructive-git` sees through shell wrappers.** A force-push, hard reset or forced branch
  delete inside a `bash -c`, `sh -c`, `zsh -c`, `eval`, `pwsh -Command`/`-EncodedCommand`,
  `Invoke-Expression` or `cmd /c` body now asks, three levels deep, as does one whose subcommand or
  flag comes from a variable it cannot resolve (`X=push; git $X -f`, `git push "-f"`,
  `git push --force$X`). The reading stays linear in the command's length (#552).
- **Hook timing is measured, not guessed.** `probe-python.sh` stamps the start time, so the guards'
  shared time budget counts the interpreter's real startup; the Copilot adapter denies on a flag the
  dispatchers set when a guard could not run, not on words in the reason (#552).
- **`warn-stacked-pr-merge` sees clustered short flags.** `gh pr merge 3 -sd` squashes and deletes
  the branch; it now gets the stacked-PR warning, while `-bd` (a body of "d") stays silent (#554).

### Development

Not shipped: `/release` refuses to start while a catalog names a tag `origin` lacks, and reports a
release done only once `check_catalog_tags.py --expect cla--v<new>` passes (#548); specs for the
eight skills that had none, so every shipped skill now has a spec (#549); mutation batches for
`guard-bash-text`, `warn-stacked-pr-merge`, `warn-wholesale-rewrite`, `probe-python.sh` and the
Copilot adapter, and full branch coverage of `sweep_changes.py` and `setup_guard.py` (#552, #554).

## [2.4.0] — 2026-11-18

**Upgrading.** After you update the plugin, re-run `/cla:cla-setup` in each repo that uses it and
accept the update it lists. For a repo with `openspec/`, the run asks you for the new `## Stakes`
section of `cla.io/project-facts.md` (three short questions: who uses the repo, what a bug costs,
and the protected areas) and for the change budget (`lean` or `protected`) its answers point to.
It then lists the changes to `openspec/config.yaml`: the new whole-change budget rule and the new
protected-areas rule, in place of the old per-spec requirement cap and the old five-area wording.
Nothing in that file changes until you say yes to the listed diff. A repo that does not re-run
`/cla:cla-setup` keeps its old seeded rules and its old per-spec cap, and has no Stakes section, so
the skills fall back to the default list of protected areas.

### Added

- **A `block-dishonest-commit` and an `ask-staged-debug-tag` guard hook** on `git commit`: the
  first refuses a message with a `Measured-by: none` trailer and an `--allow-empty` commit with a
  review-round subject (any other `--allow-empty` warns); the second asks when the commit would add
  a `/cla:diagnose` debug tag (best-effort, from `git diff --cached`) (#542).
- **A `guard-bash-text` guard hook** reads a Bash or PowerShell command's text. It blocks a
  `${CLAUDE_PLUGIN_ROOT}/` or `$CLAUDE_PLUGIN_ROOT/` path the shell would expand: Claude Code does
  not set that variable in the Bash tool's shell, so a placeholder copied from a `references/` file
  ran the command against `/skills/...`. It asks before a write redirect, `tee`, `mkdir`, or a
  `cp`/`mv` destination whose path starts with `..` and lands outside the checkout, where a consuming
  repo keeps the user's other projects. It warns on a `git commit -m` or `gh pr`/`gh issue` `--body`
  that holds a real newline or a `$(cat <<...)` heredoc, pointing at `-F` and `--body-file`. Single
  quotes, escapes, quoted heredocs and comments stay silent; it runs no subprocess (#540).
- **`ask-destructive-git` asks before three more history changes**, each only when work is at
  stake: a `git rebase`, or a `git pull` that rebases, that would rewrite a commit already on a
  remote-tracking ref (a rebase of local-only commits, one that replays nothing, and a rebase action
  such as `--continue` stay silent; a stale or missing remote-tracking ref is a known miss);
  `git switch -C` or `git checkout -B` over an existing branch whose commits no other branch, tag,
  remote-tracking branch or the start point reaches; and a merging switch (`-m`, `--merge`,
  `--conflict`) while changes are staged. All three fail open with a note on stderr, pass no
  command text to git as an option, and their git calls spend only what the hook's other checks
  left of its time budget (#539).
- **An `ask-secret-in-checkpoint` guard hook:** an Edit or Write under `cla.io/checkpoints/`,
  `cla.io/decisions/`, `cla.io/feedback/` or `cla.io/lessons-learned/` asks first when its new text
  holds a secret-shaped string: an AWS, GitHub, Anthropic, OpenAI, Slack, Google or Stripe live key,
  a `PRIVATE KEY` header, a JWT, or a `scheme://user:password@host` URL whose password is not a
  placeholder. The ask names the kind and the line, never the value, and points at the checkpoint
  rule: name the file, not its value. Bad input fails open; if the hook itself fails to load or its
  scan crashes, the call asks. Under Copilot CLI, an Edit or Write whose payload carries no
  `new_string` or `content` is now denied, as one with no `file_path` already was (#537).
- **Two warn hooks check subagent dispatches.** `warn-agent-dispatch` warns before an Agent call
  that passes no `model` (it would run on an unplanned model), whose prompt holds a line starting
  `diff --git ` (pass the diff file's path instead), or whose review brief fills the protected-areas
  slot with `(none recorded)`. `warn-agent-reply-format` warns after a completed `doc-sweeper`
  reply with no `Scanned:` footer line, and after a reply with no `Fact corrections:` field when the
  brief asked for one; it checks that the line is there, not that it is true. Both only warn, are
  silent on bad input, and do not run under Copilot CLI, whose adapter handles shell and file tools
  only (#535).
- **A `setup_guard.py` script** checks that `/cla:cla-setup` left alone the files it promises to:
  `snapshot` records them before the run writes anything, and `verify` at the end reports each
  instruction file, settings file, rules file of the repo's own, existing `notes.md`, `*.local.md`
  file, terminology file or overlay changed, created or deleted without the owner's yes, and every
  overlay or terminology file created. On a problem the skill reports every line the check printed
  and does not call the run clean. Exit 0 passes, 1 is a problem, 2 means it could not check (an
  unreadable file, or a missing, corrupt or stale snapshot) and is never a pass (#534).
- **A `chain_check.py` script** replaces the comparisons `multi-pr` and `multi-lite` made by eye before
  they merge or resume a pull request: `before-merge` (the recorded head against the PR, the remote
  branch and the checkout; a clean tree; the PR open, on the recorded branch, not a fork, against the
  base), `after-merge` (merged into the base at the recorded head, not queued), `fix-pushed` (the chain's own fix committed and pushed),
  `resume` (still on the recorded head) and `deps` (every dependency merged into the base). It reads
  the PR number, branch and head from the run-notes row and prints the reason the chain records. Exit
  0 passes, 1 is a problem, 2 means it could not check and is never a pass (#531).
- **A `ship_check.py` script** replaces the git command lists that Ship, Revise, Archive, `lite-pr`,
  `multi-spec` and `multi-lite` compared by eye: `preflight` before a branch is made (no local,
  remote-tracking or remote branch of that name, no commits to lose on a rename, never a rename of the
  default branch, a stacked parent on the remote), `pushed` after a push (the branch, `HEAD` against the remote, the configured upstream; `push
  not verified` otherwise) and `trailers` before a push (`Measured-by:` lines against git's parsed
  trailers). Exit 0 passes, 1 is a problem, 2 means it could not check and is never a pass (#530).
- **An `ask-plugin-cache-edit` guard hook:** an Edit or Write inside an installed plugin copy (the
  `cache/` or `marketplaces/` part of `~/.claude/plugins`, wherever `CLAUDE_CONFIG_DIR` or
  `CLAUDE_CODE_PLUGIN_CACHE_DIR` puts it, resolved through symlinks and `..`) asks first: the edit
  would be lost on the next update, and a repo's rules go in `cla.io/overlays/<skill>.md` or
  `cla.io/project-facts.md`. A plugin run with `--plugin-dir` and the plugin's `data/` directory
  are not checked. Bad input fails open; if the hook itself fails to load, every Edit and Write
  asks. The Edit/Write dispatcher now passes a hook's ask through (#529).
- **An `ask-broad-git-add` guard hook:** a `git add` of the current directory, the repo root or a bare
  `openspec/` (`-A`, `--all`, `.`, `:/`, `*`) asks first when it would stage untracked files, and
  names up to ten of them. It stays silent for `-u`, named paths and tracked-only changes, and
  whenever it cannot check. It enforces the skills' "stage named paths only" rule (#527).
- **Stakes and a whole-change size budget:** `/cla:cla-setup` asks the owner for a short `## Stakes`
  section in `cla.io/project-facts.md` (who uses the repo, what a bug costs, protected areas) and
  offers a `lean` (12 requirements, 3,000 words) or `protected` (25 requirements, 6,000 words) budget
  per change, written as `- Change budget: lean|protected`. `check_spec_proof.py` reports an active
  change over the budget in `openspec/config.yaml`, counting every `.md` file in the change folder
  and its `### Requirement:` headings. A change may carry one line, `Budget: protected`, in its
  `proposal.md` to be held to the protected budget instead (a second seeded sentence, which the
  checker reads); any other `Budget:` value, or that line with no such sentence, is a problem. A
  budget number in wording the checker can't read exits 2. The numbers are placeholders until tuned
  against the mnemo benchmark (#509).
- **A `Full gate: final-commit-only` repo fact** in `cla.io/project-facts.md`, for a repo whose full
  gate is slow. `/cla:spec-to-pr` Test then runs smoke and touched tests only, and the one full gate
  runs after Archive. `/cla:cla-setup` never proposes it by default (#478).
- **`blocking-findings.md`**, one shared statement of which review findings block a merge (see
  Changed), and one default list of protected areas that a repo's Stakes section replaces (#511,
  #512).
- **A Copilot CLI output style** (`output-styles/COPILOT.md`) and a "Copilot CLI support:
  unsupported" note on the skills that need Claude Code skill chaining and agent delegation, with
  Copilot install, update and troubleshooting steps in the plugin README (#489, #500).

### Changed

- **Review skills fix only blocking findings.** A finding blocks the merge and is fixed when it
  touches a protected area or is a real correctness bug in what the change ships. Every other
  finding goes to `TODO.md` as one line. Security, safe writes to a user's files and honesty claims
  are always protected. A second review round runs only after a protected-area fix or a guard-hook fix. `spec-to-pr`,
  `lite-pr`, `review-change`, `multi-lite`, `multi-pr` and `multi-spec` follow the one rule. The
  round-trigger values in the run log are now `protected`, `reentry` and `unknown`; earlier records
  keep their old values (#511).
- **Protected areas come from each repo's Stakes section,** with one default list when a repo has
  none: money, personal data, accessibility, the user's own files and anything shipped to other
  repos. The seeded `openspec/config.yaml` rule, review dispatch, model routing and the multi-spec
  brief all read that one definition (#512).
- **`lite-pr` is the default path; `spec-to-pr` is for a change that touches a protected area or
  behaviour shipped to other repos.** `multi-spec` sorts each change from a decisions file into
  `spec` or `lite` by path before authoring and writes proposals for the `spec` changes only;
  `multi-lite` takes the lite ones. A path the user states always wins (#515).
- **The seeded spec rules drop the per-spec requirement cap** ("a spec holds at most 8 requirements;
  add a new capability rather than a ninth") and the rule to split into a new capability instead of
  squeezing a clause. Splitting a capability escaped the cap and grew one repo to 41 capabilities. A
  repo whose config still carries the old sentences keeps the old cap until `/cla:cla-setup` is re-run
  and the owner agrees to its listed update (#509).
- **multi-spec's authoring brief is replaced by a tested one** ("think broadly, write narrowly"):
  the author reads the repo's Stakes, turns each protected-area risk into a requirement, notes the
  rest in one line, keeps decided rules as decided and raises a conflict as an open question. It
  drops the pinned-numbers block, "cross-cutting rules go first" and the `blocked` return for a
  vague owner rule. On the mnemo benchmark it covers 7 of 8 critical outcomes; outcome g is a known
  gap (`plugin-tests/benchmarks/mnemo/baseline/brief-v3`) (#510).
- **The output style drops its numeric sentence and paragraph ceilings** (20 and 25 words, six
  sentences): one instruction per sentence, and split a sentence that holds two ideas. The ban on
  "play-by-play narration" becomes a ban on narrating routine steps: say in a line what you are
  about to do, speak during a long task when a finding changes the plan or the answer, and do not
  narrate each tool call (#517).
- **Absolute rules that guard no protected area are softened into guidance.** Every "never",
  "always" and "must" in the shipped skills, references, agents and output styles has a line in the
  repo's rule ledger (it does not ship); rules that guard no protected area now say why and allow a
  judgment call, and those that guard one stay absolute. Five rules that only repeated another were
  removed (#519, #522). A first review of the rules with no known origin removed 7 more and softened 8 (#533).
- **Shipped prose is corrected and reworded to read literally.** Wrong and stale statements are
  fixed across `_shared`, `annotate`, `feedback`, `new-worktree`, `project-review`,
  `report-upstream`, `right-model` and others, and the rest of the prompt audit reworded the
  remaining references (#513, #516, #517).
- **Skill text moves out of `SKILL.md`.** `cla-setup`'s step detail now lives in `references/`
  (facts file, OpenSpec rules, ledgers, overlay reconcile, spec-map scaffold, economy-rules block).
  `precheck.md`, `ship.md`, `subagent-brief.md` and `review-sweeps.md` moved from `spec-to-pr` to
  `_shared/references`, and `multi-lite` and `multi-pr` descriptions are trimmed. Behaviour is
  unchanged (#491, #492, #493, #498, #501).
- **`spec-to-pr` Ship and Revise push in the background and verify the remote head,** and Revise
  round 1 dispatches Agents by default (#479, #485).
- **Read-only agents may run beside the base-branch verification** (no writes to the checkout;
  their own scratch folder is allowed), and a subagent brief tells agents to send one final report
  and set no timers (#481, #497).
- **A dead helper is removed.** The unused `default_base_branch` function leaves `_dispatch_lib.py`;
  `probe_state.py`'s resolver is the one base-branch resolver in the plugin (#499).

### Fixed

- **`ask-broad-git-add` and `ask-plugin-cache-edit` close their last review gaps.** `git add */`
  now asks, a `GIT_DIR=` in another command no longer silences an add, a worktree-side rename no
  longer hides a stray file, a parser failure prints one line on stderr, and file names in the ask
  are escaped so a name cannot trip the Copilot adapter's deny. The cache guard also covers
  `synced/` copies and matches case-insensitively on macOS and Windows (#541).
- **Guards see executed command substitutions in quoted spans.** `echo "$(git reset --hard)"` and a
  backtick form now reach `ask-destructive-git` and `block-worktree-path-escape`, and the dispatch
  library scans the inside of `$(...)` and backticks (#495).
- **Guard scans are linear on hostile input.** The heredoc scans in `block-unsafe-recursive-delete`
  and `warn-heredoc-escape-mangling` (#502), the tokenizers in `block-cd-in-bash` and
  `block-unsafe-recursive-delete` (#503), and `warn-comment-dates` (#505) no longer grow
  quadratically with input length. `block-unsafe-recursive-delete` no longer tokenizes a very large
  segment: one that may be a recursive delete is blocked rather than allowed (#503).
- **The git guards read global options in linear time.** `ask-destructive-git` and
  `warn-stray-scratch-artifact` matched `git <global options> <subcommand>` with one regex, which
  grew quadratically on a 28 KB `git -c git -c git ... status` (25 s) and exponentially on
  `git -c -c -c ... x` or a run of `--git-dir=x`, past the hook timeout, which lets the command
  through. The shared `GitInvocation` matcher finds the same matches in linear time (#528).
- **The Bash dispatcher asks, unscanned, for a command over 500,000 characters.** A hook killed at
  the timeout lets the command through, so past the cap the dispatcher answers with one `ask`
  naming the size and the cap, before the first guard runs. The Copilot adapter keeps that as an
  ask (#504).
- **The pre-push guard checks a push to a URL** against the default branch of the remote whose
  fetch or push URL matches it, not only a named remote (#482).
- **`check_spec_proof.py`** tracks code fences by marker and drops a closing `#` run from
  requirement and scenario names, including a name that is only a `#` run (#486, #497).
- **Worktree teardown checks for files it cannot recover.** `multi-pr`'s cleanup lists a
  worktree's untracked and gitignored files first and removes it only when the list is empty or the
  user accepts it; `new-worktree`'s manual teardown skips a worktree that holds such files (#485).
- **`/cla:cla-setup` reads the change budget sentence as the checker does.** A config that
  capitalises "At most N requirements" is no longer listed as missing the budget, and a
  commented-out budget line no longer counts as carrying it (#536).
- **`check_spec_proof.py` budget counts.** A `Budget: protected` line inside a code fence in
  `proposal.md` no longer selects the protected budget, and a byte-order mark no longer adds a word
  or hides a requirement heading on line 1. It still checks every active change whatever `--base`
  or `--tests` says, and now says why (#536).
- **Proposal size in review and authoring.** The review checklist's ~400-word proposal Suggestion
  leaves out the `## Open questions` and `## Risks noted` sections the `multi-spec` authoring brief
  asks for, and the brief keeps `## Risks noted` to about 5 lines; the seeded rule is unchanged (#536).
- **The design snapshot is never read with `git show HEAD:<path>`** in the shared review sweeps,
  which had softened it to "avoid"; all three snapshot sites now agree (#536).
- **`multi-spec` finds an existing `docs/propose-<slug>` branch by its exact name**, through
  `ship_check.py preflight`; `git ls-remote --heads` also matched a longer name ending in it (#536).
- **`chain_check.py` finds a submodule's run notes** from a relative `--notes`; a bare-repository
  layout still exits 2 and now says to pass an absolute path. The chain merge steps name the fork
  workflow as a known limitation: every merge there stops as `not opened by this chain` (#536).

### Development

Not shipped to a repo that installs the plugin: test and fixture work (#487 Copilot-guard allow and
deny tests, #496 `warn-comment-dates` branch tests, #508 mnemo spec-writing benchmark and the CLA
foundation decisions, #518 faster suite with cached git fixture repos and the gate at `-n 4`);
specs and docs (#480 and #490 guard decisions and new specs for AGENTS.md, cla-setup, copilot-cli,
git-guards and guard-warnings, #494 drift fixes and the 2.2.3 and 2.3.0 changelog entries, #514 the
foundation checklist, #521 the mnemo benchmark run of the finished plugin, #488 requirement shape in the `plugin-distribution` and `review-agents`
specs); the repo's own OpenSpec skills regenerated for OpenSpec 2.0, with the old
`/opsx:*` command files removed (#506); and the `/release` skill, which now asks one question, with
a "Don't release" option, before any edit (#517), and runs the test gate at `-n 4` (#518). The
rule ledger re-tags its catch-all `shipped to other repos` entries to their real areas, and its
test catches `mustn't`, scans shipped JSON comments and fails on a not-a-rule fragment that spans a
rule (#536).

## [2.3.0] — 2026-11-04

### Added

- **Copilot CLI guard hooks:** separate Agent Plugins 1.0 `PreToolUse`/`PostToolUse` wiring
  (`com.github.copilot/hooks/hooks.json`, `copilot-pretooluse.py`, `copilot-posttooluse.py`, and a
  PowerShell Python probe) runs the CLA guards under Copilot CLI. Claude's hook configuration is
  unchanged (#474).

### Changed

- The docs record the live validation of the Copilot CLI install and helper agents, and name what
  was not live-tested (#473, #476).

## [2.2.3] — 2026-11-02

### Changed

- Merge prompts name the target; lite-pr's review tier is renamed; the review brief states its
  constraints (#452).
- The final test run is sized to the change, and the `[y/n]` line names the item (#448, #449, #450).
- Shipped prose is written in neutral terms, not one repo's domain and layout (#432, #460), with
  five prose cleanups in lite-pr, spec-to-pr and review-change references (#433, #461).

### Fixed

- `ask-destructive-git`'s stash check has its own handler and a reason that covers several
  directories (#453).
- `check_spec_proof.py` pairs a code span over a lazy continuation line (#455), reports a
  three-part marker that two readings both prove (#456), and exits 2 on a closed stdout under
  Python 3.14 (#451).

## [2.2.2] — 2026-10-30

### Fixed

- `ask-destructive-git`: an inline `ALLOW_PR_MERGE=1` authorizes only the `gh pr merge` it
  heads. A prefix in any other segment of the command used to silence the merge prompt.
- `ask-destructive-git` asks before a push that skips the `pre-push` guard: `--no-verify`,
  `core.hooksPath` set by `-c`, `git config` or `GIT_CONFIG_*`, or an inline `ALLOW_PUSH_TO_MAIN=1`
  (quoted or not).
- The `pre-push` guard also refuses the remote's own default branch, not only `main` and
  `master`.
- Both dispatchers ask instead of failing open when `_dispatch_lib` fails to load or the
  dispatcher crashes; the old exit 1 let every guarded call through.
- `block-cd-in-bash` catches `{ cd x; }`, `builtin cd`, `command cd`, `time cd`, `! cd`, a
  backslash-escaped `cd`, and `cd` after `if`, `then`, `elif`, `else`, `while`, `until` or `do`
  at a command position.
- A dispatcher keeps a guard's block when formatting its message fails, and logs the full
  traceback when it fails closed.
- Two block messages no longer cite a session memory an installing repo does not have.

### Changed

- The plugin is MIT licensed; both manifests say `"license": "MIT"` instead of `"UNLICENSED"`.
- The Claude Code manifest's description no longer calls CLA proprietary or says it loads only
  through `--plugin-dir`.

## [2.2.1] — 2026-10-26

### Changed

- Reviews use the `pr-review-toolkit` agents (`code-reviewer`, `silent-failure-hunter`,
  `comment-analyzer`); CLA's three cloned reviewer agents are removed. The dispatching skill saves
  the diff to a file and forbids git commands and edits in the brief (#426).
- `cla-setup` asks the test-proof question, reports what each seed step did, writes a clean
  spec-map scaffold, and seeds the tasks rule that matches the chosen granularity (#425).
- `codify-learnings` asks one question per turn and compares scores only on matched inputs (#423).

### Fixed

- `check_spec_proof.py` accepts the three-part scenario marker
  `scenario: <spec> / <requirement> / <scenario>` (#427).
- `check_fact_paths.py` hints at where a stale relative example path really lives (#428).
- `probe_state.py` finds a tool through `shutil.which`, so a Windows `.cmd` shim such as
  `openspec` is no longer reported missing (#424).

## [2.2.0] — 2026-10-25

### Added

- Skills read and write both `CLAUDE.md` and `AGENTS.md` in an installing repo (#419).

### Changed

- `shape-decision` stops once the decision is clear, backs each axis with evidence, and moves its
  question forms to a reference file (#417).
- The reviewer agents say which line number the `line` field means (#420).
- OpenSpec skills and commands refreshed for OpenSpec 1.15.0 (#418).
- Docs: the catalog pin, the lite-pr steps and the shared references are current (#421).

## [2.1.2] — 2026-10-24

### Changed

- Prose cleanups across the shipped skills, from the review of the spec-organization research
  (#409, refs #408).

## [2.1.1] — 2026-10-17

### Added

- **GitHub Copilot CLI, experimental and untested in a live Copilot CLI:** a Copilot catalog and an
  Agent Plugins 1.0 manifest (#390), the helper agents as Copilot profiles (#396), and install docs
  that say what is untested (#400). Tracked in #302.
- `check_spec_proof.py`: ties each requirement a branch adds or changes to a test, and checks the
  spec size limits (#365). It also notes a spec Purpose without a `**Serves:**` line (#384).
- A spec map that links capabilities and workflows to the specs, checked by `check_spec_proof.py`
  (#395).
- Every OpenSpec change carries a task to update the repo's docs (#389, #397, #399).
- `ask-destructive-git` asks before a saving `git stash` during a merge, cherry-pick or revert
  (#404).
- `multi-pr` re-checks a later change's `path:line` cites after earlier merges
  (`check_cite_drift.py`, #361).
- spec-to-pr and lite-pr re-review the fix of a high-risk Important finding (#356).
- A change that finds the spec and the code disagree fixes both in the same change (#363).

### Changed

- Mutation testing is opt-in: run when the owner asks or a guard hook is rewritten (#366).
- The `cla` launchers default to Sonnet (#402).
- `cla-setup`'s seed block ships as a Python script, because a Bash command that long is cut off on
  Windows (#388, fixes #385).
- The retro splits Revise's round-2 yield by what started the round (#362).

### Fixed

- The Implement brief's scope is checked against every path `tasks.md` names (#360).
- Robustness gaps in `meter.py`, `check_fact_paths.py` and `probe_state.py` (#359).
- Weak guard tests tightened and two mutation batches repaired (#358).
- `check_spec_proof.py` reports requirements with no scenario and unclosed code fences (#367).
- multi-spec grades a batch's total claims; diagnose handles a retry that fails on a new cause
  (#355).
- shape-decision checks outside services and earlier research (#354).

## [2.1.0] — 2026-10-13

### Added

- **Risk-sized review:** the PR's `Risk:` line picks the reviewers and their models (#324).
- `cla-setup` writes `.claude/rules/cla-economy.md`, so an agent outside any skill still reads the
  cost rules (#326).
- Artifact caps and behaviour-stated tasks in the seeded OpenSpec rules; review-change flags a task
  that names a line and an artifact over its cap (#328).
- `meter.py`, a dev-only meter of the tokens a session transcript records (#327).
- codify-learnings moves its oldest lessons to an archive file that its search still reads (#332).
- annotate opens an OpenSpec change on an overview, shows each MODIFIED requirement's diff against
  the main spec, sets REMOVED requirements apart, and has browser tests for the page (#320).
- Read-only copies of the reviewer agents (#344), later removed in 2.2.1.

### Changed

- lite-pr loads its rare rules (measured-by, mutation gate, diagnose escalation) only when they
  apply (#329).
- lite-pr's Test phase gets one retry, then hands off to `diagnose` (#330).
- spec-to-pr checks remote CI with commands first and checks the archive after it runs (#331); the
  wait is one background watch under a 15-minute watchdog (#343).
- A Review verdict is seconded on RETHINK or a Critical finding, not on a self-judged borderline
  case (#341).

### Fixed

- `check_fact_paths.py` skips machine-local files and reports a path under a renamed or removed
  top-level directory (#333, #342).
- `cla-setup` recognises quoted retired rules; the overlay test is safe in a worktree (#340).
- Review-sizing follow-ups (#334).

## [2.0.0] — 2026-10-09

A simplification release: fewer skills, ledgers and checks, and every one that stayed has a reader.
Unless noted, every change below came in #315.

### Breaking

- `cla-setup` replaces `cla-init` and `sync-context`. Overlays become optional and nothing seeds
  one. Run `/cla:cla-setup` once after upgrading.
- `codify-retro` is deleted; `codify-learnings` escalates a rule that failed again instead.
- project-review's mechanical checks and the Node test suite are deleted.
- `multi-pr` merges through one shared chain-merge reference with head-commit guards, and drops its
  two alternative merge policies.
- Ledgers and fields with no reader are retired; chain run notes stay local and untracked.

### Changed

- The live specs are split into six capabilities and rewritten at outcome level, with authoring
  rules that keep new specs short and plain (#308–#314, from issue #293).
- Run records are validated when written, with a script to migrate old-shape records.
- Revise's second round runs after every fix commit, with a narrower comment-analyzer.
- spec-to-pr-retro is slimmed, and Handoff prints a one-line nudge when recent runs keep hitting a
  cap.
- The always-loaded context shrinks: shorter descriptions, output style and `CLAUDE.md`, measured
  with the new `measure_load.py` (#301, #303–#307).
- `CLAUDE.md` holds rules only; reference and history move to the developer guide.
- OpenSpec upgraded to 1.14.0, then 1.14.1 (#285, #292).

[Unreleased]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.2.2...HEAD
[2.2.2]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.2.1...cla--v2.2.2
[2.2.1]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.2.0...cla--v2.2.1
[2.2.0]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.1.2...cla--v2.2.0
[2.1.2]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.1.1...cla--v2.1.2
[2.1.1]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.1.0...cla--v2.1.1
[2.1.0]: https://github.com/crisradu75/logic-artisan/compare/cla--v2.0.0...cla--v2.1.0
[2.0.0]: https://github.com/crisradu75/logic-artisan/compare/cla--v1.2.4...cla--v2.0.0
