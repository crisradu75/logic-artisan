"""Drift guard: the plugin README's guard table must agree with DEVELOPER-GUIDE's.

DEVELOPER-GUIDE.md section 8 is the one full reference for the guard hooks. The plugin README
ships alone, to repos that never see the guide, so it keeps its own, shorter table. Two tables
drift, so this checks, per hook row:

1. Both tables list the same hooks, each under the same severity (Block, Ask or Warn).
2. The shipped row's meaning is no wider than the guide's: every code token the shipped cell
   names (a command, a flag, a path, a trailer) also appears in the guide's cell for that hook.
   The shipped cell may say less; it may not name something the guide does not.

3. The `ask-destructive-git` known misses are listed once, in the plugin README. The guide's row
   points at that README and holds no list of its own.

A table row's severity is on its first row only; later rows of the group have an empty first cell.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_GUIDE = _REPO_ROOT / "DEVELOPER-GUIDE.md"
_PLUGIN_README = _REPO_ROOT / ".claude" / "plugins" / "cla" / "README.md"
_HEADER = "| Severity | Hook | Fires on |"


def _split_row(line: str) -> list[str]:
    """Cells of a table row, splitting on pipes that are not inside a backtick span."""
    cells, cur, in_code = [], [], False
    for ch in line.strip().strip("|"):
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    cells.append("".join(cur).strip())
    return cells


def _guard_rows(path: Path) -> dict[str, tuple[str, str]]:
    """Hook name -> (severity word, fires-on cell) from the file's guard table."""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == _HEADER)
    rows: dict[str, tuple[str, str]] = {}
    severity = ""
    for ln in lines[start + 2:]:
        if not ln.startswith("|"):
            break
        sev, hook, fires = (_split_row(ln) + ["", "", ""])[:3]
        word = re.match(r"\*\*(\w+)\*\*", sev)
        if word:
            severity = word.group(1)
        name = hook.strip("`")
        assert name not in rows, f"{path.name}: hook {name} appears twice in the guard table"
        rows[name] = (severity, fires)
    return rows


def _tokens(cell: str) -> set[str]:
    return set(re.findall(r"`([^`]+)`", cell))


def test_both_guard_tables_list_the_same_hooks_under_the_same_severity():
    guide = _guard_rows(_GUIDE)
    shipped = _guard_rows(_PLUGIN_README)
    assert guide, "found no rows in the guide's guard table"
    assert set(guide) == set(shipped), (
        f"only in the guide: {sorted(set(guide) - set(shipped))}; "
        f"only in the plugin README: {sorted(set(shipped) - set(guide))}"
    )
    wrong = {h: (shipped[h][0], guide[h][0]) for h in guide if shipped[h][0] != guide[h][0]}
    assert not wrong, f"severity differs (plugin README, guide): {wrong}"


def test_a_shipped_guard_row_names_nothing_the_guide_row_does_not():
    guide = _guard_rows(_GUIDE)
    shipped = _guard_rows(_PLUGIN_README)
    wider = {}
    for hook, (_, cell) in shipped.items():
        extra = _tokens(cell) - _tokens(guide[hook][1]) if hook in guide else set()
        if extra:
            wider[hook] = sorted(extra)
    assert not wider, f"plugin README names tokens the guide's row does not: {wider}"


def test_the_guide_points_at_the_one_known_miss_list_and_keeps_none():
    readme = _PLUGIN_README.read_text(encoding="utf-8")
    heading = "**Known misses of `ask-destructive-git`**"
    assert readme.count(heading) == 1, "the plugin README lost its known-miss list"
    after = readme.split(heading, 1)[1].split("\n- **`ask-plugin-cache-edit`**", 1)[0]
    assert "\n  - " in after, "the known-miss heading has no list under it"
    _, cell = _guard_rows(_GUIDE)["ask-destructive-git"]
    assert ".claude/plugins/cla/README.md#always-on-guardrails-hooks" in cell
    assert "known misses" in cell
    assert not re.search(r"(?i)known misses?\s*:", cell), "the guide row holds a second list"


def test_the_row_reader_splits_on_pipes_outside_code_spans():
    row = "| | `warn-x` | a `a|b` pattern |"
    assert _split_row(row) == ["", "`warn-x`", "a `a|b` pattern"]
