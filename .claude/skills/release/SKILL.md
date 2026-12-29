---
name: release
description: "Cut a new release of the cla plugin: verify the preconditions (on the default branch, clean tree, green test suite, work already reviewed and merged), bump the version in the two plugin manifests, the two marketplace catalog refs, and the CLAUDE.md release line in one commit on a release PR, have the release-tag GitHub Action cut the tag on that PR's head commit, then merge the PR with a merge commit. Refuses rather than guesses when a precondition fails, and never moves a tag that has already been published. Triggers on /release or natural language like 'cut a release', 'publish a new version', 'tag a version', 'ship the plugin', 'bump the plugin version'."
argument-hint: "[major|minor|patch|<explicit version>] (default: ask)"
allowed-tools: Bash, Read, Edit, Grep, Glob
---

# /release — publish a new version of the plugin

It runs the same from a PC or a Claude Code cloud session: GitHub is reached only through `gh api`,
and a GitHub Action pushes the tag, because a cloud session cannot. What one machine cannot do is
run the other platform's tests: Step 1 needs a gate line from Linux and one from Windows, so from a
Linux cloud session the person running the release runs the gate on a Windows machine and pastes its line.

Cutting a release is a **five-file edit plus a tag**, and getting either half wrong is
expensive in a way ordinary mistakes are not: a published tag is what consumers have
already fetched, so it can never be corrected in place.

## The invariant that governs everything here

**A published tag is never moved.** A consumer that installed a tag has fetched that tree,
and moving the tag would change it under them. If a release turns out to be wrong, the
answer is always the next version, never the same one again.

Two consequences this skill enforces rather than advises:

- Start only from the default branch, and only from work that has been reviewed and
  merged. A tag on unreviewed work cannot be withdrawn. The tag goes on the release
  commit, whose only change over that reviewed branch is the version bump, the changelog and the setup stamp, and the
  release PR is merged with a merge commit so the tagged commit itself lands on it.
- Tag before merging. The merge is what makes the catalogs name the new tag, so the tag
  is on `origin` first and the catalogs never name a tag that is missing.
- Never publish from a local-directory marketplace. The catalog is then read from a
  working tree, so a locally-bumped `ref` advertises a tag that may never have been
  pushed — the install fails with nothing visibly wrong in the manifest.

## Step 1 — Preconditions (all must hold; refuse otherwise)

Run these and read every result before proposing anything. If any fails, **stop and
say which one** — do not offer to proceed anyway, and do not "fix" a precondition as
part of the release.

```bash
git rev-parse --abbrev-ref HEAD
git status --porcelain
git fetch origin
git status -sb
pytest plugin-tests -q -n 4 --dist loadfile
openspec validate --specs --strict
python3 .claude/skills/release/scripts/check_shipped_tree.py
python3 .claude/skills/release/scripts/check_copilot_models.py
python3 .claude/skills/release/scripts/check_catalog_tags.py
```

| Precondition | Why it is not negotiable |
|---|---|
| On the repo's default branch | The release branch starts here. A tag on any other branch pins commits that may never merge; the release commit's only parent is this reviewed branch. |
| Working tree clean (`git status --porcelain` prints nothing) | An uncommitted edit is either in the release or it isn't; a dirty tree means nobody knows which. **Nothing is excluded, and nothing should be:** no pathspec, so the check covers the whole repo from any directory, and a half-resolved merge conflict shows up here too. The run ledgers under `cla.io/retro/` are written at a controlled moment and should be committed, not hidden. |
| Up to date with `origin` | Tagging a stale local branch publishes a tree that is not what `main` holds. |
| `pytest plugin-tests -q -n 4 --dist loadfile` fully green | There is no CI. This run, plus the spec validation below, is the whole gate that exists. |
| A `gate line:` from Linux (`linux`) and one from Windows (`win32`), both for the commit being released, each with `0 failed` | Because no CI runs and one platform's green run says nothing about the other. See "The two gate lines" below; a missing or failing line for either platform refuses the release. |
| `openspec validate --specs --strict` passes with no warning | It is the second command in CLAUDE.md's "Before opening a PR" gate, so the OpenSpec CLI is now a release precondition: without it on `PATH` this step fails and no tag is cut. |
| The work is reviewed and merged | See the invariant above. |
| The docs match the code since the last tag | Re-check every count and present-tense claim in `README.md`, `DEVELOPER-GUIDE.md` and `.claude/plugins/cla/README.md` against `git log <last-tag>..HEAD`, and fix them in a PR first. A release that ships stale counts needs a docs PR after it. |
| `check_shipped_tree.py` exits 0 | `git-subdir` has no exclusion field, so a stray dev asset in the plugin tree ships to every consumer — and a published tag is never moved. |
| `check_copilot_models.py` exits 0 | It verifies generated Copilot agent copies stay in step with their Claude sources and inherit the session model instead of pinning account-specific IDs. A source model alias without a defined inheritance policy, a stale profile, or an explicit Copilot model refuses the release. It is local-only; exit 2 means the sources could not be checked. Fix the source alias policy and regenerate the copies in a PR first, never as part of the release. |
| `check_catalog_tags.py` exits 0 | Every `ref` in both catalogs names a tag `origin` has. Exit 1 means an earlier release was merged but its tag never reached `origin`, so every consuming repo's `marketplace update` is failing now: stop, and have the owner push that tag from its merged release commit before any new version. Exit 2 means `origin` could not be asked, which is not a pass. |

**The two gate lines.** A full gate run ends by printing one line:
`gate line: <platform> <sha> <n> passed, <n> failed, <n> skipped`. The `pytest` run above prints this
machine's. The other platform's comes from the same command on a clean checkout of the same commit
there: run it if you can reach such a machine, otherwise the person running the release pastes the
line. Never write or edit a line yourself, because it is the only record that the run happened.
Accept a line only when all three hold:

- its platform is `linux` or `win32`, and the two lines name one each;
- its sha is the head of the default branch: `git rev-parse <sha>` prints the same as
  `git rev-parse HEAD`. A line reading `unknown`, one whose sha ends `+dirty` or `+moved` (a run on uncommitted changes, or a checkout that changed during the run), or one from an earlier commit, does not count, so a PR
  merged after a run means that run is done again;
- it reads `0 failed`, and its skipped count is that platform's number in
  `plugin-tests/expected-skips.json`: the run itself fails on any other count.

When one is missing or refused, stop, say which platform, and give the command to run there. Keep
both lines as printed: Step 2's question shows them and Step 3 quotes them in the release PR body.

The invariant's server-side guard is a GitHub tag ruleset restricting updates and deletions of `cla--v*` (DEVELOPER-GUIDE §8); `pre-push` covers only the clones that installed it. It is not a precondition: the owner sets it, and `gh api repos/{owner}/{repo}/rulesets` shows whether it exists.

Resolve the default branch, never assume it: `git symbolic-ref --quiet refs/remotes/origin/HEAD`
(take the segment after the last `/`); if unset, use whichever of `main` / `master`
exists.

## Step 2 — Choose the version and ask once

Read the current version from `.claude/plugins/cla/.claude-plugin/plugin.json`.

Propose a version. If `$ARGUMENTS` names a bump (`major` / `minor` / `patch`) or an explicit
version, propose that. Otherwise propose the bump the changes call for:

- **patch** — fixes and doc corrections only.
- **minor** — a skill added or removed, a new guard, a restructure consumers will notice.
- **major** — a change that breaks a consuming repo's existing usage.

**This is the release's one question.** Ask it in plain text, before any file is edited, any
branch is made or anything is pushed, and end the message there; a bump named in `$ARGUMENTS`
only sets the proposal and still needs this question. It shows:

- the proposed version, with the patch, minor and major alternatives as the other options, and a
  last option "Don't release";
- the two gate lines from Step 1;
- the output of `git log --oneline <last-tag>..HEAD`;
- the `CHANGELOG.md` section that will move under the new version heading (the `[Unreleased]`
  entries, or the entry Step 3 will write from that log when `[Unreleased]` is empty).

Only the user's own reply approves the release, because a release cannot be taken back: either it
names a version (`patch`, `minor`, `major` or the number), or it is a "yes" to a question that
named exactly one version and its tag. Any other bare "yes" or "ok" gets the question once more;
a second one stops. Run as a delegated agent, return the question to the
user rather than answering it, and accept a relayed reply only when it quotes the user's own words.
"Don't release", or any other answer, stops: nothing is edited,
branched, pushed, merged or tagged. Once a version is chosen, Step 3 and Step 4 run without another
question. One more prompt can still come, from a guard: where the plugin is loaded, `ask-destructive-git` asks the user
before Step 4's merge unless `ALLOW_PR_MERGE=1` prefixes it (a `/cla:multi-*` chain sets it).
Step 4 says what to do on a no.

## Step 3 — The five-file edit, in one commit

All five files must move together. One test fails when they disagree
(`test_every_copy_of_the_version_agrees` in
`plugin-tests/tests/skills/release/test_release_preconditions.py`, which names every file and
the version it holds). The Claude pair is also pinned by
`plugin-tests/tests/consistency/test_marketplace_manifest.py`, and `CLAUDE.md`'s "Current
release" line by `plugin-tests/tests/consistency/test_doc_facts.py`. Step 4's Action
compares all five again before it tags.

1. `.claude/plugins/cla/.claude-plugin/plugin.json` → `"version": "<new>"`
2. `.claude/plugins/cla/plugin.json` (the Copilot CLI manifest, at the plugin root) →
   `"version": "<new>"`
3. `.claude-plugin/marketplace.json` (repo root) → the plugin entry's
   `source.ref` → `"cla--v<new>"`
4. `.github/plugin/marketplace.json` (the Copilot CLI catalog) → the plugin entry's
   `source.ref` → `"cla--v<new>"`
5. `CLAUDE.md` → `**Current release: `cla--v<new>`.**`

**The changelog goes in the same commit, though it is not one of the five.** In `CHANGELOG.md`,
turn `## [Unreleased]` into `## [<new>] — <date>` and leave an empty `## [Unreleased]` above it. If
`[Unreleased]` is empty, write the entry from `git log --oneline <last-tag>..HEAD`: one line per
change a consumer notices, with its PR number, under Added, Changed or Fixed. No test pins the
changelog, so this step is the only thing that keeps it current.

**The repo's setup stamp goes in the same commit too.** `cla.io/setup-stamp.json` records the plugin
version that last set this repo up, and the chains and `spec-to-pr` warn "stale" whenever it is
older than the running plugin. Step 3's command block refreshes it from the bumped manifest with the
repo's own `setup_stamp.py write`, after the five-file edit, so the release does not leave every run
here warning. It writes only when `.claude/rules/cla-economy.md` and `.claude/cla-orchestration.md` already hold the plugin's text. On
`NOT written` (exit 1) the stamp is left as it was and the release goes on, because a stale stamp
only warns; Step 5 reports the line. Do not hand-edit the stamp instead: the script writes it only
once both rules files are current, and a hand edit skips that check.

Then re-run the suite — the version-agreement test, the two manifest tests and the doc-fact
test are what confirm the five copies agree — and commit the five files plus `CHANGELOG.md` and the
setup stamp together:

**Branch BEFORE committing.** Step 1 put you on the default branch; committing there and
branching afterwards leaves the local default branch carrying a commit `origin` does not
have, and the `git pull` when Step 4 returns to it then refuses. Branch first and the
default branch never moves:

```bash
git checkout -b release/<new>
python3 .claude/plugins/cla/skills/cla-setup/scripts/setup_stamp.py write --root .
pytest plugin-tests -q -n 4 --dist loadfile
openspec validate --specs --strict
python3 .claude/skills/release/scripts/check_shipped_tree.py
git add -- .claude/plugins/cla/.claude-plugin/plugin.json .claude/plugins/cla/plugin.json .claude-plugin/marketplace.json .github/plugin/marketplace.json CLAUDE.md CHANGELOG.md cla.io/setup-stamp.json
git commit -m "release: <new>"
```

Path-scoped `git add`, never `-A`.

**The release commit reaches the default branch through a PR, not a push.** Push the
branch and open the PR, and note the `number` it prints: Step 4's `<pr>`. Do not merge it yet:
Step 4 tags its head commit first. The body quotes the two gate lines Step 1 accepted, as printed.
The line Step 3's own re-run prints is not one of them, because that run tested the uncommitted bump.

```bash
git push -u origin release/<new>
gh api -X POST repos/crisradu75/logic-artisan/pulls -f base=<default-branch> -f head=release/<new> -f title='release: <new>' -f body='Version bump: <old> → <new>. Gate runs on the commit this release is cut from: <linux gate line>; <win32 gate line>' --jq '{number,html_url}'
```

**Why a PR and not `git push`.** `hooks/git/pre-push` refuses a direct push to the default
branch. The hook's message names an `ALLOW_PUSH_TO_MAIN=1` override, and it is not the
answer here: that hatch is for a genuine emergency, and a release is a planned act, so
reaching for it is routing around a guard rather than complying with one.

## Step 4 — Tag the PR's head, then merge it with a merge commit

**The order is the point: tag first, merge second.** The merge is what makes the
default branch's catalogs name `cla--v<new>`. With the tag already on `origin`, there is
no moment when a consumer's `marketplace update` fetches a missing tag. The old order
(merge, then tag the merged commit) left that window open whenever the tag push failed,
and 2.0.0 and 2.4.0 both sat merged and untagged until the owner pushed the tag by hand.

**1. Tag the release commit, the PR's head.** Stay on `release/<new>`. First check the
PR can merge, because a pushed tag uses up the version: a PR that then cannot merge
costs a restart at the next patch version. Go on only when `mergeable` is `true`
and `mergeable_state` is `clean`; `null` or `unknown` means GitHub is still computing, so ask
again after a few seconds. On anything else, stop before tagging. Nothing is published
yet, so the branch can still take a fix: make it, re-run Step 3's checks, and come back.
The PR's `sha` must also equal `git rev-parse HEAD`; if they differ, the branch you are on is not
what the PR will merge, so stop. Then run the Action's own check here, the last cheap moment
before an irreversible step, and start the Action only if it exits 0:

```bash
git fetch origin
gh api repos/crisradu75/logic-artisan/pulls/<pr> --jq '{mergeable,mergeable_state,sha:.head.sha}'
git rev-parse HEAD
python3 .claude/skills/release/scripts/cut_release_tag.py --commit "$(git rev-parse HEAD)"
gh api -X POST repos/crisradu75/logic-artisan/actions/workflows/release-tag.yml/dispatches -f ref=<default-branch> -f "inputs[commit]=$(git rev-parse HEAD)" -F return_run_details=true --jq .workflow_run_id
gh api repos/crisradu75/logic-artisan/actions/runs/<run-id> --jq '{status,conclusion,html_url}'
python3 .claude/skills/release/scripts/check_catalog_tags.py --expect cla--v<new>
```

**The Action (`.github/workflows/release-tag.yml`) runs on the default branch**, so the check that
decides is the reviewed one. It refuses unless the commit is the head of `release/<new>`, all five
version copies agree, the version is higher than the default branch's, only the files Step 3
commits have changed, and the five version files changed in nothing but the version. Then it pushes the annotated tag `cla--v<new>`. Read the run again every 10
seconds or so until `status` is `completed`, for up to 15 minutes. When `conclusion` is not `success`,
read the reason, which starts `REFUSED` or `NOT DONE`:

```bash
gh api repos/crisradu75/logic-artisan/actions/runs/<run-id>/jobs --jq '.jobs[].id'
gh api repos/crisradu75/logic-artisan/check-runs/<job-id>/annotations --jq '.[].message'
```

On `REFUSED`, fix what it names or stop. If the answer to the start was lost, or the reason is
`NOT DONE` or missing, start the Action once more: a tag already on this commit counts
as success, and a tag on any other commit is refused.

On the release branch the working tree's catalogs already name `cla--v<new>`, so
`check_catalog_tags.py --expect cla--v<new>` passes as soon as the tag is on `origin`,
and fails before. Do not merge until it exits 0.

**If the tag push fails, stop and do not merge.** The default branch's catalogs still name the
previous tag, so consumers are unaffected. Say that nothing is published only when the run has
completed and `check_catalog_tags.py --expect cla--v<new>` exits 1. While the run is still going, or
on exit 2, say it is unknown whether the tag exists: a late push still uses up the version. Leave the PR open, give the owner the run's
`html_url`, and report the release as not done. If GitHub Actions itself is down, the owner can push
the same tag from a PC, on `release/<new>`, with `claude plugin tag .claude/plugins/cla --push`.

**2. Merge the PR with a merge commit, pinned to the tagged commit.** Where the plugin is
loaded, `ask-destructive-git` asks the user before this command unless `ALLOW_PR_MERGE=1` prefixes it. Never add that prefix
yourself, in a release or any other hand-run merge, because it removes the user's last check;
only a `/cla:multi-*` chain sets it. **If the user
says no, do not merge.** The tag is already published, so this version is used up: close
the PR, leave the tag, restart at the next patch version as described below, and say so
in the report.

```bash
git fetch origin tag cla--v<new>
gh api -X PUT repos/crisradu75/logic-artisan/pulls/<pr>/merge -f merge_method=merge -f "sha=$(git rev-parse 'cla--v<new>^{commit}')" --jq '{merged,sha}'
```

**`merge_method=merge`, never `squash` or `rebase`, for a release PR.** Both of those write a new commit
on the default branch, so the tagged commit would never be on it, and the
`merge-base --is-ancestor` check below fails on a tag that points off the branch.
`sha` makes GitHub refuse the merge if the PR's head is no longer the
tagged commit.

**If the PR needs another commit after the tag is pushed** (a conflict, a review
change, a refused merge, a head that moved), the release restarts as a new version.
Do not add the commit to this PR and do not move the tag: **a published tag is never
moved**, even one the catalogs never named. Close the PR without merging
(`gh api -X PATCH repos/crisradu75/logic-artisan/pulls/<pr> -f state=closed`), leave `cla--v<new>` where it is, and start again at
Step 1 with the next patch version; that release's changelog entry says `<new>` was
tagged but never released. `hooks/git/pre-push` refuses a tag delete or move, and its
`ALLOW_TAG_REWRITE=1` override is not part of a release.

**3. Return to the default branch and confirm.**

```bash
git checkout <default-branch> && git pull --ff-only
python3 .claude/skills/release/scripts/check_catalog_tags.py --expect cla--v<new>
git fetch origin && git merge-base --is-ancestor cla--v<new>^{} origin/<default-branch>
```

**This is the release's postcondition: the release is not done until
`check_catalog_tags.py` exits 0.** It asks `origin` for its tags and fails on every
catalog `ref` that names one `origin` lacks. A tag that exists only in the local clone
counts as missing, because a consumer cannot fetch it. `--expect` also fails a
catalog still naming the old tag, so a checkout that was not pulled cannot pass on the
previous release. Exit 1 means the tag did not reach
the remote, and consumers get an install failure with nothing visibly wrong in the
catalog: push the tag (never a different commit under the same name) and re-run it.
Exit 2 means `origin` could not be asked, which proves nothing. Treat either as a failed
release, not a cosmetic problem, and do not go on to Step 5's success report.

The last command asserts the tag is *on* the default branch — the property that actually
matters, and the one a squash merge breaks. Do not compare the tag's sha with the default
branch's head instead: the merge commit always sits above the tagged commit, and any
unrelated PR merged since moves the head further, turning a correct release into an
apparent failure. The `git fetch` is not optional, because Step 1's fetch predates the
merge being checked.

## Step 5 — Report

Report success only after Step 4's `check_catalog_tags.py` exited 0. If it did not, report
the release as not done, with its output and the commands still to run.

State: the version cut, the five files bumped plus `CHANGELOG.md`, the setup stamp's line from Step 3
(on `NOT written`, its reason and "run /cla:cla-setup in a PR"), the tag pushed and
confirmed, and the
commands a consumer runs to pick it up (`claude plugin marketplace update cris-logic-artisan`, then
`claude plugin update cla@cris-logic-artisan` and a restart, for Claude Code; for
GitHub Copilot CLI, which is untested, `copilot plugin marketplace update` then
`copilot plugin update cla`). If any
precondition was waived — it should not have been — say so prominently.

## When NOT to use

- To fix a release that is already published. Cut the next version instead.
- To tag work sitting on a feature branch or an open PR. The one PR this skill tags is
  its own release PR, whose only change is the version bump, the changelog and the setup stamp.
- To bump a version without releasing it: the five-file edit exists to be atomic with
  the tag, and splitting them is what leaves the catalog advertising a tag that does
  not exist.
