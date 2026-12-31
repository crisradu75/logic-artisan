"""Both chains merge through one shared file, and multi-pr has only one merge policy.

`multi-lite` and `multi-pr` used to carry their own merge steps. Only
`multi-lite`'s checked the PR's checks and passed the recorded head
to the merge, so `multi-pr` could merge a head nobody had
reviewed or tested. The steps now live once, in
`skills/_shared/references/chain-merge.md`, and both chains point at it.

These tests keep that true: each chain's merge step names the shared file, no
chain file carries a merge command of its own, the shared merge command passes
the checked head, and `multi-pr`'s deleted `stacked` and `open all` policies stay
deleted.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_SKILLS = _ROOT / ".claude" / "plugins" / "cla" / "skills"
sys.path.insert(0, str(_SKILLS / "_shared" / "scripts"))
import chain_check  # noqa: E402

_README = _ROOT / ".claude" / "plugins" / "cla" / "README.md"
_GUIDE = _ROOT / "DEVELOPER-GUIDE.md"
_SHARED = _SKILLS / "_shared" / "references" / "chain-merge.md"
_LITE = _SKILLS / "multi-lite"
_PR = _SKILLS / "multi-pr"
_CLEANUP = _SKILLS / "_shared" / "references" / "cleanup.md"
_LITE_LOOP = _LITE / "references" / "candidate-loop.md"
_PR_LOOP = _PR / "references" / "change-loop.md"
_POINTER = "skills/_shared/references/chain-merge.md"
# Words naming a deleted multi-pr policy. `stack(ed|ing)` but not the hook's own
# name, `warn-stacked-pr-merge`, which the scan strips first.
_DELETED_POLICY = re.compile(r"stack(?:ed|ing)|open all|open-all|5-alt|--pr-base", re.I)
_HOOK_NAME = "warn-stacked-pr-merge"
# A real merge command, not prose naming one: the env prefix and the subcommand.
_MERGE_COMMAND = re.compile(r"ALLOW_PR_MERGE=1 gh (?:pr merge\b|api\b.*/pulls/\S+/(?:merge|merge-async|ccr/auto_merge)\b)")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _between(text: str, start: str, end: str) -> str:
    """The text from `start` to `end`; each must occur exactly once."""
    for marker in (start, end):
        assert text.count(marker) == 1, f"{marker!r} occurs {text.count(marker)} times"
    return text.split(start, 1)[1].split(end, 1)[0]


def _chain_files() -> list[Path]:
    # The cleanup pass moved to `_shared`; it is still part of the chain text these tests read.
    files = sorted([*_LITE.rglob("*.md"), *_PR.rglob("*.md"), _CLEANUP])
    assert len(files) >= 9, f"found only {len(files)} chain files"
    return files


def test_both_chains_point_at_the_shared_file() -> None:
    assert _SHARED.is_file()
    for skill in (_LITE / "SKILL.md", _PR / "SKILL.md"):
        assert _POINTER in _read(skill), f"{skill.parent.name}/SKILL.md does not name {_POINTER}"
    step_8 = _between(_read(_LITE_LOOP), "**8b. Pre-merge checks", "Move to the next candidate")
    step_5 = _between(_read(_PR_LOOP), "5. **Merge", "6. **Capture a real end timestamp**")
    for name, step in (("multi-lite step 8b", step_8), ("multi-pr step 5", step_5)):
        assert _POINTER in step, f"{name} does not send the merge through {_POINTER}"
        assert '"Pre-merge checks" through "If the merge call fails"' in step, name


def test_the_merge_command_lives_only_in_the_shared_file() -> None:
    """A chain carrying its own copy of the merge command can drift off the checks."""
    own = [f"{p.relative_to(_SKILLS)}" for p in _chain_files() if _MERGE_COMMAND.search(_read(p))]
    assert not own, f"a chain file carries its own merge command: {own}"
    commands = _MERGE_COMMAND.findall(_read(_SHARED))
    assert len(commands) == 2, f"chain-merge.md holds {len(commands)} merge commands, expected the plain and the queue one"


def test_the_merge_command_scanner_is_not_vacuous() -> None:
    assert _MERGE_COMMAND.search("ALLOW_PR_MERGE=1 gh pr merge 12 --squash")
    assert _MERGE_COMMAND.search("ALLOW_PR_MERGE=1 gh api -X PUT repos/o/r/pulls/12/merge-async -f sha=abc")
    assert not _MERGE_COMMAND.search("ALLOW_PR_MERGE=1 alone, or `gh pr merge` named in prose")


# requirement: change-chains / A change chain merges only a prerequisite another change needs, at the head its review and gate covered
def test_multi_pr_merges_only_the_checked_head() -> None:
    """The guards multi-pr adopted: the head is recorded when the PR opens, the
    checks read the remote checks and the head, and the merge passes that head."""
    shared = _read(_SHARED)
    for command in (line for line in shared.splitlines() if _MERGE_COMMAND.search(line)):
        assert "-f sha=<head_sha>" in command, command
    checks = _between(shared, "## Pre-merge checks (every merge)", "## Merge, then confirm it landed")
    assert "pr_checks.py\" --commit <head_sha>" in checks
    assert "The PR's head must equal `head_sha`" in checks
    assert "the reason is `head moved`" in checks
    loop = _read(_PR_LOOP)
    step_3 = _between(loop, "3. **Record the head", "Two failure tiers")
    assert "`head_sha`" in step_3 and 'chain-merge.md` "Record the head"' in step_3
    step_1 = _between(loop, "1. **Resume check.**", "2. **Capture a real start timestamp**")
    assert "a moved head is never merged" in step_1
    assert "neither is one with no recorded `head_sha`" in step_1
    # A resumed, not-yet-archived change compares its head before spec-to-pr runs again.
    assert "`head moved since review`" in step_1


# requirement: change-chains / A chain warns about a missing spec proof and still merges
def test_a_spec_proof_problem_warns_and_the_merge_goes_on() -> None:
    checks = _between(_read(_SHARED), "## Pre-merge checks (every merge)", "## Merge, then confirm it landed")
    # Outside the numbered steps: autopilot swaps step 3 for its own gate, which must not drop this.
    warn = " ".join(_between(checks, "**Spec proof, warn only.**", "1. **The PR is this chain's").split())
    assert "Each time step 3, or the gate that replaces it, lets the merge go on, and before step 4" in warn
    # With no --base, a default branch the script cannot find turns the main rule off and still exits 0.
    assert 'check_spec_proof.py" --root <the checkout step 1 checked> --base origin/<base-branch>`' in warn
    assert (_SKILLS / "_shared" / "scripts" / "check_spec_proof.py").is_file()
    assert "No `openspec/` folder → skip it and say nothing" in warn
    assert "Never put it in the item's table row, because a `|` in it would split the row" in warn
    assert "Exit 0 → remove the item's heading and what is under it" in warn
    assert "Exit 1 with a `PROBLEM` line → print and write `spec proof: <n> problems` and those lines" in warn
    assert "Any other exit, or exit 1 with no `PROBLEM` line → print and write `spec proof: not checked:" in warn
    assert "Never call the specs clean, because nobody knows whether they are" in warn
    assert "Whatever the exit, go on to step 4" in warn
    assert "do not merge" not in warn


# requirement: change-chains / A chain warns about a missing spec proof and still merges
def test_every_chain_report_lists_the_spec_proof_entries() -> None:
    # multi-pr has two last reports: Phase 4 (cleanup.md), and the enumeration a halt prints instead.
    halt = _between(_read(_PR_LOOP), "**A halt still owes a full status enumeration,**", "**Tier B")
    phase4 = _read(_LITE / "references" / "phase4-and-log.md")
    autopilot = _read(_SKILLS / "autopilot" / "SKILL.md")
    for name, text in (("multi-pr halt", halt), ("cleanup", _read(_CLEANUP)), ("multi-lite", phase4), ("autopilot", autopilot)):
        flat = " ".join(text.split())
        assert re.search(r"every entry under `## Spec proof` in the run(?:ning)? notes, with its lines, merged or not", flat), name


# requirement: change-chains / A chain warns about a missing spec proof and still merges
def test_the_spec_proof_section_leaves_the_items_table_readable(tmp_path: Path) -> None:
    notes = tmp_path / "notes.md"
    notes.write_text(
        "## Changes\n\n| change | branch | pr_number | head_sha | status | merge_commit | notes |\n"
        "|---|---|---|---|---|---|---|\n| a | feature/a | 7 | " + "a1" * 20 + " | enforced | | |\n\n"
        "## Spec proof\n\n### a\n\nspec proof: not checked: got '| spec | area |'\n", encoding="utf-8")
    assert chain_check.row_for(notes, "a").pr() == 7


# requirement: change-chains / A change chain merges only a prerequisite another change needs, at the head its review and gate covered
def test_multi_pr_step_4_checks_its_commit_and_records_the_head() -> None:
    """A fix multi-pr commits, and a spec-to-pr re-run, both move the head. Step 4
    must prove the commit and record the head again, or the merge refuses it."""
    step_4 = _between(_read(_PR_LOOP), "4. **No-unresolved-issues enforcement", "4a. **Record the obligations")
    assert 'chain-merge.md` "Record the head"' in step_4
    assert "which make it the new `head_sha`" in step_4
    failed = next(line for line in step_4.splitlines() if "A failed check leaves the finding unresolved" in line)
    assert "`fix not committed`" in failed and "`push not verified`" in failed
    assert "Tier A halt" in failed and "left open" in failed
    step_3 = _between(_read(_PR_LOOP), "3. **Record the head", "4. **No-unresolved-issues enforcement")
    assert "Record the head again after every later `/cla:spec-to-pr` call" in step_3
    shared = _between(_read(_SHARED), "## Record the head", "## Pre-merge checks (every merge)")
    assert "Whenever the skill the chain runs hands back an open PR" in shared


# requirement: change-chains / Running a batch of OpenSpec changes in dependency order
def test_a_multi_pr_resume_merges_only_an_enforced_change() -> None:
    """A session that died between step 3 and step 4b recorded a head but never
    fixed its findings. A resume must not merge that head."""
    loop = _read(_PR_LOOP)
    step_1 = _between(loop, "1. **Resume check.**", "2. **Capture a real start timestamp**")
    assert "| Archived, `OK resume open` (open at the recorded `head_sha`), row `status` `enforced` |" in step_1
    assert "**Never infer them fixed.**" in step_1
    assert "The reason is `findings lost on resume`: a change a later one needs merged is a Tier A halt" in step_1
    step_4b = _between(loop, "4b. **Validate the live spec set", "5. **Merge")
    assert "**Passing → write `status: enforced` to this change's row.**" in step_4b
    assert "`enforced` (\"Validate the live spec set\" passed)" in _read(_PR / "SKILL.md")


# requirement: change-chains / Running a batch of OpenSpec changes in dependency order
def test_a_multi_pr_resume_counts_done_only_a_merged_or_enforced_archived_change() -> None:
    """An archived change is Done only on the chain check at the recorded head: merged, or open,
    enforced and needed by nothing later. Every other result is not Done, a Tier A halt when a
    later change needs it, and never step 2, which would propose a new change from the bare name."""
    loop = _read(_PR_LOOP)
    step_1 = _between(loop, "1. **Resume check.**", "2. **Capture a real start timestamp**")
    assert "so a reused branch name cannot pass an older PR off as this one" in step_1
    rows = [line for line in step_1.splitlines() if line.strip().startswith("| ")]
    done = [r for r in rows if "Done: mark its task complete" in r]
    assert len(done) == 2, done
    assert done[0].strip().startswith("| Archived, `OK resume merged` (merged into `<base-branch>` at the recorded `head_sha`) |")
    assert done[1].strip().startswith("| Archived, `OK resume open` (open at the recorded `head_sha`), row `status` `enforced` |")
    assert "No later change needs it merged → Done" in done[1]
    held = next(r for r in rows if "row `status` `open — rejected remedy held: <finding>`" in r)
    assert rows.index(held) < rows.index(done[1]), "the held row must match before the enforced row"
    assert "Not done" in held and "Tier A halt" in held
    closed = next(r for r in rows if "Archived, `PR closed without merging`" in r)
    assert "Tier A halt" in closed and "not done" in closed
    outside = next(r for r in rows if "Archived, `merged at a head this run did not check`" in r)
    assert "It does not count as merged" in outside and "Tier A halt" in outside
    other = next(r for r in rows if "Archived, any other result" in r)
    for wanted in ("`recorded PR not found` (reason `PR not found`)", "on exit 2", "Not done",
                   "Tier A halt", "**Never step 2,** because spec-to-pr on an archived change would propose"):
        assert wanted in other, wanted
    assert rows[-1].strip().startswith("| Not archived, anything else | Step 2. |")
    assert ("A change not yet archived is never Done, whatever its PR state, with one exception: "
            "`OK resume merged`") in step_1


# requirement: change-chains / Running a batch of OpenSpec changes in dependency order
def test_a_held_rejected_remedy_is_recorded_reported_and_never_done() -> None:
    loop = " ".join(_read(_PR_LOOP).split())
    assert "write `status: open — rejected remedy held: <finding>` in its row" in loop
    assert "Do not ask mid-chain unless a later change needs this one merged (then it is a Tier A halt, blocker (d))" in loop
    assert "A row holding `open — rejected remedy held: <finding>` (step 3) keeps that status instead." in loop
    assert "The one exception is an open rejected remedy, which is held for the final report instead" in loop
    skill = " ".join(_read(_PR / "SKILL.md").split())
    assert ("The one exception to filing an issue: an open rejected remedy, which is held for the final report "
            "(\"Record the head, then read the Handoff report\" in `references/change-loop.md`).") in skill
    report = _read(_SKILLS / "_shared" / "references" / "cleanup.md").split("\n5. ", 1)[1]
    left_open = next(line for line in report.splitlines() if "**Left open**" in line)
    assert "`open — rejected remedy held: <finding>`" in left_open
    assert "**Closed without merging** — every change whose reason is `PR closed without merging`" in report


# requirement: change-chains / Running a batch of OpenSpec changes in dependency order
def test_both_resume_sites_give_the_one_reason_a_fresh_session_re_asks() -> None:
    reason = "because the user's earlier gate answers, merge authorization included, covered only the earlier run."
    skill = _between(_read(_PR / "SKILL.md"), "## Resume behavior", "## What this skill")
    assert "A fresh session always re-asks the Phase 1 gate, " + reason in skill
    loop = _read(_PR_LOOP).split("## Resume behavior", 1)[1]
    assert "a fresh session always re-asks, " + reason in loop


# requirement: change-chains / Running a batch of OpenSpec changes in dependency order
def test_multi_pr_gives_the_hooks_reason_for_never_setting_allow_destructive_git() -> None:
    """The override is read from the environment only (ask-destructive-git.py), so it holds for
    the session and disarms every destructive-git check, not one command's."""
    flat = " ".join(_read(_PR / "SKILL.md").split())
    assert ("Never set `ALLOW_DESTRUCTIVE_GIT=1` to get past it either, because it works only from the "
            "environment, so it holds for the whole session, and it disarms every destructive-git check") in flat
    assert "for the whole command" not in flat


# requirement: change-chains / A change chain merges only a prerequisite another change needs, at the head its review and gate covered
def test_multi_pr_halts_when_a_needed_merge_fails() -> None:
    step_5 = _between(_read(_PR_LOOP), "5. **Merge", "6. **Capture a real end timestamp**")
    halt = next(line for line in step_5.splitlines() if "**Any other reason, or a refused merge**" in line)
    assert "**Tier A halt**" in halt and "start no later change" in halt
    neither = next(line for line in step_5.splitlines() if "Neither edge" in line)
    assert "leave its PR open" in neither


def _deleted_policy_words(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in _DELETED_POLICY.finditer(text.replace(_HOOK_NAME, ""))})


def test_multi_pr_keeps_no_stacked_or_open_all_policy() -> None:
    """P7a deleted both. A leftover mention reads as a live option to the
    orchestrator, or as a promise to the user in the README or the guide."""
    texts = {f"{p.relative_to(_SKILLS)}": _read(p) for p in sorted([*_PR.rglob("*.md"), _CLEANUP])}
    assert len(texts) >= 4
    texts["README.md"] = _read(_README)
    texts["DEVELOPER-GUIDE.md §6"] = _between(_read(_GUIDE), "## 6. Batches:", "## 7. Parallel and safe:")
    leftovers = {name: words for name, text in texts.items() if (words := _deleted_policy_words(text))}
    assert not leftovers, f"multi-pr still names a deleted policy: {leftovers}"


def test_the_deleted_policy_scanner_is_not_vacuous() -> None:
    assert _deleted_policy_words("or stacking PRs on their parents") == ["stacking"]
    assert _deleted_policy_words("under `multi-pr`'s stacked policy") == ["stacked"]
    assert _deleted_policy_words("`warn-stacked-pr-merge` warns") == []


def test_the_shared_file_keeps_the_rules_the_move_dropped() -> None:
    """Rules each chain carried before the move, which a review found missing."""
    shared = _read(_SHARED)
    bootstrap = _between(shared, "## Bootstrap (once, before the chain starts)", "**Primary clone by default.**")
    assert "A failed pull halts" in bootstrap
    landed = _between(shared, "## Merge, then confirm it landed", "## A fix needed after a merge")
    assert "**a pull that fails there halts the run**" in landed
    assert "confirm `git log --oneline -1` shows `merge_commit`" in landed
    assert "`ALLOW_PR_MERGE=1` does not cover `branch -D`" in landed
    checks = _between(shared, "## Pre-merge checks (every merge)", "## Merge, then confirm it landed")
    assert "runs the step 3 test gate again on the resolved tree" in " ".join(checks.split())
    dirty = next(line for line in checks.splitlines() if "`dirty` →" in line)
    assert "Never rebase or force-push" in dirty


# requirement: change-chains / A chain skips the merge test gate only for a pull request its fetched diff shows changes no source
def test_the_merge_gate_reads_the_fetched_diff_and_counts_an_unread_list_as_source() -> None:
    """Step 1 leaves the tree clean, so a path list read from the working tree is always empty and
    would skip the gate for every PR. Step 3 reads the PR's diff against the fetched base instead,
    and a list it could not read, or read empty, never selects the no-source arm."""
    checks = _between(_read(_SHARED), "3. **The full Test gate is green on `head_sha`.**",
                      "4. **Remote checks have finished.**")
    step_3 = " ".join(checks.split())
    assert ("**The paths the PR changes are the ones "
            "`git diff --name-only --no-renames origin/<base-branch>...<head_sha>` prints after "
            "`git fetch origin <base-branch>`, never the working tree") in step_3
    assert ("Both arms below that read the PR's paths, the no-test-commands arm and the no-source arm, "
            "read this list.") in step_3
    assert ("**A failed fetch, a failed diff or an empty list counts as changing source, because a list "
            "read against a stale base, or not read at all, does not show that the PR changes no source.**"
            ) in step_3
    no_source = next(line for line in checks.splitlines() if "is not empty, and holds no" in line)
    assert "read after a successful fetch and diff" in no_source
    assert ("changes source (a source-affecting path, as `/cla:lite-pr`'s Test phase defines them, on the list above, "
            "or any case that counts as changing source) "
            "→ do not merge; the reason is `full gate unavailable`.") in step_3
    # The reuse of an earlier green run and the never-re-run of a red one are unchanged.
    assert "A recorded red result means do not merge, and do not run the gate again." in step_3
    assert "That run is reused, not repeated, when either holds:" in step_3
    # The working tree is never the source of the list.
    assert "git status" not in checks


def test_multi_pr_reports_every_note_and_open_reason() -> None:
    report = _read(_SKILLS / "_shared" / "references" / "cleanup.md").split("\n5. ", 1)[1]
    for note in ("`gate skipped: no source-affecting paths`",
                 "`base not updated`", "`branch not deleted: <first line of the error>`", "`branch kept: <why>`", "`queued: merges later outside this run`",
                 "`conflicts resolved, not re-reviewed`", "`findings lost on resume`", "**Left open**"):
        assert note in report, f"cleanup step 5 does not report {note}"
    conflicts = next(line for line in _read(_PR_LOOP).splitlines() if "**The reason is `conflicts`**" in line)
    assert "gated but not re-reviewed" in conflicts and "`conflicts resolved, not re-reviewed`" in conflicts
    row = "`change | branch | pr_number | head_sha | status | merge_commit | notes`"
    assert row in _read(_PR / "SKILL.md")


def test_landing_a_hand_built_stack_lives_in_spec_to_pr() -> None:
    refs = _SKILLS / "spec-to-pr" / "references"
    landing = _read(refs / "branch-and-pr-base.md").split("## Landing a stack", 1)[1]
    assert "`gh api --hostname <host> -X PATCH repos/<owner>/<repo>/pulls/<child> -f base=<base-branch>` — retarget the child FIRST" in landing
    assert "GitHub CLOSED the dependent PR" in landing
    assert "`git rebase --onto origin/<base-branch> <parent-tip-sha> <child-branch>`" in landing
    assert "`git push --force-with-lease`" in landing
    assert '`branch-and-pr-base.md`, "Landing a stack"' in _read(refs / "handoff.md")


def test_the_ci_wait_is_one_background_script_everywhere() -> None:
    """Every file that states the remote-checks wait agrees: `pr_checks.py` in the background, which
    ends by itself, with no timeout pair and no watchdog beside it."""
    step_4 = _between(_read(_SHARED), "4. **Remote checks have finished.**", "5. **Does the base branch")
    assert "`Bash(run_in_background: true)`" in step_4 and "pr_checks.py" in step_4
    assert "time.sleep(900)" not in step_4 and "completion notification wakes the session" in step_4
    # "at most twice" only in the old timeout sentence ("`timeout` set to 450000 ms, at most
    # twice"): bare, it flagged unrelated prose such as a bounded review loop.
    stale = re.compile(
        r"450000|7\.5.minute|`timeout`[^.\n]*at most twice|--watch[^\n]*\n?[^\n]*`timeout`", re.I
    )
    docs = [*_SKILLS.rglob("*.md"), _README, _GUIDE, *(_ROOT / "docs").glob("*.md"), *(_ROOT / "openspec" / "specs").rglob("*.md")]
    stale_hits = [str(p.relative_to(_ROOT)) for p in docs if stale.search(_read(p))]
    assert not stale_hits, f"these files still state the old foreground two-call CI wait: {stale_hits}"


# ---------------------------------------------------------------- chain_check.py wiring
#
# The comparisons themselves are `chain_check.py`, tested in
# `tests/skills/_shared/test_chain_check.py`. These tests pin that each chain step runs the
# subcommand that holds its rule, never compares by eye again, and treats exit 2 as no pass.

_CHAIN_CHECK = _SKILLS / "_shared" / "scripts" / "chain_check.py"
_CALL = '"${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" '
# Every reason the script prints on a FAIL line, which the chain writes as the item's reason.
_SCRIPT_REASONS = (
    "head unverifiable (ledger lost)", "not opened by this chain", "wrong base (", "not open (state ",
    "head moved", "local head mismatch", "uncommitted changes", "queued: merges later outside this run",
    "merge not confirmed (state ", "fix not committed", "push not verified", "recorded PR not found",
    "PR closed without merging", "head moved since review", "not merged into ",
    "merged at a head this run did not check",
)


def test_every_reason_the_script_prints_is_one_the_prose_names() -> None:
    source = _read(_CHAIN_CHECK)
    prose = _read(_SHARED) + _read(_LITE_LOOP) + _read(_LITE / "references" / "phase4-and-log.md")
    for reason in _SCRIPT_REASONS:
        assert reason in source, f"chain_check.py no longer prints {reason!r}"
        if reason != "not merged into ":  # deps names the dependencies instead; see step 3
            assert reason in prose, f"no chain file names the reason {reason!r}"
    assert "OK resume open" in source and "OK resume merged" in source


def test_chain_merge_runs_the_script_at_each_comparison() -> None:
    shared = _read(_SHARED)
    names = _between(shared, "**`chain_check.py` makes the head and state comparisons below.**", "## Bootstrap")
    assert "Exit 2 →" in names and "This is not a pass" in names
    assert "`chain check could not run: <first line>`" in names
    assert "Do not run it again hoping for 0" in names
    record = _between(shared, "## Record the head", "## Pre-merge checks (every merge)")
    assert _CALL + "resume --notes <run notes> --id <id> --base <base-branch>" in record
    assert _CALL + "fix-pushed --notes <run notes> --id <id>" in record
    assert "Only `OK resume open`" in record
    assert "compared in context" not in record, "the by-eye instruction is back"
    checks = _between(shared, "## Pre-merge checks (every merge)", "## Merge, then confirm it landed")
    assert _CALL + "before-merge --notes <run notes> --id <id> --base <base-branch>" in checks
    assert ".head.sha" not in checks, "step 1 reads the PR by eye again"
    landed = _between(shared, "## Merge, then confirm it landed", "## A fix needed after a merge")
    assert landed.count(_CALL + "after-merge --notes <run notes> --id <id> --base <base-branch>") == 2
    # One spelling of the exit-2 reason in every chain file.
    for path in (_SHARED, *_chain_files()):
        text = _read(path)
        assert "`chain check could not run`" not in text, f"{path.name} drops `: <first line>`"
    assert "a relative path\nis read from the primary clone" in names.lower()
    assert "never written\ninside a worktree" in names and "expands no glob" in names
    merge_error = _between(shared, "### If the merge call fails", "## A fix needed after a merge")
    assert "`merged at a head this run did not check`" in merge_error.split("Exit 0 (`MERGED`)")[0], (
        "a merge of another head must be recorded as such, not as `merge error: …`"
    )
    assert "`--root <worktree>`" in names


# requirement: small-change-chains / A small change runs only after the changes it depends on merged
def test_multi_lite_runs_the_script_at_resume_dependencies_and_its_fix() -> None:
    loop = _read(_LITE_LOOP)
    step_2 = _between(loop, "2. **Resume check", "3. **Ensure the right base.**")
    assert _CALL + "resume --notes <ledger> --id <id> --base <base-branch>" in step_2
    assert "<date>" not in loop, "a dated path invites today's date in place of this run's ledger"
    assert "whatever date it carries" in step_2
    assert "repos/<owner>/<repo>/pulls/" not in step_2 and "Read a pull request" not in step_2
    assert "or exit 2** →" in step_2, "exit 2 at resume must leave the PR unmerged"
    step_3 = _between(loop, "3. **Ensure the right base.**", "4. **Run `/cla:lite-pr`")
    assert _CALL + "deps --notes <ledger> --ids <every id in depends_on>" in step_3
    assert "--against origin/<base-branch>" in step_3
    blocked = next(line for line in step_3.splitlines() if "deps --notes" in line)
    assert "Exit 1 → mark this candidate `blocked-by-upstream-failure`" in blocked
    assert "Exit 2 → the same" in blocked
    step_7 = _between(loop, "7. **Enforce `/cla:lite-pr`'s deferred review findings", "8. **Merge per the confirmed policy")
    assert _CALL + "fix-pushed --notes <ledger> --id <id>" in step_7


# requirement: change-chains / A resumed chain acts only on its own pull request at the recorded head
def test_multi_pr_runs_the_script_at_resume_and_its_fix() -> None:
    loop = _read(_PR_LOOP)
    step_1 = _between(loop, "1. **Resume check.**", "2. **Capture a real start timestamp**")
    # One file, this chain's: a glob over every dated file would read an old chain's row for a
    # reused change name, and its merged PR would pass as this change's.
    notes = "--notes <run notes>"
    assert _CALL + f"resume {notes} --id <name> --base <base-branch>" in step_1
    assert "the one holding its `## Chain start` line" in step_1
    assert "multi-pr-run-notes-*" not in step_1
    assert "`chain check could not run: <first line>` on exit 2 are each a Tier A halt" in step_1
    step_5 = _between(loop, "5. **Merge", "6. **Capture a real end timestamp**")
    assert "takes this chain's notes file as its `<run notes>`, never another chain's" in step_5
    skill = _read(_PR / "SKILL.md")
    assert "**This chain's notes file is the one holding its `## Chain start` line**" in skill
    assert "never a glob" in skill
    gate = _read(_PR / "references" / "discover-and-gate.md")
    assert "The file holding that line is this run's notes file from then on" in gate
    step_4 = _between(loop, "4. **No-unresolved-issues enforcement", "4a. **Record the obligations")
    assert _CALL + f"fix-pushed {notes} --id <name>" in step_4


def test_the_fork_workflow_is_named_as_a_known_limitation():
    # chain_check.py refuses a cross-repository PR, so a fork workflow stops every merge; the shared
    # merge file says so rather than leaving the user to read `not opened by this chain` as a bug.
    text = " ".join(_read(_SHARED).split())
    assert "Known limitation: in a fork workflow" in text
    assert "every merge stops as `not opened by this chain`" in text
