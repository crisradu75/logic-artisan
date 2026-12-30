"""cla-setup: the Test proof question, the echoing seed idioms, the clean spec-map scaffold, and
the granularity-aware OpenSpec tasks rule.

Each test pins one of four fixes: the skill asks for the Test proof granularity (items 10 and 13);
every pinned seed idiom reports `created` or `exists (skipped)`; the spec-map scaffold passes
`check_spec_proof.py` as written; and `seed_openspec_rules.py` never offers two contradictory
`tasks` rules.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[4]
_PLUGIN = _REPO / ".claude" / "plugins" / "cla"
_SKILL = _PLUGIN / "skills" / "cla-setup" / "SKILL.md"
_SEED = _PLUGIN / "skills" / "cla-setup" / "scripts" / "seed_openspec_rules.py"
_CHECKER = _PLUGIN / "skills" / "_shared" / "scripts" / "check_spec_proof.py"

_bash = shutil.which("bash")
_needs_bash = pytest.mark.skipif(_bash is None, reason="bash is required")


def _text() -> str:
    return _SKILL.read_text(encoding="utf-8").replace("\r\n", "\n")


def _ref(name: str) -> str:
    return (_PLUGIN / "skills" / "cla-setup" / "references" / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def _section(start: str, end: str, ref: str | None = None) -> str:
    """A slice of SKILL.md, or of the named references/ file when the step's detail moved there."""
    text = _text() if ref is None else _ref(ref)
    a = text.index(start)
    return text[a : text.index(end, a)]


# requirement: cla-setup / Repo facts and overlay rules on setup
def test_item_13_asks_the_granularity_question_and_item_10_drafts_the_line():
    item_13 = _section("### 13. Confirm, write, check", "**Then run the staleness checker")
    item_10 = _section("### 10. Draft the changes", "### 11.", "overlay-reconcile.md")
    for part in (item_13, item_10):
        assert "Test proof granularity" in part and "`## Test proof`" in part
    assert "recommended" in item_13 and "`requirement`" in item_13
    assert "- Test proof granularity: requirement" in item_10


# requirement: cla-setup / Setup asks the test-proof question once
def test_the_question_is_asked_once_and_only_when_there_is_no_line():
    text = " ".join(_ref("facts-file.md").split())
    item_13 = " ".join(_section("### 13. Confirm, write, check", "**Then run the staleness checker").split())
    assert "when `openspec/` exists and the facts file has no `## Test proof` line: ask once" in item_13
    assert "Ask the user once, with the default recommended" in text
    assert "so never reword or merge it. A reconcile keeps an existing line as written." in text
    assert "Ask for a yes" in item_13 and "before writing anything" in item_13


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_bash
def test_every_part_1_seed_idiom_reports_created_then_exists(tmp_path: Path):
    part_1 = _section("### 1. `cla.io/` directories", "### 5. OpenSpec authoring rules")
    blocks = re.findall(r"```bash\n(.*?)```", part_1, re.DOTALL)
    assert len(blocks) == 4
    script = "\n".join(blocks)
    env = {"ROOT": tmp_path.as_posix(), "PATH": __import__("os").environ["PATH"]}

    def run() -> list[str]:
        out = subprocess.run([_bash, "-c", script], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        assert out.returncode == 0, out.stderr
        return out.stdout.splitlines()

    first = run()
    targets = ["decisions", "feedback", "retro", "lessons-learned"]
    assert [l for l in first if l.startswith("created: ")] == first and len(first) == 8
    assert (tmp_path / "cla.io" / "retro" / "spec-to-pr-runs.jsonl").read_bytes() == b""
    notes = tmp_path / "cla.io" / "feedback" / "notes.md"
    notes.write_text("mine\n", encoding="utf-8")
    ledger = tmp_path / "cla.io" / "retro" / "spec-to-pr-runs.jsonl"
    ledger.write_text("{}\n", encoding="utf-8")
    second = run()
    assert len(second) == 8 and all(l.startswith("exists (skipped): ") for l in second)
    assert notes.read_text(encoding="utf-8") == "mine\n" and ledger.read_text(encoding="utf-8") == "{}\n"
    assert all((tmp_path / "cla.io" / t).is_dir() for t in targets)


def test_the_pinned_idioms_in_the_contract_echo_their_outcome():
    contract = _section("- **Guard every seed write with `[ -e ]`, because a bare `>`", "- **A change to an existing file needs")
    assert contract.count('echo "exists (skipped)') == 3 and contract.count('echo "created') == 3
    assert "|| cat >" not in contract and "|| : >" not in contract


# requirement: cla-setup / Repo facts and overlay rules on setup
def test_the_spec_map_scaffold_passes_the_checker_as_written(tmp_path: Path):
    scaffold = re.search(r"````markdown\n(.*?)````", _ref("spec-map-scaffold.md"), re.DOTALL).group(1)
    # The placeholders carry no link, so only the bullet under "Specs not yet placed" is one.
    assert scaffold.count("](") == 1 and "(#" not in scaffold
    spec = tmp_path / "openspec" / "specs" / "alpha" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(
        "# alpha\n\n## Purpose\n**Serves:** testers.\n\n## Requirements\n\n### Requirement: It works\n"
        "The thing SHALL work.\n\n#### Scenario: Works\n- **WHEN** run\n- **THEN** it works\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_alpha.py").write_text("# requirement: alpha / It works\ndef test_a(): pass\n", encoding="utf-8")
    # What the skill writes: the scaffold with one real bullet for the spec, at the chosen path.
    placed = scaffold.replace(
        "- [<spec name>](<path to openspec/specs/<spec name>/spec.md, relative to this file>)",
        "- [alpha](specs/alpha/spec.md)",
    )
    assert placed != scaffold
    (tmp_path / "openspec" / "spec-map.md").write_text(placed, encoding="utf-8")
    facts = tmp_path / "cla.io" / "project-facts.md"
    facts.parent.mkdir()
    facts.write_text("# Facts\n\n## Spec map\n\n- openspec/spec-map.md\n", encoding="utf-8")
    out = subprocess.run([sys.executable, "-I", str(_CHECKER), "--root", str(tmp_path)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert out.returncode == 0 and "PROBLEM" not in out.stdout, out.stdout + out.stderr


# ---- seed_openspec_rules.py: granularity-aware tasks rule ----

_HEADER = "openspec/config.yaml: exists (skipped), missing or outdated rules (+ add, - remove):"


def _const(name: str) -> str:
    text = _SEED.read_text(encoding="utf-8")
    m = re.search(rf'^{name} = r"""(.*?)\n""".rstrip\("\\n"\)$', text, re.DOTALL | re.MULTILINE)
    assert m
    return m.group(1)


def _scenario_task() -> str:
    m = re.search(r"^SCENARIO_TASK = r'''(.*?)'''$", _SEED.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)
    assert m
    return m.group(1)


def _requirement_task() -> str:
    return next(l for l in _const("RULES").splitlines() if "requirement: <spec> / <heading>" in l)


def _seed(root: Path) -> str:
    out = subprocess.run([sys.executable, "-I", str(_SEED), str(root)], capture_output=True, timeout=120)
    assert out.returncode == 0, out.stderr
    return out.stdout.decode("utf-8")


def _repo(tmp_path: Path, granularity: str | None, config: str | None) -> Path:
    (tmp_path / "openspec").mkdir()
    if config is not None:
        (tmp_path / "openspec" / "config.yaml").write_text(config, encoding="utf-8", newline="\n")
    if granularity is not None:
        (tmp_path / "cla.io").mkdir()
        (tmp_path / "cla.io" / "project-facts.md").write_text(
            f"# Facts\n\n## Test proof\n\n- Test proof granularity: {granularity}\n", encoding="utf-8"
        )
    return tmp_path


def _config_with(task: str) -> str:
    rules = _const("RULES").replace(_requirement_task(), task)
    return f"schema: spec-driven\n\n{rules}\n"


def test_the_scenario_wording_is_also_the_requirement_repos_earlier_wording():
    assert _scenario_task() in _const("RETIRED").splitlines()


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_scenario_repo_is_not_offered_the_requirement_rule(tmp_path: Path):
    repo = _repo(tmp_path, "scenario", _config_with(_scenario_task()))
    assert "rules current" in _seed(repo)


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_scenario_repo_holding_the_requirement_rule_is_told_to_swap_it(tmp_path: Path):
    repo = _repo(tmp_path, "scenario", _config_with(_requirement_task()))
    assert _seed(repo).splitlines() == [
        _HEADER, "+ tasks: " + _scenario_task().strip(), "- tasks: " + _requirement_task().strip(),
    ]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_requirement_repo_holding_the_scenario_rule_is_told_to_swap_it(tmp_path: Path):
    repo = _repo(tmp_path, "requirement", _config_with(_scenario_task()))
    assert _seed(repo).splitlines() == [
        _HEADER, "+ tasks: " + _requirement_task().strip(), "- tasks: " + _scenario_task().strip(),
    ]


# requirement: cla-setup / OpenSpec authoring rules on setup
@pytest.mark.parametrize("granularity, current", [("scenario", _scenario_task), ("requirement", _requirement_task)])
def test_a_repo_holding_the_heading_only_scenario_rule_is_told_to_swap_it(tmp_path: Path, granularity, current):
    new = "`manual: <spec> / <heading>: <reason>`"
    assert new in _scenario_task()
    old = _scenario_task().replace(new, "`manual: <heading>: <reason>`")
    repo = _repo(tmp_path, granularity, _config_with(old))
    assert _seed(repo).splitlines() == [_HEADER, "+ tasks: " + current().strip(), "- tasks: " + old.strip()]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_no_facts_line_means_requirement(tmp_path: Path):
    repo = _repo(tmp_path, None, _config_with(_requirement_task()))
    assert "rules current" in _seed(repo)


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_scenario_repo_is_seeded_with_the_scenario_rule_only(tmp_path: Path):
    repo = _repo(tmp_path, "scenario", None)
    assert "openspec/config.yaml: created" in _seed(repo)
    written = (repo / "openspec" / "config.yaml").read_text(encoding="utf-8")
    assert _scenario_task() in written.splitlines() and _requirement_task() not in written.splitlines()
    assert written.count("  tasks:") == 1


@pytest.mark.parametrize("granularity", ["requirement", "scenario"])
def test_the_report_never_lists_both_tasks_rules_as_missing(tmp_path: Path, granularity: str):
    repo = _repo(tmp_path, granularity, "schema: spec-driven\n")
    adds = [l for l in _seed(repo).splitlines() if l.startswith("+ tasks: ") and ("requirement: <spec>" in l or "scenario: <spec>" in l)]
    assert len(adds) == 1


_SHIPPED_HOOK = _PLUGIN / "hooks" / "git" / "pre-push"
# The first lines of the guard as it first shipped, which older installs still hold.
_STALE_HOOK = b"#!/bin/sh\n# CLA guard: refuse a push that targets the default branch directly.\nexit 0\n"


def _pre_push_repo(tmp_path: Path):
    """A fresh repo, its hook path, and a runner for the skill's compare and replace blocks."""
    blocks = re.findall(r"```bash\n(.*?)```", _section("**The `pre-push` hook is a step", "**Resolving `${CLAUDE_PLUGIN_ROOT}`.**"), re.DOTALL)
    assert len(blocks) == 2
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=60)
    hook = repo / ".git" / "hooks" / "pre-push"
    hook.parent.mkdir(exist_ok=True)

    def run(which: str = "compare") -> str:
        script = blocks[0 if which == "compare" else 1].replace("${CLAUDE_PLUGIN_ROOT}", _PLUGIN.as_posix())
        out = subprocess.run([_bash, "-c", script], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        assert out.returncode == 0, out.stderr
        return out.stdout

    return hook, run


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_bash
def test_a_missing_pre_push_hook_is_copied(tmp_path: Path):
    hook, run = _pre_push_repo(tmp_path)
    assert run().startswith("created:")
    assert hook.read_bytes() == _SHIPPED_HOOK.read_bytes()


# requirement: cla-setup / Setup offers to refresh a stale push guard
@_needs_bash
def test_the_shipped_hook_is_reported_current(tmp_path: Path):
    hook, run = _pre_push_repo(tmp_path)
    hook.write_bytes(_SHIPPED_HOOK.read_bytes())
    assert run().startswith("current:")
    assert hook.read_bytes() == _SHIPPED_HOOK.read_bytes()


@_needs_bash
def test_a_stale_cla_hook_is_shown_and_replaced_only_by_the_second_block(tmp_path: Path):
    hook, run = _pre_push_repo(tmp_path)
    hook.write_bytes(_STALE_HOOK)
    out = run()
    assert out.startswith("stale CLA copy:") and "exit 0" in out
    assert hook.read_bytes() == _STALE_HOOK, "comparing must not write"
    assert run("replace").startswith("replaced:")
    assert hook.read_bytes() == _SHIPPED_HOOK.read_bytes()


@_needs_bash
def test_a_diff_that_cannot_run_fails_the_compare_block(tmp_path: Path):
    """`diff` exits 1 for "they differ" and 2 for "I could not compare"; only 1 is expected."""
    hook, _ = _pre_push_repo(tmp_path)
    hook.write_bytes(_STALE_HOOK)
    block = re.findall(r"```bash\n(.*?)```", _section("**The `pre-push` hook is a step", "**Resolving `${CLAUDE_PLUGIN_ROOT}`.**"), re.DOTALL)[0]
    script = "diff() { return 2; }\n" + block.replace("${CLAUDE_PLUGIN_ROOT}", _PLUGIN.as_posix())
    out = subprocess.run([_bash, "-c", script], cwd=tmp_path / "repo", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert out.returncode != 0


@_needs_bash
@pytest.mark.parametrize(
    "content",
    [
        b"#!/bin/sh\nmine\n",
        # Names the guard, but is the repo's own hook: the marker counts on line 2 only.
        b"#!/bin/sh\nmine\n# CLA guard: refuse a push that targets the default branch directly.\n",
    ],
)
def test_a_foreign_pre_push_hook_is_left_alone_by_both_blocks(tmp_path: Path, content: bytes):
    hook, run = _pre_push_repo(tmp_path)
    hook.write_bytes(content)
    assert run().startswith("exists (skipped):")
    assert run("replace").startswith("not replaced")
    assert hook.read_bytes() == content


def test_the_shipped_hook_carries_the_marker_setup_looks_for():
    """A reworded header would make every later install read as a foreign hook."""
    assert _SHIPPED_HOOK.read_text(encoding="utf-8").splitlines()[1].startswith("# CLA guard: refuse a push")
