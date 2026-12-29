# Economy rules

Tokens are money. These rules keep an agent's cost down without dropping quality. They apply to any
agent working in this repo, inside a skill or not. The setup step that wrote this file (`/cla:cla-setup`) replaces it
on every run, so edit nothing here: a change belongs in the repo's own instruction file (`CLAUDE.md` or `AGENTS.md`).

## Model by task

Pass an explicit `model:` on every dispatch, and pick it by the task.

- **A cheap model (Haiku):** sweeps and mechanical work. That means doc sweeps, renames, version
  bumps, greps and inventories, and issue comments drafted from text already in hand.
- **Sonnet:** the default for authoring.
- **An agent that implements** (a task, its tests, a decided fix, review findings or a small fix
  PR) takes its model from the implementer table below, by the same risk call as the reviews.
- **Opus:** only where judgement carries real risk. That means the independent review of a
  high-risk batch (the review-sizing table below sets each review's model), money logic, writes
  to files a user owns, and score or gate changes, plus one focused re-check when a fix round adds
  production code in those areas.

## Quality floor

Never cut these to save tokens.

- A claim about existing code cites a file and line read in this session.
- Protected rules (what the Stakes section of `cla.io/project-facts.md` names, or with no such section money, personal data, accessibility, the user's own files, and anything shipped to other repos; always security, safety of writes to a user's files, and honesty claims) are never dropped in a rewrite.
- Real-file check: every reader or parser a change touches is also run read-only on copies of real
  input files, never writing to a user's folders. Fixtures copy the real layout with personal data
  redacted.
- Real fixture first: capture a real response or input file before setting a threshold or marking
  a field optional. An inferred rule can fire on every healthy record.
- Mirror-model contract tests (a local model copied from an external schema) run one way: a field that is optional upstream must be optional in
  the local mirror, list elements and `X | None` included. Never strip optionality from both sides
  before comparing.
- Debris check: after the final test run, nothing the tests created remains outside the test
  framework's temp directory. The debris rule below gives the command. A test that writes there is
  fixed in the same change.
- A score- or gate-moving change ships only after the owner approves a before/after comparison on
  real inputs.
- A change that claims not to move a score, ranking or gate proves it: run the old and new code on
  the same inputs, including NaN, infinite and null ones, and compare the results.
- A refactor of code that writes user files carries a byte-identical proof: extract the base
  revision with `git archive`, run old and new code on identical copies of the fixtures, and assert
  the same output bytes and exit codes.
- When the work lands, remove merged worktrees, scratch copies of real files and temp debris, after
  one yes/no from the owner.

# Orchestration cost rules

Cost rules for an orchestrator that dispatches agents and runs tests. Tokens are money, so each
rule below saves some without dropping quality.

1. **Name the model on every dispatch.** Every `Agent` call passes an explicit `model:`. A forgotten
   one silently inherits the session model. Choose the model by the task.
2. **Write a complete first brief.** Put every known item and every standing rule in it. Ask for a
   report of about 300 words. A finding added after review costs a full build-and-review cycle.
3. **Test narrowly, then once, sized to the change.** While iterating, run only the touched test
   files. Run one final verification on the final commit. The orchestrator re-verifies that
   commit itself, at the same size, before it offers a merge. Size the run on the whole diff:
   - Use the targeted gates only when every changed file is docs, config or infra-as-code.
     Config and infra-as-code qualify only when neither the build nor the test suite loads them.
     The targeted gates are lint and typecheck where the repo has them, plus the tests and checks
     that read the changed files.
   - Any other diff gets the full suite once. When unsure, treat the change as code.
   - A verification policy in the repo's instruction file (`CLAUDE.md` or `AGENTS.md`) or in
     `cla.io/project-facts.md` replaces the two bullets above.
   - A skill whose merge gate names the full suite or the full gate keeps it for that merge. Apply
     that gate as the skill words it, including any skip the skill states. A repo policy may add
     to that gate but never shrink it.
4. **One PR at a time per area.** Different areas can run in parallel. Two PRs in one area cause
   rebases and version-bump clashes.
5. **Hand off a long chat.** When the orchestrating chat grows long, write a handoff file and
   continue in a fresh session instead of carrying the old context.
6. **Give each implementer the model the implementer table sets.** That table sits with the
   review-sizing rules and judges a task by the same risk signals.
7. **Check for debris around the last test run on the final commit.** Iterating runs need no
   snapshot; a re-run after a review fix is the new last run and takes its own. Before that run,
   save the output of
   `git status --porcelain --ignored --untracked-files=all` outside the repo, in a scratch or temp
   directory. Run it again after, and diff the two. Any new line is debris, so report it. Ignored
   caches and virtualenvs that were already present show in both lists and cancel out. Ignore interpreter
   caches (`__pycache__/*.pyc`) in the diff only for `__pycache__` folders beside tracked `.py` files, and delete the half-written `*.pyc.<digits>` files under `__pycache__/` that
   parallel workers leave. A missing before snapshot means the check did not run, so warn.
8. **Give each parallel agent its own scratch folder.** Use `scratchpad/<change-name>/` and name it in
   the brief. Agents that share a folder overwrite each other's files, such as a PR body. Keep
   `scratchpad/` in the repo's `.gitignore`. Rule 7's check lists ignored files one by one, and an
   empty folder not at all, so the files agents write there show as new lines in the after list:
   leave the lines under `scratchpad/` out of rule 7's diff.
9. **Give each parallel agent its own copy of a shared test environment.** Examples are a database
   or a port. Avoid making agents queue on a lock: it serialises them. Remove the copies when
   the agents finish.
10. **Run full test suites one at a time across parallel agents.** Rule 3 sets the scope for each
    agent: its own area while iterating. Never let two full suites run together. After the merges,
    the orchestrator verifies the base branch once. Rule 3 sizes that run over every merged diff:
    the full suite if any merged diff falls outside the targeted case.
11. **Plan the merge order up front, and merge one PR at a time.** Only the last PR in the order
    edits a file that several areas share. Earlier PRs list the lines they need in their body.
    The last PR applies them, so no merge leaves the next PR conflicting.
12. **Check GitHub for PR state.** Read it with `gh api`, which also works in a cloud session,
    rather than waiting on an agent's report, which can be stale (pass `--hostname` when the repo is
    not on `gh`'s default host). `repos/<owner>/<repo>/pulls/<n>`
    says whether the PR is open or merged (`state`, `merged`) and gives its head commit. For green,
    read that commit's `repos/<owner>/<repo>/commits/<sha>/check-runs` and
    `repos/<owner>/<repo>/commits/<sha>/status`, every page. A status of `pending` with a
    `total_count` of 0 means no statuses, not a wait. No checks in either may mean none have registered yet, just after a push: wait once
    and query again. Still none means the repo runs no CI for this PR. Any other error means the
    state is unknown, so do not treat the PR as green.
13. **Plan for an agent that cannot push.** A guard hook or a deleted shared file can block it.
    The agent reports and stops. The orchestrator then pushes the branch and opens the PR.
14. **Read-only agents may run beside the base-branch verification.** An agent that only reads, such
    as a review or an analysis, can run while the orchestrator's single verification of the base
    branch (rule 10) is live. Read-only means it writes nothing to the checkout; files in its own
    scratch folder (rule 8) are allowed, because rule 7's diff leaves them out. An agent that edits
    the checkout, runs tests, or shares the test database (unless it has its own copy, rule 9)
    waits for the verification to end. Rule 10 still holds:
    one full suite at a time.

## Review sizing by risk

This section holds the ONE review-sizing table. No other skill file copies a row. A round is one
review pass over the pull request; round 1 is the first.

**The risk call.** The agent that opens the pull request judges the risk from the diff. It does not
read a per-repo list. A diff is high risk when it shows any of these signals:

- writes or deletes of files or data
- money or scoring
- auth or secrets
- guard hooks and checkers
- concurrency
- agent definitions
- prose (a skill, prompt or instruction file) that adds, removes, weakens or rewords a rule guarding
  a protected area; the protected areas are the ones the round-2 paragraph below lists. A change
  touches "anything shipped to other repos" only when breaking it makes what ships misbehave in a
  repo it was not written in, not merely because the changed text ships

**Unsure means high.** A missed defect in a high-risk diff ships, so doubt goes to the stronger
review.

**Other prose is low risk.** A diff to skill or prompt prose that adds, removes, weakens or rewords
no rule guarding a protected area, changes no guard hook, checker or agent definition, and shows no
other signal above (such as a new write, delete, merge or force-push step), takes the low-risk docs
row.

**The PR-body line.** The pull-request body carries one line: `Risk: <level> — <reason>; reviewers: <list>.`
It stays on one line, so a grep over PR bodies can audit the call. The first review pass reads this
line. It raises the level to high if the diff shows a signal the line missed.

**A missing line means high.** If the line is missing, unreadable or names an unknown level, treat the
diff as high risk. Say so in your report.

| Risk | Reviewers | Model |
|---|---|---|
| Low risk, docs | `comment-analyzer` | Sonnet |
| Low risk, code | `code-reviewer` | Sonnet |
| High risk | `code-reviewer` + `silent-failure-hunter` | Opus |

On a high-risk diff that is **prose-dominant** (more changed lines in files that steer an agent
than in all other files combined, counted by changed lines per file; files that steer an agent are
skill, prompt and agent-definition files, inside `skills/` or not, while a README or docs-tree file
outside `skills/` is not one), add the skill reviewer (`plugin-dev:skill-reviewer`, where
installed) on Opus to the high-risk reviewers.

**A second review pass** (round 2) runs only after round 1 applied a protected-area fix
(a fix touching a protected area: what the Stakes section of `cla.io/project-facts.md` names, or with no such section money, personal data, accessibility, the user's own files, and anything shipped to other repos, with "anything shipped to other repos" read as the prose signal above limits it, and always security, safety of writes to a user's files, and honesty claims; or a guard hook; or a re-entry for still-open
findings), and only while the repo's limit on review passes allows it. Round 2 reviews the
fix diff with the same reviewers, at round 1's final level, never lower (judged after any raise or missing-line default).

**The implementer's model.** The same risk call sets the model of an agent that implements: one
that edits files and runs tests, such as a coding delegate, an agent that applies review fixes, or
the author of a small fix pull request. Judge the work before it starts, from what it will change,
by the signals above; unsure means high. A fix applied after a review round uses that round's
final level. This is the one implementer table; other files point here.

| Risk | Implementer model |
|---|---|
| Low risk | Sonnet |
| High risk | Opus |
