"""lite-pr leaves one run record per opened pull request, on that pull request's branch.

The record's shape is `lib/log_run.py`'s and is tested there. Building and committing it is prose in
`skills/lite-pr/references/run-record.md`, read here.
"""

from __future__ import annotations

import re
from pathlib import Path

_SKILLS = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills"
_RECORD = _SKILLS / "lite-pr" / "references" / "run-record.md"
_SKILL = _SKILLS / "lite-pr" / "SKILL.md"


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


# requirement: run-ledgers / The lite-pr run record
def test_only_a_run_with_an_open_pull_request_writes_a_record() -> None:
    text = _flat(_RECORD)
    assert "**Only a run whose pull request is open writes one.** A run that stopped before that writes none" in text
    assert "One phase entry each for Plan, Implement, Test, Ship and Review" in text
    assert "| Review | a blocking finding is still open or deferred," in text
    # A `warn` stops `--merge`, so a check the skill never calls for must not make one.
    assert ("| Implement | only in a repo with an `openspec/` folder: a live spec this change edited did not pass validation or was not validated, "
            "or the spec proof check found a problem or did not run | |") in text
    assert "both spec checks in a repo with no `openspec/` folder, and spec validation when the change edits no live spec" in text
    order = _flat(_SKILL).split("## Workflow phases ", 1)[1].split("### Explore", 1)[0]
    assert "→ Ship → Review → Record → Merge" in order


# requirement: run-ledgers / The lite-pr run record rides its pull request
def test_the_record_is_committed_on_the_runs_branch_as_its_last_commit() -> None:
    block = re.search(r"^## 3\. Commit it.*?^```\n(.*?)^```", _RECORD.read_text(encoding="utf-8"), re.M | re.S)
    assert block, "the commit block is gone"
    lines = block.group(1).splitlines()
    assert "git_state.py --expect-branch <branch>" in lines[0], "the branch is checked before anything is staged"
    assert lines[1:4] == ["git add -- cla.io/retro/lite-pr-runs.jsonl", 'git commit -m "chore: lite-pr run log"', "git push"]
    assert "ship_check.py\" pushed --branch <branch>" in lines[4]
    text = _flat(_RECORD)
    assert "A non-zero `git_state.py` exit → stage and commit nothing" in text
    assert "This is the run's last commit" in text


# requirement: run-ledgers / The lite-pr run record rides its pull request
# requirement: run-ledgers / Only checked run records are written
def test_a_refused_record_is_retried_once_and_never_fails_the_run() -> None:
    text = _flat(_RECORD)
    assert "rebuild the record from the example, fix them all, and pipe it again, once.**" in text
    assert "Refused again, or any other failure → the stderr line goes in the report and the run finishes" in text
    assert "**A bookkeeping failure never fails the run or changes a phase's status" in text
    assert "any part of the run record not written, committed or pushed" in _flat(_SKILL).split("## Interface ", 1)[1]


# requirement: run-ledgers / A run record's duration comes from the clock
def test_both_skills_read_the_clock_before_the_work_starts() -> None:
    clock = "datetime.now(timezone.utc).isoformat(timespec='seconds')"
    for skill, first_phase in (("lite-pr", "## Workflow phases "), ("spec-to-pr", "### Propose")):
        text = _flat(_SKILLS / skill / "SKILL.md")
        assert text.count(clock) == 1, skill
        assert text.index(clock) < text.index(first_phase), f"{skill} reads the clock after its first phase"
    schema = _flat(_SKILLS / "_shared" / "references" / "run-log-schema.md")
    assert "**Do not write `wall_minutes`: the writer works it out from the two,**" in schema
    assert clock in schema


# requirement: run-ledgers / Token counts are recorded, never estimated
def test_a_missing_token_count_is_left_out() -> None:
    schema = _flat(_SKILLS / "_shared" / "references" / "run-log-schema.md")
    assert "**A source with no count for every part of it is left out, never estimated,**" in schema
    handoff = _flat(_SKILLS / "spec-to-pr" / "references" / "handoff.md")
    assert "(either is left out when it is not known, never estimated)" in handoff


# requirement: change-workflow / The test gate is skipped only for a change that is clearly docs
def test_a_run_ledger_line_does_not_make_a_docs_change_look_like_source() -> None:
    text = _flat(_SKILLS / "_shared" / "references" / "source-affecting.md")
    assert ("(`cla.io/retro/spec-to-pr-runs.jsonl`, `cla.io/retro/lite-pr-runs.jsonl`) counts as a docs file here**, "
            "and both tests above still apply to it") in text
