"""`docs/rule-ledger.md` is well formed: the owner's list of protected-area rules.

The ledger lists the shipped plugin's rules that guard a protected area, one line each, with the
area and the rule's origin (principle 6 of `cla.io/decisions/cla-foundation-2026-11-17.md`, narrowed
by the owner on 2026-12-16; `docs/evidence.md`, "The rule ledger lists protected-area rules only").
The rule's reason lives in the shipped sentence itself, not here.

What it checks, and only this:
- every non-blank line after the header is a `## <file>` heading or a
  `- <area> | <origin> | <summary>` entry, and no entry comes before the first heading;
- the ledger holds at least `MIN_ENTRIES` entries, and every heading has at least one;
- every heading is a relative path to a file inside `.claude/plugins/cla/`, spelled as the file is
  named on disk (letter case, forward slashes), so a Windows run agrees with a Linux one;
- no two headings name the same file once `.` and `..` segments are resolved, and no entry line
  appears twice under one heading;
- every area is one of the fixed protected areas, and every origin is non-empty.

It does not scan the shipped text for `never`, `always` or `must`, and it does not match the summary
against the shipped line: the summary describes the rule, so rewording a rule fails nothing. Whether
every protected rule has an entry is the owner's audit, not this test's.
"""
from __future__ import annotations

import posixpath
from pathlib import Path, PurePosixPath

import pytest

_REPO = Path(__file__).resolve().parents[3]
_PLUGIN = _REPO / ".claude" / "plugins" / "cla"
_LEDGER = _REPO / "docs" / "rule-ledger.md"

PROTECTED = {
    "money", "personal data", "accessibility", "user's files", "shipped to other repos",
    "security", "safe writes", "honesty",
}
# The ledger held 443 entries when it took its protected-only shape. A floor well below that
# catches a parser that silently stops reading entries, without failing on an ordinary removal.
MIN_ENTRIES = 400

Sections = dict[str, list[tuple[str, str, str]]]


def parse_ledger(text: str) -> tuple[Sections, list[str]]:
    """Return ({path: [(area, origin, summary), ...]}, problems).

    Lines before the first `## ` heading are the free-form header, except that a `- ` entry there
    is a problem. After the first heading, every non-blank line must be a heading or an entry.
    """
    sections: Sections = {}
    problems: list[str] = []
    current: str | None = None
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            current = posixpath.normpath(line[3:].strip())
            if current in sections:
                problems.append(f"line {n}: duplicate section {current}")
            sections.setdefault(current, [])
            continue
        if current is None:
            # Plain header bullets are allowed (the ledger's own header has them), so a header
            # line counts as an entry when it has a ` | ` after a head with no markdown marks.
            head = line.split(" | ", 1)[0]
            if line.startswith("- ") and " | " in line and not set(head) & {"*", "`"}:
                problems.append(f"line {n}: entry before the first `## ` heading: {line}")
            continue
        if not line.strip():
            continue
        if not line.startswith("- "):
            problems.append(f"line {n}: not a `## ` heading or a `- ` entry: {line}")
            continue
        parts = line[2:].split(" | ", 2)
        if len(parts) != 3 or not all(p.strip() for p in parts):
            problems.append(f"line {n}: not `- area | origin | summary`: {line}")
            continue
        entry = tuple(p.strip() for p in parts)
        if entry in sections[current]:
            problems.append(f"line {n}: duplicate entry under {current}: {line}")
            continue
        sections[current].append(entry)
    return sections, problems


def count_problems(sections: Sections, floor: int) -> list[str]:
    problems = []
    total = sum(len(v) for v in sections.values())
    if total < floor:
        problems.append(f"{total} entries, fewer than the floor of {floor}")
    problems += [f"section {p} has no entries" for p, entries in sections.items() if not entries]
    return problems


def _on_disk(root: Path, heading: str) -> bool:
    """True when every segment of the heading, as written, matches a directory entry exactly.

    `resolve()` rewrites case to the disk's on Windows and `is_file()` ignores it, so only the
    heading's own text can be compared.
    """
    here = root
    for part in heading.split("/"):
        if part not in {c.name for c in here.iterdir()}:
            return False
        here = here / part
    return True


def heading_problems(sections: Sections, plugin_root: Path) -> list[str]:
    problems = []
    root = plugin_root.resolve()
    for p in sections:
        if PurePosixPath(p).is_absolute() or Path(p).is_absolute():
            problems.append(f"section {p!r} is an absolute path")
            continue
        target = (root / p).resolve()
        if not target.is_relative_to(root):
            problems.append(f"section {p!r} resolves outside the plugin root")
        elif not target.is_file():
            problems.append(f"section {p!r} is not a file under the plugin root")
        elif "\\" in p or not _on_disk(root, posixpath.normpath(p)):
            problems.append(f"section {p!r} is not spelled as the file is named on disk")
    return problems


def entry_problems(sections: Sections) -> list[str]:
    problems = []
    for path, entries in sections.items():
        for area, _origin, summary in entries:
            if area not in PROTECTED:
                problems.append(f"{path}: area {area!r} is not a protected area: {summary}")
    return problems


@pytest.fixture(scope="module")
def ledger():
    sections, problems = parse_ledger(_LEDGER.read_text(encoding="utf-8"))
    assert not problems, "\n".join(problems)
    return sections


def test_the_ledger_holds_entries_in_every_section(ledger):
    problems = count_problems(ledger, MIN_ENTRIES)
    assert not problems, "\n".join(problems)


def test_every_section_names_a_shipped_file(ledger):
    problems = heading_problems(ledger, _PLUGIN)
    assert not problems, "\n".join(problems)


def test_every_entry_names_a_protected_area_and_an_origin(ledger):
    problems = entry_problems(ledger)
    assert not problems, "\n".join(problems)


# --- the checks themselves, on bad input ---------------------------------------------------------

@pytest.mark.parametrize("line", [
    "- keep | security | o | f",  # the old four-field form: `keep` is no area
])
def test_the_old_four_field_form_is_caught(line):
    sections, problems = parse_ledger(f"## a.md\n{line}\n")
    assert not problems
    assert entry_problems(sections)


@pytest.mark.parametrize("area", ["bogus", "none", "User’s files", "user’s files", "Honesty"])
def test_an_unknown_area_is_reported(area):
    sections, problems = parse_ledger(f"## a.md\n- {area} | #1 | a rule\n")
    assert not problems
    assert entry_problems(sections)


@pytest.mark.parametrize("line", [
    "- security | x",            # two fields
    "- security |  | a rule",    # empty origin
    "- security | #1 | ",        # empty summary
    "- security | #1 |",         # no summary at all
    "* security | #1 | a rule",  # wrong bullet
    "  - security | #1 | a rule",  # indented
    "-security | #1 | a rule",   # no space after the dash
    "a bare line",
    "### a.md",
])
def test_the_parser_rejects_a_malformed_line(line):
    sections, problems = parse_ledger(f"## a.md\n{line}\n")
    assert problems and not sections["a.md"]


def test_a_dotted_heading_is_the_same_section_as_the_plain_one():
    _, problems = parse_ledger("## skills/x/SKILL.md\n- security | #1 | a\n"
                               "## skills/./x/SKILL.md\n- security | #1 | b\n")
    assert any("duplicate section" in p for p in problems)


def test_a_copied_entry_line_is_reported():
    _, problems = parse_ledger("## a.md\n- security | #1 | a rule\n- security | #1 | a rule\n")
    assert any("duplicate entry" in p for p in problems)
    _, problems = parse_ledger("## a.md\n- security | #1 | a rule\n- security | #2 | a rule\n")
    assert not problems


def test_the_parser_rejects_an_entry_before_the_first_heading():
    _, problems = parse_ledger("# Rule ledger\n\nprose\n- security | #1 | a rule\n## a.md\n")
    assert problems


def test_a_one_separator_entry_before_the_first_heading_is_reported():
    _, problems = parse_ledger("# Rule ledger\n- security | #1\n## a.md\n- security | #1 | r\n")
    assert any("before the first" in p for p in problems)


def test_the_header_may_hold_prose_and_plain_bullets():
    _, problems = parse_ledger("# Rule ledger\n\nprose\n- **area:** one of the areas\n## a.md\n"
                               "- security | #1 | a rule\n")
    assert not problems


def test_the_summary_keeps_a_pipe_inside_it():
    sections, problems = parse_ledger("## a.md\n- security | #1 | run `a | b` once, never twice\n")
    assert not problems
    assert sections["a.md"][0] == ("security", "#1", "run `a | b` once, never twice")


def test_an_empty_section_and_a_low_count_are_reported():
    assert count_problems({"a.md": [("security", "#1", "x")], "b.md": []}, 1)
    assert count_problems({"a.md": [("security", "#1", "x")]}, 2)
    assert not count_problems({"a.md": [("security", "#1", "x")]}, 1)


@pytest.fixture
def plugin_root(tmp_path):
    root = tmp_path / "plugin"
    (root / "skills" / "x").mkdir(parents=True)
    (root / "skills" / "x" / "SKILL.md").write_text("x", encoding="utf-8")
    (tmp_path / "outside.md").write_text("x", encoding="utf-8")
    return root


def test_a_real_file_heading_passes(plugin_root):
    assert not heading_problems({"skills/x/SKILL.md": []}, plugin_root)


@pytest.mark.parametrize("heading", [
    "skills/x/missing.md",   # no such file
    "skills/x",              # a directory
    "../outside.md",         # escapes the plugin root to a real file
    "skills/../../outside.md",
])
def test_a_bad_heading_is_reported(plugin_root, heading):
    assert heading_problems({heading: []}, plugin_root)


def test_a_heading_with_the_wrong_letter_case_is_reported(plugin_root):
    # passes is_file() on a case-insensitive disk, so only an on-disk name compare catches it
    assert heading_problems({"skills/X/SKILL.md": []}, plugin_root)
    assert heading_problems({"skills/x/skill.md": []}, plugin_root)


def test_a_heading_with_backslashes_is_reported(plugin_root):
    assert heading_problems({"skills\\x\\SKILL.md": []}, plugin_root)


def test_an_absolute_heading_is_reported(plugin_root):
    absolute = (plugin_root / "skills" / "x" / "SKILL.md").resolve().as_posix()
    assert heading_problems({absolute: []}, plugin_root)
    assert heading_problems({"/skills/x/SKILL.md": []}, plugin_root)
