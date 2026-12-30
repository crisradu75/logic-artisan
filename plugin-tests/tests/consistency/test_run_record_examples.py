"""The example each run-record recipe builds from is a record the writer accepts.

The producer is told to build its record from an example and, on a refusal,
to rebuild it from that example. That only works if the example itself passes:
an example carrying `"mode": "description|explore-result|existing-change"` is
refused on every copy, and the one retry is spent on the example's own defect.
So the example is extracted from the file the recipe points at and run through
`SHAPES` exactly as written.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import log_run

_SKILLS = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "skills"

# (ledger, file the recipe points at, how the example is fenced there)
EXAMPLES = [
    ("spec-to-pr-runs.jsonl", _SKILLS / "_shared" / "references" / "run-log-schema.md",
     re.compile(r"spec-to-pr-runs\.jsonl <<'JSON'\n(.*?)\nJSON\n", re.S)),
    ("lite-pr-runs.jsonl", _SKILLS / "_shared" / "references" / "run-log-schema.md",
     re.compile(r"lite-pr-runs\.jsonl <<'JSON'\n(.*?)\nJSON\n", re.S)),
]

# Optional fields the example leaves out: absence of the first carries meaning, and the
# writer works the second out, so a model must not copy a value for it.
_ABSENCE_MEANS_SOMETHING = {"spec_mismatches", "wall_minutes"}


# requirement: run-ledgers / The spec-to-pr run record
# requirement: run-ledgers / The lite-pr run record
@pytest.mark.parametrize("ledger, path, fence", EXAMPLES, ids=[e[0] for e in EXAMPLES])
def test_the_example_is_a_record_the_writer_accepts(ledger: str, path: Path, fence) -> None:
    found = fence.findall(path.read_text(encoding="utf-8"))
    assert len(found) == 1, f"{path.name}: expected one example, found {len(found)}"
    record = json.loads(found[0])
    assert log_run.shape_problems(record, log_run.SHAPES[ledger]) == []
    # The example carries every field the record defines, so a model copying it
    # leaves none out: an optional field missing from the example is one no run writes.
    # The one exception is a field whose absence means something; copied, it would record a false value.
    shape = log_run.SHAPES[ledger]
    assert set(record) == (set(shape[1]) | set(shape[2])) - _ABSENCE_MEANS_SOMETHING


# requirement: run-ledgers / Counting review findings that set the code against the specs
def test_the_example_leaves_out_the_spec_mismatch_count() -> None:
    # Absent means no reviewer got the spec-aware ask; a `0` copied from the example would claim one did
    # and found nothing.
    text = (_SKILLS / "_shared" / "references" / "run-log-schema.md").read_text(encoding="utf-8")
    example = json.loads(EXAMPLES[0][2].findall(text)[0])
    assert "spec_mismatches" not in example
    assert "spec_mismatches" in log_run.SHAPES["spec-to-pr-runs.jsonl"][2]


# requirement: run-ledgers / The spec-to-pr run record
def test_the_diagnose_escalation_is_counted_where_it_happens() -> None:
    # Handoff writes the count at the end of a long run; counted only then, it
    # is rebuilt from memory of the Test loop.
    text = (_SKILLS / "spec-to-pr" / "SKILL.md").read_text(encoding="utf-8")
    site = text.index("escalate to `/cla:diagnose` via `Skill(cla:diagnose, args=")
    assert "add one to the run's `escalated_to_diagnose` count now" in text[site:site + 300]
