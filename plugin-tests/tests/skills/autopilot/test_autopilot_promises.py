"""What `/cla:autopilot` promises, pinned to the shipped sentences that make each promise.

The skill is prose a model follows, so each promise lives in a sentence of its SKILL.md (or of the
shared merge steps it follows "as written"). Each test below fails when that sentence is dropped or
weakened. The `autopilot` spec states the same promises at outcome level.
"""

from __future__ import annotations

import re
from pathlib import Path

_SKILLS = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills"
_SKILL = _SKILLS / "autopilot" / "SKILL.md"
_CHAIN_MERGE = _SKILLS / "_shared" / "references" / "chain-merge.md"
_CLEANUP = _SKILLS / "_shared" / "references" / "cleanup.md"
_LITE_PR = _SKILLS / "lite-pr" / "SKILL.md"
_SOURCE_AFFECTING = _SKILLS / "_shared" / "references" / "source-affecting.md"


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _section(title_start: str) -> str:
    """The flattened body of the `## ` section whose title starts with `title_start`."""
    text = _SKILL.read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.MULTILINE)
    found = [p for p in parts if p.startswith(title_start)]
    assert len(found) == 1, f"expected one section starting {title_start!r}, found {len(found)}"
    return " ".join(found[0].split())


def _assert_all(text: str, phrases: list[str]) -> None:
    missing = [p for p in phrases if p not in text]
    assert not missing, f"autopilot no longer states: {missing}"


# requirement: autopilot / Every foreseeable question is asked before any work
def test_every_foreseeable_question_is_asked_at_the_opening_gate():
    _assert_all(_flat(_SKILL), [
        "Every question that can be foreseen is asked at the opening gate, before any work.",
        "After it, stop only when going on could destroy or corrupt work",
        "Other questions are saved for the end report.",
    ])
    gate = _section("2. Opening gate")
    _assert_all(gate, [
        "ask in one plain-text message (the opening gate), all before the first item starts",
        "Each item: id, route, `depends_on`",
        "Every clarification, design choice and unconfirmed assumption an item depends on, each with a "
        "recommended option.",
        "Every permission, credential or missing tool the run will need.",
        "Every irreversible or costly step the scope calls for, one yes or no each.",
    ])
    # The gate comes before the per-item loop, so no item can start ahead of it.
    text = _SKILL.read_text(encoding="utf-8")
    assert text.index("## 2. Opening gate") < text.index("## 4. Each item")


# requirement: autopilot / Merging needs a yes for this run
def test_merging_needs_a_yes_that_covers_this_run_only():
    gate = _section("2. Opening gate")
    _assert_all(gate, [
        "every pull request that passes validation is merged, protected areas included. This needs a yes, "
        "and the yes covers this run only.",
        "The gate runs even when the invocation says not to ask, because it is where merging is authorized.",
    ])
    # Only an explicit `/cla:autopilot` starts a run that merges.
    frontmatter = _SKILL.read_text(encoding="utf-8").split("\n---", 1)[0]
    assert "\ndisable-model-invocation: true" in frontmatter


# requirement: autopilot / A choice nobody covered is settled without stopping
def test_an_uncovered_choice_is_defaulted_if_reversible_and_skipped_if_not():
    _assert_all(_flat(_SKILL), [
        "when it is reversible, take the option you would recommend, write it under `## Decisions made`",
        "When it is irreversible or costs money (deleting data, spending, a force push), skip that item and "
        "its dependents and ask at the end, unless the user approved that exact action at the opening gate.",
        "every decision taken without asking",
    ])


# requirement: autopilot / Each item takes the route its risk calls for
def test_each_item_is_routed_by_what_it_touches():
    rows = {}
    for line in _SKILL.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| (.+?) \| `(spec-to-pr|lite-pr|direct)` \|$", line)
        if m:
            rows[m.group(2)] = m.group(1)
    assert set(rows) == {"spec-to-pr", "lite-pr", "direct"}, rows
    assert rows["spec-to-pr"].startswith("Touches a protected area")
    assert rows["spec-to-pr"].endswith("or behaviour shipped to other repos")
    assert rows["lite-pr"] == "Any other change"
    assert rows["direct"] == "Trivial: a typo, a doc line, a version string"
    _assert_all(_flat(_SKILL), [
        "A route the user states wins.",
        "A trivial edit never goes straight to `<base-branch>`.",
        "`direct` → bundle trivial edits into one small branch and PR.",
        "One may instead ride with a related item that has not run yet",
    ])


# requirement: autopilot / A pull request with an open blocking finding or an unfinished review is never merged
def test_an_unfixed_blocking_finding_or_unresolved_review_is_never_merged():
    _assert_all(_flat(_SKILL), [
        "A PR no sub-skill reviewed (`direct`, or one this skill opened itself) first gets one review pass",
        "Only a PR with `review: clean`, from a run whose report carries no `Stopped:` line, goes on to merge; any other is left open",
        "**A PR with an unfixed blocking finding is never merged, because this run merges unattended and "
        "the defect would ship with nobody having accepted it:** it stays open, with the reason in its row, "
        "and its dependents are skipped.",
        "**A PR whose row says `review: unresolved` (a failed or missing reviewer) is never merged either, "
        "because nobody reviewed it:**",
        "A reviewer's `no diff reviewed` is a failed dispatch, not a review with no findings.",
        "Where one still stands after the retry, or a dispatched reviewer did not return at all (a reviewer "
        "shortfall), here or in a sub-skill's report, the PR was not reviewed, so write `review: unresolved`.",
    ])


def test_fix_rounds_are_capped_per_item():
    """A cost cap, not a spec outcome: the spec says only that a finding left after the fix rounds
    keeps the PR open."""
    _assert_all(_flat(_SKILL), [
        "**Two fix rounds per item, at most**, counting review findings and a red gate together.",
        "Stop after the first if the same failure comes back.",
    ])


# requirement: autopilot / A pull request that changes source merges only on a passing test gate
def test_a_merge_needs_a_green_gate_on_the_exact_head():
    text = _flat(_SKILL)
    _assert_all(text, [
        "Run it on exactly `head_sha`, with the tree clean",
        "Take the first line that matches the PR's whole diff:",
        "**A PR that changes source merges only on a green gate, because otherwise nothing tested the code "
        "being merged:** when the repo names no test commands its gate has nothing to run, and that is not "
        "a pass.",
        "| Changes source, and the repo names no test commands | nothing, and do not merge: "
        "`full gate unavailable` |",
        "| Touches a protected area | its own full run (smoke, then full) |",
        "Red → do not merge.",
        "the test gate below replaces its check \"The full Test gate is green on `head_sha`\". Every other check "
        "there applies as written.",
    ])
    # The protected-area row is matched before the targeted-tests row ("first line that matches").
    assert text.index("| Touches a protected area |") < text.index("| Has targeted tests:")


# requirement: autopilot / A pull request that changes no source is not held back by the test gate
def test_a_pr_that_changes_no_source_merges_on_a_clean_review():
    text = _flat(_SKILL)
    no_source_row = (
        "| Changes no source-affecting path (as that Test phase defines it) | nothing; record "
        "`gate skipped: no source-affecting paths`. The gate does not hold its merge back |"
    )
    _assert_all(text, [
        no_source_row,
        "**A PR that changes no source-affecting path is not held back by the gate, because the Test phase "
        "counts it as changing nothing the tests build or run:** it merges once step 6 lets it go on "
        "(`review: clean`, no `Stopped:` line) and every other merge check passes; `gate skipped` is not a "
        "failure.",
        # The path list comes from the PR's diff, never the clean working tree, and an unreadable or empty
        # list cannot select the no-source row.
        "The PR's whole diff is the paths `git diff --name-only --no-renames origin/<base-branch>...<head_sha>` "
        "prints after `git fetch origin <base-branch>`. It is not the working tree, which is clean here, nor "
        "the local `<base-branch>`, which can be stale",
        "`--no-renames` lists both sides of a moved file.",
        "**A failed command or an empty list counts as changing source, because a list nobody could read "
        "does not show that the PR changes no source:** skip the first row.",
        # A list read after a failed fetch cannot select the no-source row either.
        "**A failed fetch counts as changing source and takes the full run",
        # The end report shows the skipped gate beside the merged status.
        "each item as merged (with its PR and any note beside its status, such as "
        "`gate skipped: no source-affecting paths`)",
        # The skipped gate never stands in for the review: step 6 still holds every PR to `review: clean`.
        "Only a PR with `review: clean`, from a run whose report carries no `Stopped:` line, goes on to merge; "
        "any other is left open",
    ])
    # "Source-affecting" has one definition, which the lite-pr and spec-to-pr Test phases both read.
    # It sends every path not clearly docs to the gate, so an unknown kind of file never selects the
    # no-source row.
    for skill in (_LITE_PR, _LITE_PR.parent.parent / "spec-to-pr" / "SKILL.md"):
        assert "skills/_shared/references/source-affecting.md" in _flat(skill), skill
        assert "clearly docs when the gate checks it" not in _flat(skill), skill
    assert "suffix the repo builds from" not in _flat(_LITE_PR.parent.parent / "spec-to-pr" / "SKILL.md")
    _assert_all(_flat(_SOURCE_AFFECTING), [
        "Treat any path not clearly docs as source-affecting, whatever its suffix",
        # A Markdown file the gate reads is not clearly docs, so a .md-only PR cannot skip that gate.
        "**A docs file, Markdown included, is not clearly docs when the gate checks it**",
        "and the test tree shows a line naming the file, or a pattern or path argument that selects it (a mention in prose or a comment does not count)",
        "or a gate command is a tool that checks that file type (prettier, markdownlint, a spell, prose or "
        "link checker, or a pre-commit hook that runs one)",
        "including one you can see is reached through a wrapper.",
        "Otherwise that file is clearly docs.",
    ])
    # The narrowed rule: a whole-tree walk or an unreadable command no longer forces the gate.
    assert "walks the whole tree" not in _flat(_SOURCE_AFFECTING)
    _assert_all(text, [
        "A Markdown or other docs file that Test phase's check sends to the gate is source-affecting",
    ])
    _assert_all(_flat(_CHAIN_MERGE), [
        "a Markdown or other docs file that phase's check sends to the gate counts as source.",
    ])
    # "Take the first line that matches": the no-source row is read before every row that runs a gate.
    assert text.index(no_source_row) < text.index("| Changes source, and the repo names no test commands |")
    # "Not a pass" is scoped to a PR that changes source, never stated bare.
    assert "A gate with nothing to run is not a pass" not in text


# requirement: autopilot / A pull request read after a failed fetch gets the full test run
def test_a_failed_fetch_takes_the_full_run():
    text = _flat(_SKILL)
    failed_fetch = (
        "**A failed fetch counts as changing source and takes the full run, because a diff against a stale "
        "`origin/<base-branch>` can list files the PR did not change:** skip the no-source row and the "
        "targeted-tests row, and write `full run: fetch failed` beside the row's status; the no-test-commands "
        "row still applies."
    )
    _assert_all(text, [
        failed_fetch,
        # The full run is the table's last row, which the sentence sends the PR to.
        "| Anything else: no targeted test exists, or you cannot tell which tests cover it | the full run |",
        # The no-test-commands row it keeps leaves the PR open.
        "| Changes source, and the repo names no test commands | nothing, and do not merge: "
        "`full gate unavailable` |",
    ])
    # The rule sits before the table it steers, so "first line that matches" reads it first.
    assert text.index(failed_fetch) < text.index("Take the first line that matches the PR's whole diff:")


def test_the_reviewer_choice_keeps_the_risk_call_and_reads_the_gates_list():
    """One path list sizes both the gate and the reviewer, and the sizing table's risk call stands:
    a docs-only diff that rewords a protected rule still gets the high-risk reviewers."""
    step_5 = _section("4. Each item").split("5. Settle the review.", 1)[1].split("6. Only a PR", 1)[0]
    _assert_all(step_5, [
        "sized by \"Review sizing by risk\" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`, "
        "whose risk call stands: `comment-analyzer` only for its \"Low risk, docs\" row, with docs judged on the "
        "path list that \"The test gate before a merge\" below names; a failed or empty list never counts as docs, "
        "and high-risk prose keeps the high-risk reviewers.",
    ])
    # The old shortcut that sent every docs-only diff to comment-analyzer is gone.
    assert "`comment-analyzer` for a docs-only diff" not in step_5


# requirement: autopilot / A pull request that conflicts with the base is left open, not rebased
def test_a_conflicting_pr_is_left_open_not_rebased():
    text = _flat(_SKILL)
    sentence = (
        "**A PR that conflicts with `<base-branch>` (the `conflicts` reason in the merge checks) is left open "
        "too, neither rebased nor resolved with a merge commit, because either changes the code that was "
        "reviewed and tested:** the reason goes in its row, and its dependents are skipped."
    )
    _assert_all(text, [
        sentence,
        # Its dependents are skipped by the item loop, since the PR did not merge.
        "Skip it if anything it depends on did not merge",
    ])
    # No other autopilot sentence tells the run to rebase or to resolve a conflict with a merge commit.
    rest = text.replace(sentence, "").lower()
    assert rest.count("rebas") == 0
    assert rest.count("merge commit") == 0
    # The shared merge checks give a conflicting PR the `conflicts` reason the sentence names.
    _assert_all(_flat(_CHAIN_MERGE), ["`dirty` → the reason is `conflicts`."])


# requirement: autopilot / A moved head is never merged
def test_a_moved_head_is_never_merged():
    # autopilot merges through the shared merge steps, which hold the head checks.
    _assert_all(_flat(_SKILL), [
        "Merge it through \"Pre-merge checks\" to \"If the merge call fails\" in `chain-merge.md`",
        "Record `branch`, `pr_number` and `head_sha` (\"Record the head\").",
    ])
    _assert_all(_flat(_CHAIN_MERGE), [
        "The PR's head must equal `head_sha`; a different head means commits nobody tested or reviewed here, "
        "so do not merge, and the reason is `head moved`.",
        "The row records a `head_sha`. None → `head unverifiable (ledger lost)`.",
        "-X PUT repos/<owner>/<repo>/pulls/<pr>/merge -f sha=<head_sha>",
        "-X PUT repos/<owner>/<repo>/pulls/<pr>/merge-async -f sha=<head_sha>",
    ])


# requirement: autopilot / Dependents of an unmerged item are skipped
def test_dependents_of_an_unmerged_item_are_skipped():
    _assert_all(_flat(_SKILL), [
        "Skip it if anything it depends on did not merge, or if an unmerged change moves shared "
        "environment state",
        # The skip reason names what blocked the item, so the end report can say why.
        "Write the skip reason in its row, naming what blocked it: `skipped — dependency <id> not merged`, "
        "or `skipped — shared-state change <id> not merged`.",
        "**Before marking any PR not merged**, whatever the reason, check what it really changes",
        "A migration, shared seed data or a provisioning script, or a failed command, means it moves shared "
        "environment state whatever the plan said: every later item is skipped.",
    ])


# requirement: autopilot / A stopped run resumes from its run notes
def test_a_stopped_run_resumes_from_its_run_notes():
    _assert_all(_section("3. Run notes"), [
        "Update the file as each thing happens, not at the end. It is local, ignored working state.",
        "Before the opening gate, look for an unfinished notes file for this scope and reuse it.",
        "A new session shows its recorded answers and asks once to confirm them",
        "then picks up at the first unfinished item; a merged item is not redone.",
        "An item with a `pr_number` is checked with `chain_check.py resume` before anything else touches it",
        "A lost notes file means PRs found on GitHub have no recorded head, so they are left open.",
    ])
    _assert_all(_flat(_CHAIN_MERGE), [
        "**A resume never merges a moved head:** a PR whose head differs from its recorded `head_sha` is "
        "left open as `head moved since review`",
    ])


# requirement: autopilot / The run cleans up only what it created
def test_cleanup_removes_only_what_the_run_created_and_merged():
    _assert_all(_section("5. Finish"), [
        "Remove the worktrees and branches this run created and merged",
        "Leave those of open PRs, and everything the run did not create.",
        "by \"Plain-delete the merged leftover branches\" and \"Confirm no chain worktree is left\" in "
        "`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md`",
    ])
    # The shared steps it follows delete only a branch whose PR merged at the branch's own tip, and
    # leave open, unmerged and other people's worktrees alone.
    _assert_all(_flat(_CLEANUP), [
        "Only an entry with a `merged_at` and a matching `sha` qualifies. Could not check → leave the branch alone and say why in the report. A branch whose PR is still open or closed unmerged, "
        "or whose head does not match (an older PR, or local commits never pushed), is left alone",
        "any worktree of a change that did not merge, and any worktree the user set up for reasons outside "
        "this chain — don't touch those.",
    ])


# requirement: autopilot / The end report says what is done and what is not
def test_the_end_report_says_what_is_done_and_what_is_not():
    _assert_all(_section("5. Finish"), [
        "Run the full test gate once on the updated `<base-branch>`.",
        "Still red → the run ends as **not done**, and the report says so first.",
        "No test commands named → say that no final run happened; that is not green.",
        "Report: done or not done; each item as merged (with its PR and any note beside its status, such as "
        "`gate skipped: no source-affecting paths`) or not merged (with why); the final "
        "run's result; every decision taken without asking; deferred findings; left-over branches, on GitHub "
        "and local, each with the command that removes it (\"Merge, then confirm it landed\" in `chain-merge.md`); and the "
        "open questions, irreversible steps first.",
    ])


# requirement: autopilot / A pull request queued to merge later does not count as merged
def test_a_queued_merge_does_not_count_as_merged():
    # autopilot merges through the shared steps up to the non-zero-exit arms, which hold the
    # confirmation that a queued or auto-merge PR is not merged.
    _assert_all(_flat(_SKILL), [
        "Merge it through \"Pre-merge checks\" to \"If the merge call fails\" in `chain-merge.md`",
        "Skip it if anything it depends on did not merge",
    ])
    chain = _flat(_CHAIN_MERGE)
    queued = (
        "`queued: merges later outside this run` (the PR joined a merge queue, or auto-merge is on) → that is the "
        "reason. It is not merged now, so it does not count as merged, and its branch is not deleted; the skill's final report says plainly that it will merge on its own."
    )
    _assert_all(chain, ["**An exit code of 0 does not prove a merge.**", queued])
    assert chain.index("## Pre-merge checks") < chain.index(queued) < chain.index("### If the merge call fails")


# requirement: autopilot / Nothing unrelated is added to a reviewed branch
def test_nothing_unrelated_is_added_to_a_reviewed_branch():
    _assert_all(_section("4. Each item"), [
        "One may instead ride with a related item that has not run yet",
        "Once a branch has been reviewed, nothing unrelated is added to it.",
    ])


# requirement: autopilot / The run does not start while its notes could be committed
def test_the_run_stops_when_its_notes_are_not_ignored():
    gate = _section("2. Opening gate")
    _assert_all(gate, [
        "Its run-notes check here is `git check-ignore -q --no-index cla.io/retro/autopilot-run-notes-x.md`; "
        "non-zero → stop: \"run /cla:cla-setup first\".",
    ])
    # The stop comes before the questions, so the run asks nothing first.
    assert gate.index("non-zero → stop") < gate.index("Then show the plan and ask")


# requirement: autopilot / A sub-skill that stops fails its item
def test_a_sub_skill_stop_fails_its_item():
    text = _flat(_SKILL)
    _assert_all(text, [
        "**A `spec-to-pr` or `lite-pr` report that carries a line starting with `Stopped:` fails the item "
        "here**: write its row `failed` with that line as the reason",
        "A known-failing test ends the run with its `Stopped:` line.",
        "That covers a live spec still failing validation at Archive (`Stopped: archive`)",
    ])
    # lite-pr itself stops, unattended, on a test that was failing before the change.
    _assert_all(_flat(_LITE_PR), ["`Stopped: known failing — <test>`"])


# requirement: autopilot / A run that reports no pull request fails its item
def test_a_run_with_no_pr_and_no_stop_fails_its_item():
    text = _flat(_SKILL)
    arm = text[text.index("**A run that ends with neither a PR nor a `Stopped:` line fails the item too**"):
               text.index("4. Record `branch`, `pr_number` and `head_sha`")]
    _assert_all(arm, [
        "take the \"No PR and no `Stopped:` line\" arm of \"Classify the outcome\" in `candidate-loop.md`, "
        "which asks GitHub before it trusts the report",
        "`failed — no pull request opened` when no PR is found, and a found PR recorded but left unmerged.",
        "Either way skip steps 4 to 6 for it, and step 1 skips its dependents, because it is not merged.",
        "The end report lists the item as not merged with its row's reason",
    ])
    # The arm it follows asks GitHub first and never merges a PR the report left out.
    loop = _flat(_SKILLS / "multi-lite" / "references" / "candidate-loop.md")
    _assert_all(loop, [
        "look that branch up (\"Find a branch's pull request\" in",
        "leave `head_sha` empty",
    ])


# requirement: autopilot / A merge the host refuses stops merging for the session
def test_a_refused_merge_stops_merging_for_the_session():
    _assert_all(_flat(_CHAIN_MERGE), [
        "Do NOT hunt for a flag spelling that gets through",
        "Append `merging stopped: host refused merge of <id>` to the run notes header.",
        "every later merge this run is skipped without an attempt, with the reason "
        "`merge refused earlier in the run`.",
    ])
    # A new session tries again: autopilot's resume drops the header line.
    _assert_all(_section("3. Run notes"), [
        "drops any `merging stopped` header line (a refusal belongs to the session that met it)",
    ])


def _rules() -> str:
    return _section("Rules for the whole run")


# requirement: autopilot / Progress is reported at least once an hour
def test_progress_is_reported_at_least_once_an_hour():
    rules = _rules()
    _assert_all(rules, [
        "**Report progress at least once an hour while the run lasts.** Each report says what is done, what "
        "is in progress and what is left, with an approximate percent complete and the wall-clock time "
        "remaining",
        "When it fires, report and re-arm it.",
        "so only one progress timer runs at a time.",
        "Stop it when the run ends or halts on a question, so it wakes nothing.",
        "A report is status text, so the same message carries the next tool call.",
        "**This timer is not the pending event that lets a turn end, because it moves no work on",
    ])
    # The timer uses the non-prompting `python3` form and fires within the hour.
    m = re.search(r'python3 -c \\"import time; time\.sleep\((\d+)\)\\"", run_in_background: true', rules)
    assert m, "the progress timer command is gone or no longer in the python3 watchdog form"
    assert int(m.group(1)) <= 3600


# requirement: autopilot / Checks are neither repeated nor oversized
def test_checks_are_neither_repeated_nor_oversized():
    rules = _rules()
    _assert_all(rules, [
        "Skip an extra check, one that neither this skill nor a file it cites requires, when it cannot "
        "plausibly catch more than it costs, and write the one-line reason in the run notes.",
        "Do not repeat a review a sub-skill already did, and do not run a full test run again on a commit it "
        "already passed on in this run.",
        # The carve-out keeps the merge's own review and gate, with its reason in the same sentence.
        "**This never removes the one review a merge needs (step 5 of \"Each item\"), the green test gate on "
        "the commit being merged (\"The test gate before a merge\"), any other merge check or the final run on "
        "`<base-branch>` (\"Finish\"), because those are what let a merge nobody watches ship.**",
    ])
    # The two checks the carve-out names are still required where they live.
    _assert_all(_flat(_SKILL), [
        "A PR no sub-skill reviewed (`direct`, or one this skill opened itself) first gets one review pass",
        "**A PR that changes source merges only on a green gate",
    ])
