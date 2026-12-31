"""`--merge` merges one run's pull request through the chain's checks, and only when asked.

`skills/_shared/references/single-merge.md` holds what differs for a single run and points at
`chain-merge.md` by heading for the rest. The step is prose a model follows, so these tests read that
prose: the headings it borrows exist, no second copy of the merge command appears, every refusal has
its reason, and nothing answers the merge prompt for the user. The one-row notes file it tells the
model to write is parsed by `chain_check.py` itself.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

_SKILLS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "skills"
_REFS = _SKILLS / "_shared" / "references"
_SINGLE = _REFS / "single-merge.md"
_CHAIN = _REFS / "chain-merge.md"
_POINTER = "skills/_shared/references/single-merge.md"
_BORROWED = ("Record the head", "Pre-merge checks (every merge)", "Merge, then confirm it landed",
             "If the merge call fails")

sys.path.insert(0, str(_SKILLS / "_shared" / "scripts"))
import chain_check  # noqa: E402


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _section(path: Path, start: str) -> str:
    """The `## ` section whose heading starts with `start`, flattened."""
    parts = path.read_text(encoding="utf-8").split(f"\n## {start}", 1)
    assert len(parts) == 2, f"{path.name} has no section {start!r}"
    return " ".join(parts[1].split("\n## ", 1)[0].split())


def _headings(path: Path) -> set[str]:
    return set(re.findall(r"^#{2,3} (.+)$", path.read_text(encoding="utf-8"), re.M))


# requirement: change-workflow / A single merge needs a clean and checked run
@pytest.mark.parametrize("heading", _BORROWED)
def test_every_chain_section_a_single_merge_follows_exists(heading: str) -> None:
    assert f'"{heading}"' in _flat(_SINGLE), f"single-merge.md no longer names {heading!r}"
    assert heading in _headings(_CHAIN), f"chain-merge.md has no section {heading!r}"


def test_the_cleanup_pointer_resolves() -> None:
    title = "Before any removal, list what would be lost"
    assert f'"{title}"' in _flat(_SINGLE)
    assert title in _flat(_REFS / "cleanup.md")


# requirement: change-workflow / A single merge needs a clean and checked run
def test_every_refusal_leaves_the_pull_request_open_with_its_reason() -> None:
    text = _flat(_SINGLE)
    assert ('Any check below that fails, or could not run, leaves the pull request open, because "could not '
            'check" is never "safe to merge"') in text
    assert "`Merge: not merged — <reason>`, then the pull request's link and no merge command" in text
    clean = _section(_SINGLE, "1. ")
    for reason in ("`<phase>: <its reason>`", "`open finding: <finding>`", "`earlier review not seen by this run`",
                   "`stacked child: lands after its parent`", "`wrong base (<base>)`"):
        assert reason in clean, reason
    assert "A review that was skipped counts as `warn`" in clean
    assert "Fix nothing here, and try nothing again beyond the retries the borrowed sections themselves give" in text
    checks = _section(_SINGLE, "3. ")
    assert "always runs on `head_sha`, whatever the pull request changes" in checks
    assert "`full gate unavailable`" in checks
    assert "check_spec_proof.py\" --root <work tree> --base origin/<base branch>`. Any exit but 0 → `spec proof:" in checks
    # The borrowed section only warns about this in a chain; a single run must not pick that up.
    assert 'This replaces that section\'s "Spec proof, warn only"' in checks
    assert "a single run leaves the pull request open" in checks


# requirement: change-workflow / A single merge needs a clean and checked run
def test_a_deferred_blocking_finding_leaves_the_pull_request_open() -> None:
    # Revise counts a deferred finding as closed and can end `ok`, so no phase status catches it.
    clean = _section(_SINGLE, "1. ")
    assert "**A blocking finding was deferred** → `deferred finding: <finding>`" in clean
    assert 'Any entry under the report\'s "Deferred Known Issues" counts' in clean
    assert "even when every phase ended `ok`" in clean
    handoff = _SKILLS / "spec-to-pr" / "references" / "handoff.md"
    assert 'any entry under "Deferred Known Issues" leaves the PR open, even when Revise ended `ok`' in _section(handoff, "7. ")
    assert 'when "Deferred Known Issues" holds any entry, that §7 will leave the PR open' in _section(handoff, "4. ")


# requirement: lite-change-workflow / A small change without OpenSpec
def test_a_lite_run_opens_its_pull_request_and_is_tested_again_only_before_a_merge() -> None:
    lite = _flat(_SKILLS / "lite-pr" / "SKILL.md")
    assert "lite-pr writes no delta file and nothing under `openspec/changes/`" in lite
    assert "only to change an outcome or interface they state" in lite
    assert "Run steps 1–3 on what they find, then stop: there is no third pass" in lite
    merge = lite.split("### Merge (only with `--merge`)", 1)[1].split("## Autonomy", 1)[0]
    assert "the full test gate passes on the commit this run last pushed" in merge


# requirement: change-workflow / A single merge needs a clean and checked run
def test_the_head_is_the_one_this_run_pushed() -> None:
    # The merge step opens after the report, so each skill keeps the id where it makes its last push.
    for path, start in ((_SKILLS / "lite-pr" / "references" / "run-record.md", "3. "),
                        (_SKILLS / "spec-to-pr" / "references" / "handoff.md", "6. ")):
        push = _section(path, start)
        assert push.index("git push ") < push.index("git rev-parse HEAD ```"), path.name
        assert "keep the full commit id the last command prints" in push, path.name
    head = _section(_SINGLE, "2. ")
    assert "the full commit id `git rev-parse HEAD` printed right after this run's own last push" in head
    assert ("Never take it from GitHub or read it later, because a commit someone else pushed meanwhile would "
            "then look like this run's") in head


# requirement: change-workflow / A single merge needs a clean and checked run
def test_the_notes_file_is_one_chain_check_reads(tmp_path: Path) -> None:
    fences = re.findall(r"^```\n(.*?)^```", _SINGLE.read_text(encoding="utf-8"), re.M | re.S)
    assert len(fences) == 1, "single-merge.md should hold one table and no other code block"
    head = "a1" * 20
    filled = fences[0].replace("<branch>", "feature/a").replace("<pr>", "7").replace("<head_sha>", head)
    assert "<" not in filled, "a placeholder the text does not explain"
    notes = tmp_path / "single-merge-7.md"
    notes.write_text(filled, encoding="utf-8")
    assert "`--id this-run`" in _flat(_SINGLE)
    row = chain_check.row_for(notes, "this-run")
    assert (row.pr(), row.branch(), row.head()) == (7, "feature/a", head)


# requirement: change-workflow / The user confirms a single merge
def test_nothing_answers_the_merge_prompt_for_the_user() -> None:
    call = _section(_SINGLE, "4. ")
    assert "**without its `ALLOW_PR_MERGE=1` prefix**" in call
    assert ("Never set `ALLOW_PR_MERGE` for this merge, inline or exported, and never respell the call to avoid the "
            "prompt, because in a single run nobody has confirmed the merge before it") in call
    assert "`declined at the merge prompt`" in call
    # Set in the environment, the variable makes the guard hook skip the prompt with no prefix at all.
    # The wider override silences the merge prompt too, so it refuses the same way.
    assert "**`printenv ALLOW_DESTRUCTIVE_GIT` prints a value** → `ALLOW_DESTRUCTIVE_GIT is set in this session`" in _section(_SINGLE, "1. ")
    assert ("**`printenv ALLOW_PR_MERGE` prints a value** → `ALLOW_PR_MERGE is set in this session`"
            in _section(_SINGLE, "1. "))
    # A second copy of the command would drift from the chain's, and the prefix would skip the prompt.
    raw = _SINGLE.read_text(encoding="utf-8")
    assert not re.search(r"ALLOW_PR_MERGE=1 gh|gh pr merge|gh api|pulls/\S+/merge", raw)


# requirement: change-workflow / A single run merges only when asked
# requirement: change-workflow / A change becomes a risk-reviewed pull request
def test_both_skills_reach_the_merge_only_through_the_flag() -> None:
    lite = _flat(_SKILLS / "lite-pr" / "SKILL.md")
    spec = _flat(_SKILLS / "spec-to-pr" / "SKILL.md")
    assert "### Merge (only with `--merge`) **lite-pr merges nothing unless the user passed `--merge`" in lite
    assert f"**With `--merge`, and only then,** follow `${{CLAUDE_PLUGIN_ROOT}}/{_POINTER}`" in spec
    assert _POINTER in lite
    assert "Without the flag, neither merges." in _flat(_SINGLE)
    seven = _section(_SKILLS / "spec-to-pr" / "references" / "handoff.md", "7. ")
    assert "Without the flag, skip this section" in seven and _POINTER in seven
    # No other shipped file starts the step.
    named_by = {p.relative_to(_SKILLS).as_posix() for p in _SKILLS.rglob("*.md")
                if p != _SINGLE and "single-merge.md" in p.read_text(encoding="utf-8")}
    assert named_by == {"_shared/README.md", "_shared/references/chain-merge.md", "lite-pr/SKILL.md",
                        "spec-to-pr/SKILL.md", "spec-to-pr/references/handoff.md"}


# requirement: change-workflow / The user confirms a single merge
def test_merge_with_unattended_stops_before_any_phase() -> None:
    lite = _flat(_SKILLS / "lite-pr" / "SKILL.md")
    assert "**`--merge` together with `--unattended` ends the run here** with `Stopped: flags —" in lite
    assert "`--merge` given as well → ends before any phase with `Stopped: flags — <why>`" in lite
    spec = _flat(_SKILLS / "spec-to-pr" / "SKILL.md")
    assert "`--merge` with it stops the same way, before any phase, because nobody is there to answer" in spec


# requirement: change-workflow / A single merge is reported only once confirmed
def test_merged_is_said_only_after_the_after_merge_check() -> None:
    after = _section(_SINGLE, "5. ")
    assert "`Merge: merged as <merge_commit>`, only when `after-merge` exited 0" in after
    assert "`Merge: not confirmed — <reason>`, with the link, and never \"merged\"" in after
    other = after.split("`Merge: merged, but not as this run checked it — <reason>`", 1)[1].split(" - Which branch", 1)[0]
    for reason in ("merged at a head this run did not check", "wrong base (<base>)", "not open (state MERGED)"):
        assert f"`{reason}`" in other, reason
    assert 'Never report such a pull request as "not merged"' in other
    for skill in ("lite-pr", "spec-to-pr"):
        assert "with `--merge`, the closing `Merge:` line" in _section(_SKILLS / skill / "SKILL.md", "Interface"), skill


# requirement: lite-change-workflow / A lite run reads its flags only around the description
def test_lite_pr_reads_flags_only_at_the_ends_of_the_description() -> None:
    mode = _section(_SKILLS / "lite-pr" / "SKILL.md", "Mode detection")
    assert 'Flags ("Interface") are read only from its start and its end, and taken off.' in mode
    assert ("A flag name inside the description stays part of it and turns nothing on; the mode line then names it: "
            "`Kept as text, not flags: <tokens>`") in mode


# requirement: skill-interfaces / A chain does its own merging
def test_no_chain_passes_the_merge_flag() -> None:
    invocation = re.compile(r"Skill\([^)]*\)")
    seen = 0
    for path in _SKILLS.rglob("*.md"):
        for call in invocation.findall(_flat(path)):
            seen += 1
            assert "--merge" not in call, f"{path.name}: {call}"
    assert seen >= 10, seen
    assert "Either one: never with `--merge`, because this run does the merging" in _flat(_SKILLS / "autopilot" / "SKILL.md")
    assert "never pass it `--merge`, because with `--unattended` that stops the run" in _flat(_SKILLS / "multi-pr" / "SKILL.md")
    assert ("its `--merge` flag is for a run someone is watching, so never pass it here, because it would stop the run"
            in _flat(_SKILLS / "multi-lite" / "SKILL.md"))
