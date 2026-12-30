"""The chain skills and right-model no longer contradict each other or point at nothing.

Each test pins one blocking defect a plugin analysis found. Prose has no compiler, so a test
reads the sentence that was wrong and the sentence that replaced it.
"""

from __future__ import annotations

from pathlib import Path

_SKILLS = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills"


def _flat(rel: str) -> str:
    return " ".join((_SKILLS / rel).read_text(encoding="utf-8").split())


def test_multi_lite_sends_protected_changes_not_lite_ones_to_spec_to_pr():
    text = _flat("multi-lite/SKILL.md")
    assert "A change that touches a protected area belongs on `spec-to-pr`" in text
    assert "such a change belongs on `spec-to-pr`" not in text


def test_a_lite_pr_git_state_halt_halts_the_whole_chain():
    """The primary clone's git state is every later candidate's base, so lite-pr's Ship halt on
    git_state stops the run instead of quarantining one candidate."""
    skill = _flat("multi-lite/SKILL.md")
    loop = _flat("multi-lite/references/candidate-loop.md")
    assert "Its `git_state.py` halt in Ship halts the whole run" in skill
    assert "halts the candidate" not in skill
    assert "record `failed — git_state exit <n>` in this candidate's ledger row" in loop
    assert "every later candidate listed as not run" in loop
    assert "one deliberate halt" not in loop


def _between(text: str, start: str, end: str) -> str:
    """The text from `start` to `end`; each must occur exactly once."""
    for marker in (start, end):
        assert text.count(marker) == 1, f"{marker!r} occurs {text.count(marker)} times"
    return text.split(start, 1)[1].split(end, 1)[0]


# requirement: small-change-chains / A small-change pull request that conflicts with the base is left open, not rebased
def test_a_conflicting_pr_is_left_open_neither_rebased_nor_merged_into():
    loop = _flat("multi-lite/references/candidate-loop.md")
    step_8 = _between(loop, "8. **Merge per the confirmed policy", "Move to the next candidate")
    assert ("Never rebase a `conflicts` PR nor resolve it with a merge commit, because either changes the "
            "code that was tested and reviewed and this run merges unattended: it is left open, with its "
            "status set as 8b says (`open — conflicts` for a candidate that need not merge before a later "
            "one, `failed-merge — conflicts` with its downstream quarantined for one that must).") in step_8
    # 8b gives the status the sentence names, and quarantines the downstream of a must-merge candidate.
    step_8b = _between(step_8, "**8b. Pre-merge checks", "The chain continues with whatever is not quarantined.")
    assert ("Any reason, on a candidate that need not merge before a later one → set `open — <reason>`"
            ) in step_8b
    assert ("Any reason, on a candidate that must → set `failed-merge — <reason>` and quarantine as defined "
            "at the top of step 8.") in step_8b
    assert "A `depends_on` edge → quarantine its downstream subtree (`blocked-by-upstream-failure`)." in step_8
    # The shared merge checks give a conflicting PR the `conflicts` reason.
    assert "`dirty` → the reason is `conflicts`." in _flat("_shared/references/chain-merge.md")
    # Every PR adds a line to the run ledger, so a sibling's merge can cause it, and no re-run clears it.
    steps = _flat("multi-lite/references/phase4-and-log.md")
    assert "a re-run does not clear it (it is left as `conflicts` again), and that the user resolves it by keeping both lines" in steps
    assert "a refusal in an earlier session) on a PR with no conflict" in steps
    assert ("A resume does not clear it: the PR stays open with the conflict until the user resolves it by keeping "
            "both lines") in _flat("autopilot/SKILL.md")


# requirement: small-change-chains / A failed small change skips its dependents
def test_a_run_that_opens_no_pr_fails_the_candidate_and_skips_its_dependents():
    loop = _flat("multi-lite/references/candidate-loop.md")
    classify = _between(loop, "**Classify the outcome.**", "**Capture the real identifiers")
    arm = _between(classify, "**No PR and no `Stopped:` line.**", "**PR opened.**")
    assert "mark this candidate `failed — no pull request opened`" in arm
    assert "mark everything transitively downstream `blocked-by-upstream-failure`" in arm
    assert "**continue with the next independent candidate**" in arm
    # The report is not trusted alone: GitHub is asked, a PR found is recorded but never merged, and a
    # check that could not run is named rather than read as "no PR".
    assert "**Ask GitHub before trusting the report" in arm
    assert "look that branch up (\"Find a branch's pull request\" in" in arm
    assert "write `review: unresolved` with the reason `pull request missing from report`" in arm
    # A found PR keeps an empty head_sha, so a resume can never count it merged or merge it.
    assert "record its `branch` and `pr_number`, leave `head_sha` empty" in arm
    assert "**Exactly one PR, `open`, whose `sha` equals the local head**" in arm
    # A must-merge candidate never gets `open`: 8a's changed-files check runs first.
    assert "Run 8a's changed-files check" in arm
    assert "`failed-review — pull request missing from report`" in arm
    # Several PRs, a moved head, a closed or merged PR or an unknown checkout is never guessed at.
    assert "mark this candidate `failed — pull request check inconclusive: <what was seen>`" in arm
    assert "`failed — pull request check inconclusive: <what was seen>`" in _flat("multi-lite/references/phase4-and-log.md")
    # An unidentified PR may move shared state, so every later candidate is quarantined, and a resume
    # does not rerun the candidate beside a PR nobody identified.
    assert "treat this as a shared-state match: quarantine every later candidate" in arm
    resuming = loop.split("## Resuming", 1)[1]
    assert ("except one whose status is `failed — pull request check inconclusive`, which is left for the user "
            "with every later candidate still quarantined") in resuming
    # The arm sits before "PR opened", so a run with neither a PR nor a stop never reaches step 6.
    assert classify.index("**No PR and no `Stopped:` line.**") < classify.index("**PR opened.**")
    # Every list of failure reasons names it: the report, the ledger and the hoisted rules.
    assert "`failed — no pull request opened`" in _flat("multi-lite/references/phase4-and-log.md")
    assert "`failed — no pull request opened`" in _flat("multi-lite/references/bootstrap-and-tracking.md")
    skill = _flat("multi-lite/SKILL.md")
    fails_by = _between(skill, "A candidate fails by", "An unmerged candidate that moves shared")
    assert "by a run that ends with no PR and no `Stopped:` line (`no pull request opened`)" in fails_by


# requirement: small-change-chains / A resumed small-change chain merges only the head it checked
def test_a_resume_merges_only_through_step_8b_and_its_no_source_arm():
    loop = _flat("multi-lite/references/candidate-loop.md")
    step_2 = _between(loop, "2. **Resume check", "3. **Ensure the right base.**")
    assert "**`OK resume open`, `review` is `clean`, any other `status`** → re-enter step 8." in step_2
    assert "Step 8 runs every check again from scratch." in step_2
    step_8b = _between(loop, "**8b. Pre-merge checks", "Move to the next candidate")
    assert ("Run them as `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` states, from "
            "\"Pre-merge checks\" through \"If the merge call fails\".") in step_8b
    shared = _flat("_shared/references/chain-merge.md")
    step_3 = _between(shared, "3. **The full Test gate is green on `head_sha`.**", "4. **Remote checks have finished.**")
    assert "`git diff --name-only --no-renames origin/<base-branch>...<head_sha>` prints after" in step_3
    assert "holds no source-affecting path → nothing to gate." in step_3


def test_a_command_only_chain_skill_lists_no_spoken_trigger():
    """`disable-model-invocation` keeps the description from the model, so a quoted
    phrase there can never start the skill and only misleads the reader."""
    for name in ("multi-lite", "multi-pr"):
        skill = (_SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        description = next(line for line in skill.splitlines() if line.startswith("description:"))
        assert "disable-model-invocation: true" in skill
        assert "Triggers:" not in description and "'" not in description, name
        assert f"Started only by typing /cla:{name}." in description


def test_right_model_does_not_deny_the_dispatches_multi_pr_makes():
    right = _flat("right-model/SKILL.md")
    multi_pr = _flat("multi-pr/SKILL.md")
    assert "never dispatches an `Agent` itself" not in right
    assert "`multi-pr` runs whole `spec-to-pr` runs" in right
    assert "not routed per" in right or "never routed per" in right
    # the fact the old sentence contradicted still stands
    assert "Delegate bulk raw-material handling" in multi_pr


def test_multi_spec_points_at_nothing_that_does_not_exist():
    text = _flat("multi-spec/SKILL.md")
    assert "noted above" not in text
    assert "deleted unread" not in text


def test_the_shared_turn_liveness_rule_exists_and_each_chain_skill_points_at_it():
    shared = _SKILLS / "_shared" / "references" / "turn-liveness.md"
    assert shared.is_file()
    body = " ".join(shared.read_text(encoding="utf-8").split())
    assert "pending event" in body and "same message" in body and "exactly two cases" in body
    pointer = "${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md"
    for skill in ("multi-lite", "multi-pr", "multi-spec"):
        assert pointer in _flat(f"{skill}/SKILL.md"), skill


def test_no_shipped_file_cites_a_sentence_that_moved_to_turn_liveness():
    for path in _SKILLS.rglob("*.md"):
        text = " ".join(path.read_text(encoding="utf-8").split())
        assert 'SKILL.md" "Never end a turn' not in text, path
        assert '`multi-lite/SKILL.md` "Never end' not in text, path
    merge = _flat("_shared/references/chain-merge.md")
    assert "`_shared/references/turn-liveness.md` \"A watchdog\" says why `python3`" in merge
    assert "## A watchdog" in _flat("_shared/references/turn-liveness.md").replace("# turn", "# turn")


def test_right_model_names_no_unverified_keyword():
    assert "ultrathink" not in _flat("right-model/SKILL.md")


def test_multi_pr_lists_the_cite_script_and_keeps_the_blocker_list_in_the_loop_reference():
    skill = _flat("multi-pr/SKILL.md")
    assert "scripts/check_cite_drift.py` — the once-per-change cite recheck" in skill
    loop = _flat("multi-pr/references/change-loop.md")
    assert "## Mid-chain blockers" in loop
    assert "(f) a change that cannot be implemented as written" in loop
    assert "(f) a change that cannot be implemented as written" not in skill
