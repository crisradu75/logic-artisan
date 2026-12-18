"""Shared helpers and fixtures for the `check_spec_proof.py` tests, which were one file (`test_check_spec_proof.py`) until it was split by rule family. Each `test_check_spec_proof_*.py` beside this module imports what it uses from here.

The original module docstring follows.

Tests for check_spec_proof.py, the shipped requirement-to-proof checker.

Each test builds a throwaway git repo under tmp_path: a base commit on `main`,
then edits on top of it, so "changed since the merge-base" is a real git diff.
The marker strings the fixtures write are built as single-line f-strings so no
line of THIS file starts with a comment token followed by a marker, which the
checker (run read-only over the real repo) would otherwise read as a marker.
"""

from __future__ import annotations
import importlib.util
import subprocess
import sys
from pathlib import Path
import pytest


_REPO = Path(__file__).resolve().parents[4]


_SCRIPT = _REPO / ".claude" / "plugins" / "cla" / "skills" / "_shared" / "scripts" / "check_spec_proof.py"


_spec = importlib.util.spec_from_file_location("check_spec_proof", _SCRIPT)


csp = importlib.util.module_from_spec(_spec)


sys.modules["check_spec_proof"] = csp


_spec.loader.exec_module(csp)


FACTS = "cla.io/project-facts.md"


SPEC = "openspec/specs/alpha/spec.md"


def _spec_text(*reqs: tuple[str, str]) -> str:
    """A live spec: each req is (heading, body-with-scenarios)."""
    out = ["# alpha Specification", "", "## Purpose", "", "Something.", "", "## Requirements", ""]
    for heading, body in reqs:
        out += [f"### Requirement: {heading}", "", body, ""]
    return "\n".join(out)


def _delta_text(added: list[tuple[str, str]] = (), modified: list[tuple[str, str]] = ()) -> str:
    out = ["# Spec Delta", "", "## Purpose", "", "Something.", ""]
    for title, reqs in (("ADDED", added), ("MODIFIED", modified)):
        if reqs:
            out += [f"## {title} Requirements", ""]
            for heading, body in reqs:
                out += [f"### Requirement: {heading}", "", body, ""]
    return "\n".join(out)


def _scn(name: str, then: str = "it works") -> str:
    return f"#### Scenario: {name}\n\n- **WHEN** x\n- **THEN** {then}"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def _marker(kind: str, spec: str, heading: str) -> str:
    return f"# {kind}: {spec} / {heading}\ndef test_x():\n    pass\n"


def _build_repo(root: Path) -> None:
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    _git(root, "config", "commit.gpgsign", "false")
    _write(root, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(root, "tests/test_old.py", _marker("requirement", "alpha", "Old rule"))
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "checkout", "-q", "-b", "feat")


@pytest.fixture
def repo(tmp_path: Path, cached_git_repo):
    """A repo whose base commit (branch main) holds one live spec with one proven requirement."""
    return cached_git_repo("check_spec_proof", _build_repo, tmp_path / "r")


def run(root: Path, capsys, *extra: str) -> tuple[int, str, str]:
    code = csp.main(["--root", str(root), "--base", "main", *extra])
    cap = capsys.readouterr()
    return code, cap.out, cap.err


NEW_REQ = ("New rule", "New SHALL.\n\n" + _scn("New case"))


CONFIG = "openspec/config.yaml"


def _config(root: Path, chars: str = "500 characters or fewer", scn: str = "at most 3 scenarios", reqs: str = "at most 8 requirements") -> None:
    rule = "Write each requirement as one sentence of " + chars + ", with " + scn + ". A spec holds " + reqs + "."
    _write(
        root,
        CONFIG,
        "schema: spec-driven\n\nrules:\n  proposal:\n    - Keep it short, at most 2 scenarios of prose.\n  specs:\n    - \""
        + rule
        + "\"\n    - Another rule.\n  tasks:\n    - Keep tasks at most 99 requirements long.\n",
    )


def _fmt(root: Path, capsys) -> tuple[int, str]:
    code, out, _ = run(root, capsys)
    return code, "\n".join(line for line in out.splitlines() if line.startswith("PROBLEM format"))


FOUR = ("Four", "SHALL.\n\n" + "\n\n".join(_scn(f"S{i}", then=f"t{i}") for i in range(4)))


# ---- purpose notes (advisory: a NOTE line, never a problem, never the exit code) ----


def _with_purpose(root: Path, purpose: str) -> None:
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(root, SPEC, text.replace("Something.", purpose))


def _purpose_out(root: Path, capsys, purpose: str) -> tuple[int, list[str]]:
    _with_purpose(root, purpose)
    code, out, _ = run(root, capsys)
    return code, [l for l in out.splitlines() if l.startswith("NOTE purpose")]


def _problems(out: str) -> list[str]:
    return [l for l in out.splitlines() if l.startswith("PROBLEM")]


# ---- the three-part scenario marker: `scenario: <spec> / <requirement> / <scenario>` ----


def _scenario_repo(repo, *reqs: tuple[str, str]) -> None:
    """A scenario-granularity repo whose live spec holds `reqs` and whose only marker is a `tests/` file the caller writes."""
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, SPEC, _spec_text(*reqs))
    _write(repo, "tests/test_old.py", "")
