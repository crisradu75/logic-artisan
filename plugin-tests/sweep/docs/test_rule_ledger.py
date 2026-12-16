"""`docs/rule-ledger.md` is well formed: the owner's list of protected-area rules.

The ledger lists the shipped plugin's rules that guard a protected area, one line each, with the
area and the rule's origin (principle 6 of `cla.io/decisions/cla-foundation-2026-11-17.md`, narrowed
by the owner on 2026-12-16; `docs/evidence.md`, "The rule ledger lists protected-area rules only").
The rule's reason lives in the shipped sentence itself, not here.

What it checks, and only this:
- every entry parses as `- <area> | <origin> | <summary>` under a `## <file>` heading;
- the ledger is not empty;
- every heading names a file that exists under `.claude/plugins/cla/`;
- every area is one of the fixed protected areas, and every origin is non-empty.

It does not scan the shipped text for `never`, `always` or `must`, and it does not match the summary
against the shipped line: the summary describes the rule, so rewording a rule fails nothing. Whether
every protected rule has an entry is the owner's audit, not this test's.
"""
from __future__ import annotations

from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
_PLUGIN = _REPO / ".claude" / "plugins" / "cla"
_LEDGER = _REPO / "docs" / "rule-ledger.md"

PROTECTED = {
    "money", "personal data", "accessibility", "user's files", "shipped to other repos",
    "security", "safe writes", "honesty",
}


def parse_ledger(text: str) -> tuple[dict[str, list[tuple[str, str, str]]], list[str]]:
    """Return ({path: [(area, origin, summary), ...]}, problems)."""
    sections: dict[str, list[tuple[str, str, str]]] = {}
    problems: list[str] = []
    current: str | None = None
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            current = line[3:].strip()
            if current in sections:
                problems.append(f"line {n}: duplicate section {current}")
            sections.setdefault(current, [])
            continue
        if not line.startswith("- ") or current is None:
            continue
        parts = line[2:].split(" | ", 2)
        if len(parts) != 3 or not parts[2].strip():
            problems.append(f"line {n}: not `- area | origin | summary`: {line}")
            continue
        area, origin, summary = (p.strip() for p in parts)
        sections[current].append((area, origin, summary))
    return sections, problems


@pytest.fixture(scope="module")
def ledger():
    sections, problems = parse_ledger(_LEDGER.read_text(encoding="utf-8"))
    assert not problems, "\n".join(problems)
    return sections


def test_the_ledger_parses_and_is_not_empty(ledger):
    assert sum(len(v) for v in ledger.values()) > 0


def test_every_section_names_a_shipped_file(ledger):
    missing = [p for p in ledger if not (_PLUGIN / p).is_file()]
    assert not missing, f"ledger sections with no such file under .claude/plugins/cla/: {missing}"


def test_every_entry_names_a_protected_area_and_an_origin(ledger):
    bad = []
    for path, entries in ledger.items():
        for area, origin, summary in entries:
            if area not in PROTECTED:
                bad.append(f"{path}: area {area!r} is not a protected area: {summary}")
            if not origin:
                bad.append(f"{path}: empty origin (write `none found`): {summary}")
    assert not bad, "\n".join(bad)


def test_the_parser_rejects_a_malformed_entry():
    sections, problems = parse_ledger("## a.md\n- security | x\n")
    assert problems and not sections["a.md"]


def test_the_summary_keeps_a_pipe_inside_it():
    sections, problems = parse_ledger("## a.md\n- security | #1 | run `a | b` once, never twice\n")
    assert not problems
    assert sections["a.md"][0] == ("security", "#1", "run `a | b` once, never twice")
