"""Tests for `check_spec_proof.py`: the per-requirement, per-spec and per-change size limits and budgets read from the repo's OpenSpec rules. One of the files split from `test_check_spec_proof.py`; helpers are in `check_spec_proof_harness.py`."""

from __future__ import annotations
from check_spec_proof_harness import CONFIG, FOUR, NEW_REQ, SPEC, _REPO, _config, _delta_text, _fmt, _git, _marker, _scn, _spec_text, _write, csp, repo, run  # noqa: F401
from pathlib import Path
import pytest


_BUDGET_CONFIG = (
    "rules:\n  proposal:\n    - \"Budget: at most {reqs} requirements across all its specs and at most {words} words in total.\"\n"
    "  specs:\n    - \"One sentence of 500 characters or fewer, with at most 3 scenarios.\"\n"
)


def _budget_problems(root: Path, capsys) -> tuple[int, str]:
    code, out, _ = run(root, capsys)
    return code, "\n".join(line for line in out.splitlines() if line.startswith("PROBLEM budget"))


def _change(root: Path, name: str, n_reqs: int, filler_words: int = 0) -> None:
    adds = [(f"R{i}", "SHALL.\n\n" + _scn(f"S{i}")) for i in range(n_reqs)]
    _write(root, f"openspec/changes/{name}/specs/beta/spec.md", _delta_text(added=adds))
    _write(root, f"openspec/changes/{name}/tasks.md", "manual: beta / R0: ok\n" + "\n".join(f"manual: beta / R{i}: ok" for i in range(n_reqs)) + "\n")
    if filler_words:
        _write(root, f"openspec/changes/{name}/proposal.md", "word " * filler_words)


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_requirement_with_too_many_scenarios_is_reported(repo, capsys):
    _config(repo)
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), FOUR))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "alpha/spec.md" in fmt and "'Four' has 4 scenarios, the limit is 3" in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_repo_with_different_limits_is_held_to_its_own(repo, capsys):
    _config(repo, scn="at most 5 scenarios")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), FOUR))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "scenarios 5" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_long_statement_is_reported_and_scenario_text_does_not_count(repo, capsys):
    _config(repo, chars="80 characters or fewer")
    long_stmt = "word " * 30
    ok = ("Fine", "Short SHALL.\n\n" + _scn("A", then="x " * 100))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Long", long_stmt + "\n\n" + _scn("B")), ok))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Long") + _marker("requirement", "alpha", "Fine"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "'Long' states 149 characters" in fmt and "'Fine'" not in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_spec_with_too_many_requirements_is_reported(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Two", "B."), ("Three", "C.")))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Two") + _marker("requirement", "alpha", "Three"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "3 requirements, the limit is 2" in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_delta_is_held_to_the_requirement_limits_but_an_archived_delta_is_not(repo, capsys):
    _config(repo)
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[FOUR]))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[FOUR]))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: Four: ok\n")
    code, fmt = _fmt(repo, capsys)
    assert "openspec/changes/c1/specs/beta/spec.md" in fmt and "archive" not in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_limit_the_config_does_not_state_is_not_enforced_and_is_named(repo, capsys):
    _config(repo, scn="a modest number of scenarios")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Long", "word " * 200 + "\n\n" + _scn("B"))))
    _write(repo, "tests/test_long.py", _marker("requirement", "alpha", "Long"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'Long' states" in out
    assert "not enforced, not found: scenarios" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_config_with_no_per_spec_cap_names_none_as_missing(repo, capsys):
    # The per-spec requirement cap is retired: a config without it is complete, not short of a limit.
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="6,000"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "not enforced" not in out
    assert csp.read_format_limits(repo) == ({"chars": 500, "scenarios": 3}, [])


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_the_budget_sentence_is_not_read_as_a_per_spec_cap(repo):
    # Under `specs:` itself, where the per-spec reader looks, the budget still is not a per-spec cap.
    _write(repo, CONFIG, "rules:\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios, at most 1 requirements across all its specs.\"\n")
    assert csp.read_format_limits(repo) == ({"chars": 500, "scenarios": 3}, [])
    assert csp.read_change_budget(repo) == ({"requirements": 1}, {})


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_no_config_means_no_limits_and_the_output_says_so(repo, capsys):
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "not enforced, not found: chars, scenarios, requirements" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_limits_come_from_the_specs_rules_only(repo):
    # The fixture's proposal and tasks groups use the same words with other numbers.
    _config(repo)
    limits, missing = csp.read_format_limits(repo)
    assert limits == {"chars": 500, "scenarios": 3, "requirements": 8} and not missing


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_this_repos_config_states_its_limits_and_its_specs_meet_them():
    limits, missing = csp.read_format_limits(_REPO)
    assert set(limits) == {"chars", "scenarios"} and not missing
    files = csp._spec_files(_REPO, "requirement")
    assert csp.check_format(files, limits) == []


# requirement: spec-proof / A checker reports proof that points at nothing
def test_prose_that_starts_like_a_marker_is_not_one(repo, capsys):
    prose = "# scenario: empty input returns []\n// requirement: must be positive\n * scenario: user not logged in\n"
    _write(repo, "tests/test_prose.py", prose + "# requirement: <spec> / <heading>\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports proof that points at nothing
@pytest.mark.parametrize(
    "line",
    ["<!-- requirement: Alpha / Old rule -->", "# Requirement: alpha / Old rule", "# requirement:alpha/Old rule", "<!-- requirement: alpha/Rejects <empty> input -->"],
)
def test_near_miss_markers_including_html_comments_are_reported(repo, capsys, line):
    _write(repo, "web/page.html", line + "\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "looks like a marker" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_utf16_test_file_is_scanned_not_skipped(repo, capsys):
    (repo / "tests" / "t.ps1").write_bytes("# requirement: alpha / No such rule\r\n".encode("utf-16"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM dangling: tests/t.ps1" in out and "skipped" not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_repo_git_refuses_is_an_error_not_a_non_repo(tmp_path, capsys):
    root = tmp_path / "broken"
    _write(root, SPEC, _spec_text(NEW_REQ))
    _write(root, "tests/t.py", "x = 1")
    (root / ".git").mkdir()  # git cannot read this, as with a dubious-ownership refusal
    code = csp.main(["--root", str(root)])
    assert code == 2 and "git refused" in capsys.readouterr().err


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_delta_with_requirements_under_no_delta_heading_is_reported(repo, capsys):
    text = "# Spec Delta\n\n## Requirements\n\n### Requirement: Lost\n\nSHALL.\n"
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", text)
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM empty: openspec/changes/c1/specs/beta/spec.md" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_removed_only_delta_is_not_empty(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", "## REMOVED Requirements\n\n### Requirement: Gone\n\n**Migration**: x\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_live_spec_with_no_unit_is_reported_even_when_others_parse(repo, capsys):
    _write(repo, "openspec/specs/beta/spec.md", "# beta\n\n## Notes\n\n### Requirement: Hidden\n\nSHALL.\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM empty: openspec/specs/beta/spec.md" in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_archived_deltas_alone_do_not_satisfy_the_corpus_check(tmp_path, capsys):
    root = tmp_path / "arch"
    _write(root, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(root, "tests/t.py", "x = 1")
    code = csp.main(["--root", str(root)])
    assert code == 2 and "live spec or active delta" in capsys.readouterr().err


# requirement: spec-proof / A checker reports requirements with no proof
def test_a_fetched_origin_with_no_local_commit_turns_the_rule_off(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    _git(src, "init", "-q", "-b", "main")
    _git(src, "config", "user.email", "t@example.com")
    _git(src, "config", "user.name", "t")
    _git(src, "config", "commit.gpgsign", "false")
    _write(src, "a.txt", "a")
    _git(src, "add", "-A")
    _git(src, "commit", "-q", "-m", "a")
    root = tmp_path / "unborn"
    root.mkdir()
    _git(root, "init", "-q", "-b", "work")
    _git(root, "remote", "add", "origin", str(src))
    _git(root, "fetch", "-q", "origin")
    _write(root, SPEC, _spec_text(NEW_REQ))
    _write(root, "tests/t.py", "x = 1")
    code = csp.main(["--root", str(root)])
    assert code == 0 and "no commit on HEAD yet" in capsys.readouterr().out


def test_a_crash_prints_its_traceback(repo, capsys, monkeypatch):
    monkeypatch.setattr(csp, "check", lambda *a, **k: 1 / 0)
    code, _, err = run(repo, capsys)
    assert code == 2 and "Traceback" in err and "ZeroDivisionError" in err


def _raw_config(root: Path, text: str) -> None:
    _write(root, CONFIG, text)


_RULE = "Each requirement is one sentence of 500 characters or fewer with at most 3 scenarios, and a spec holds at most 8 requirements."


# requirement: spec-proof / A checker reports specs over the repo's format limits
@pytest.mark.parametrize(
    "text",
    [
        f"rules:\n  specs:\n  - \"{_RULE}\"\n",  # list items at the key's own indent
        f"rules:\n    specs:\n      - \"{_RULE}\"\n",  # four-space indent
        f"rules:\n  specs: |\n    {_RULE}\n",  # block scalar
        f"rules:\n  specs:  # format\n    - \"{_RULE}\"\n",
        f"other:\n  specs:\n    - x\nrules:\n  specs:\n    - \"{_RULE}\"\n",  # an earlier `specs:` under another key
        f"rules:\n  specs:\n    - \"At most 3 scenarios, 500 characters or less, no more than 8 requirements.\"\n",
        f"rules:\r\n  specs:\r\n    - \"{_RULE}\"\r\n",
    ],
)
def test_the_limits_are_read_from_any_valid_layout_of_rules_specs(repo, text):
    _raw_config(repo, text)
    assert csp.read_format_limits(repo) == ({"chars": 500, "scenarios": 3, "requirements": 8}, [])


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_yml_config_is_read_for_the_change_budget_too(repo):
    # The budget reader has its own config lookup; a repo with only config.yml must not read as
    # "no budget stated, none enforced".
    _write(repo, "openspec/config.yml",
           "rules:\n  proposal:\n    - \"at most 7 requirements across all its specs and at most 900 words in total.\"\n")
    assert csp.read_change_budget(repo) == ({"requirements": 7, "words": 900}, {})


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_yml_config_is_read_too(repo):
    _write(repo, "openspec/config.yml", f"rules:\n  specs:\n    - \"{_RULE}\"\n")
    assert csp.read_format_limits(repo)[0]["scenarios"] == 3


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_rules_without_a_specs_group_state_no_limits(repo):
    _raw_config(repo, "rules:\n  tasks:\n    - at most 3 scenarios\n")
    assert csp.read_format_limits(repo) == ({}, ["chars", "scenarios", "requirements"])


# requirement: spec-proof / A checker reports specs over the repo's format limits
@pytest.mark.parametrize("sentence", ["Keep it plain.", "Each spec holds a modest number of requirements."])
def test_a_specs_group_that_states_no_limit_is_an_error(repo, capsys, sentence):
    _raw_config(repo, f"rules:\n  specs:\n    - \"{sentence}\"\n")
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2 and "states none of the format limits" in capsys.readouterr().err


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_limit_given_in_words_the_reader_does_not_know_is_an_error(repo, capsys):
    _raw_config(repo, "rules:\n  specs:\n    - \"500 characters or fewer, at most three scenarios, at most 8 requirements.\"\n")
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2 and "scenarios in wording" in capsys.readouterr().err


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_delta_is_counted_with_the_live_spec_it_will_join(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Second", "B.")))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Second"))
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "tests/test_n.py", _marker("requirement", "alpha", "New rule"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "openspec/changes/c1/specs/alpha/spec.md: 3 requirements" in fmt
    removal = "\n## REMOVED Requirements\n\n### Requirement: Second\n\n**Migration**: x\n"
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]) + removal)
    assert _fmt(repo, capsys)[1] == ""
    # A requirement the delta only MODIFIES does not grow the spec.
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(modified=[("Second", "B, changed.")]))
    assert _fmt(repo, capsys)[1] == ""


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_fence_in_a_statement_does_not_end_it_and_a_subsection_does(repo, capsys):
    _config(repo, chars="60 characters or fewer")
    fenced = "word " * 8 + "\n\n```\n#### Scenario: not one\n```\n\n" + "more " * 10 + "\n\n" + _scn("Real")
    notes = "short.\n\n#### Notes\n\n" + "long " * 40 + "\n\n" + _scn("Real")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Fenced", fenced), ("Notes", notes)))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Fenced") + _marker("requirement", "alpha", "Notes"))
    code, fmt = _fmt(repo, capsys)
    assert "'Fenced' states" in fmt and "'Notes'" not in fmt


# requirement: spec-proof / A checker reports proof that points at nothing
def test_an_oversize_file_is_a_problem_not_a_quiet_skip(repo, capsys, monkeypatch):
    monkeypatch.setattr(csp, "_MAX_BYTES", 100)
    _write(repo, "tests/big.py", "# requirement: alpha / No such rule\n" + "x = 1\n" * 20)
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM unchecked: tests/big.py" in out


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_statement_exactly_at_the_limit_passes_and_one_over_is_reported(repo, capsys):
    _config(repo, chars="80 characters or fewer")
    at_limit = ("At limit", "a" * 80 + "\n\n" + _scn("A"))
    over = ("Over", "a" * 81 + "\n\n" + _scn("B"))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), at_limit, over))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "At limit") + _marker("requirement", "alpha", "Over"))
    code, fmt = _fmt(repo, capsys)
    assert "'Over' states 81" in fmt and "'At limit'" not in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_spec_with_exactly_the_allowed_requirements_passes(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Second", "B.")))
    _write(repo, "tests/test_m.py", _marker("requirement", "alpha", "Second"))
    assert _fmt(repo, capsys) == (0, "")


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_exactly_the_allowed_scenarios_pass(repo, capsys):
    _config(repo, scn="at most 4 scenarios")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), FOUR))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    assert _fmt(repo, capsys) == (0, "")


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_change_over_the_requirement_budget_is_reported_across_its_specs(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=3, words="6,000"))
    _change(repo, "c1", 2)
    _write(repo, "openspec/changes/c1/specs/gamma/spec.md", _delta_text(added=[("G1", "SHALL.\n\n" + _scn("G")), ("G2", "SHALL.\n\n" + _scn("H"))]))
    _write(repo, "openspec/changes/c1/tasks.md", "".join(f"manual: {s} / {h}: ok\n" for s, h in [("beta", "R0"), ("beta", "R1"), ("gamma", "G1"), ("gamma", "G2")]))
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and "openspec/changes/c1: 4 requirements, the budget is 3" in problems


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_change_over_the_word_budget_is_reported_with_the_total_over_every_md_file(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="1,000"))
    _change(repo, "c1", 1, filler_words=990)
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and "openspec/changes/c1:" in problems and "words, the budget is 1000" in problems
    # The same change under the budget passes: the words come from the folder, not one file.
    _change(repo, "c1", 1, filler_words=100)
    assert _budget_problems(repo, capsys)[1] == ""


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_change_exactly_at_the_budget_passes_and_one_over_is_reported(repo, capsys):
    _change(repo, "c1", 2)
    reqs, words = csp.change_totals(repo / "openspec" / "changes" / "c1")
    assert reqs == 2
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=reqs, words=f"{words:,}"))
    assert _budget_problems(repo, capsys) == (0, "")
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=reqs - 1, words=f"{words - 1:,}"))
    problems = _budget_problems(repo, capsys)[1]
    assert f"{reqs} requirements, the budget is {reqs - 1}" in problems and f"{words} words, the budget is {words - 1}" in problems


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_an_archived_change_is_not_held_to_the_budget(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=1, words="10"))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md", _delta_text(added=[FOUR]))
    _write(repo, "openspec/changes/archive/2026-01-01-c0/proposal.md", "word " * 500)
    assert _budget_problems(repo, capsys)[1] == ""


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_config_with_no_budget_enforces_none_and_says_so(repo, capsys):
    _config(repo)
    _change(repo, "c1", 2, filler_words=50_000)
    code, out, _ = run(repo, capsys)
    assert "PROBLEM budget" not in out
    assert "change budget (from openspec/config.yaml): none, not enforced" in out


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_the_run_prints_each_active_changes_totals(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="6,000"))
    _change(repo, "c1", 2)
    out = run(repo, capsys)[1]
    assert "change budget (from openspec/config.yaml): requirements 25, words 6000" in out
    assert "change c1: 2 requirements," in out


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_this_repos_config_states_a_budget_and_its_active_changes_meet_it():
    budget, override = csp.read_change_budget(_REPO)
    assert set(budget) == {"requirements", "words"} and set(override) == {"requirements", "words"}
    assert csp.check_change_budget(_REPO, budget, override)[0] == []


_OVERRIDE_CONFIG = (
    "rules:\n  proposal:\n"
    "    - \"Keep the whole change within its budget: at most 2 requirements across all its specs and at most 100 words in total.\"\n"
    "    - \"A change whose proposal.md carries the line `Budget: protected` is held to this budget instead: at most 4 requirements across all its specs and at most 100,000 words in total.\"\n"
    "  specs:\n    - \"One sentence of 500 characters or fewer, with at most 3 scenarios.\"\n"
)


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_protected_line_holds_that_change_to_the_protected_budget_only(repo, capsys):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "plain", 3)
    _change(repo, "raised", 3)
    _write(repo, "openspec/changes/raised/proposal.md", "Why.\n\nBudget: protected\n")
    code, problems = _budget_problems(repo, capsys)
    assert "changes/plain: 3 requirements, the budget is 2" in problems
    assert "changes/raised" not in problems
    assert "protected override: requirements 4, words 100000" in run(repo, capsys)[1]


# requirement: spec-proof / A change can opt in to the protected budget
def test_the_protected_budget_is_a_ceiling_a_change_can_still_exceed(repo, capsys):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "raised", 5)
    _write(repo, "openspec/changes/raised/proposal.md", "Budget: protected\n")
    assert "changes/raised: 5 requirements, the budget is 4" in _budget_problems(repo, capsys)[1]


# requirement: spec-proof / A change can opt in to the protected budget
@pytest.mark.parametrize("value", ["lean", "Protected", "none", ""])
def test_a_budget_line_with_another_value_is_a_problem(repo, capsys, value):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "c1", 1)
    _write(repo, "openspec/changes/c1/proposal.md", f"Budget: {value}\n")
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and f"'Budget: {value}' is not a budget" in problems


# requirement: spec-proof / A change can opt in to the protected budget
def test_budget_protected_with_no_override_sentence_is_a_problem(repo, capsys):
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=25, words="6,000"))
    _change(repo, "c1", 1)
    _write(repo, "openspec/changes/c1/proposal.md", "Budget: protected\n")
    code, problems = _budget_problems(repo, capsys)
    assert code == 1 and "states no protected budget sentence" in problems


# requirement: spec-proof / A change can opt in to the protected budget
@pytest.mark.parametrize(
    "sentence",
    [
        "at most twenty-five requirements across all its specs and at most 6,000 words in total",
        "at most 25 requirements across all its specs and at most 6 000 words in total",
        "at most 25 requirements across all its specs and at most 6.000 words in total",
        "25 requirements across all its specs and at most 6,000 words in total",
    ],
)
def test_a_budget_in_wording_the_reader_does_not_know_is_an_error(repo, capsys, sentence):
    _write(repo, CONFIG, f"rules:\n  proposal:\n    - \"Keep it within budget: {sentence}.\"\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n")
    with pytest.raises(csp.CheckerError, match="does not read"):
        csp.read_change_budget(repo)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


# requirement: spec-proof / A change can opt in to the protected budget
def test_the_override_sentence_alone_does_not_state_the_repo_budget(repo):
    only = "\n".join(line for line in _OVERRIDE_CONFIG.splitlines() if "within its budget" not in line) + "\n"
    _write(repo, CONFIG, only)
    assert csp.read_change_budget(repo) == ({}, {"requirements": 4, "words": 100000})


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_protected_line_inside_a_code_fence_selects_nothing(repo, capsys):
    _write(repo, CONFIG, _OVERRIDE_CONFIG)
    _change(repo, "c1", 3)
    fence = "`" * 3
    _write(repo, "openspec/changes/c1/proposal.md", f"Why.\n\n{fence}text\nBudget: protected\n{fence}\n")
    assert "changes/c1: 3 requirements, the budget is 2" in _budget_problems(repo, capsys)[1]


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_a_byte_order_mark_adds_no_word_and_hides_no_requirement(repo):
    d = repo / "openspec" / "changes" / "c1"
    _write(repo, "openspec/changes/c1/proposal.md", "\ufeff\nword word\n")
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", "\ufeff### Requirement: R0\n")
    reqs, words = csp.change_totals(d)
    assert (reqs, words) == (1, 5)  # "word word" plus "###", "Requirement:", "R0"


# requirement: spec-proof / A checker reports a change over its whole-change budget
def test_every_active_change_is_held_to_the_budget_whatever_the_base_or_tests_filter(repo, capsys):
    # The budget is a property of the change in the tree: a branch that does not touch the change,
    # and a --tests glob that matches only the old test, still report it.
    _write(repo, CONFIG, _BUDGET_CONFIG.format(reqs=1, words="6,000"))
    _change(repo, "c1", 2)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "c1")
    code, out, _ = run(repo, capsys, "--base", "HEAD", "--tests", "tests/test_old.py")
    assert code == 1 and "PROBLEM budget: openspec/changes/c1: 2 requirements, the budget is 1" in out


_WRAPPED_OVERRIDE = (
    "    - \"A change whose proposal.md carries the line `Budget: protected` is held to this budget instead:\n"
    "      at most 25 requirements across all its specs and at most 6,000 words in total.\"\n"
)


_REPO_SENTENCE = "    - \"Repo budget: at most 12 requirements across all its specs and at most 3,000 words in total.\"\n"


_TAIL = "  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n"


# requirement: spec-proof / A change can opt in to the protected budget
@pytest.mark.parametrize("override_first", [True, False])
def test_an_override_sentence_wrapped_onto_a_second_line_stays_the_override(repo, override_first):
    body = _WRAPPED_OVERRIDE + _REPO_SENTENCE if override_first else _REPO_SENTENCE + _WRAPPED_OVERRIDE
    _write(repo, CONFIG, "rules:\n  proposal:\n" + body + _TAIL)
    assert csp.read_change_budget(repo) == (
        {"requirements": 12, "words": 3000},
        {"requirements": 25, "words": 6000},
    )


# requirement: spec-proof / A change can opt in to the protected budget
def test_two_budget_phrases_for_one_budget_are_an_error(repo):
    twice = "    - \"Also: at most 20 requirements across all its specs.\"\n"
    _write(repo, CONFIG, "rules:\n  proposal:\n" + _REPO_SENTENCE + twice + _TAIL)
    with pytest.raises(csp.CheckerError, match="more than once"):
        csp.read_change_budget(repo)
    _write(repo, CONFIG, "rules:\n  proposal:\n" + _WRAPPED_OVERRIDE + _WRAPPED_OVERRIDE.replace("25", "30") + _TAIL)
    with pytest.raises(csp.CheckerError, match="more than once"):
        csp.read_change_budget(repo)


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_missing_one_number_names_it_as_not_enforced(repo, capsys):
    _write(repo, CONFIG, "rules:\n  proposal:\n    - \"At most 3 requirements across all its specs.\"\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n")
    _change(repo, "c1", 2, filler_words=500)
    code, out, _ = run(repo, capsys)
    assert "requirements 3; not enforced, not found: words" in out and "PROBLEM budget" not in out


# requirement: spec-proof / A change can opt in to the protected budget
def test_a_budget_outside_the_rules_block_is_not_read(repo):
    _write(
        repo, CONFIG,
        "context: |\n  Older guide said up to 2 requirements across all specs.\n  and at most 2 requirements across all its specs, at most 9 words in total.\n"
        "rules:\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n",
    )
    assert csp.read_change_budget(repo) == ({}, {})
    # Nor is one after the block, under the next top-level key.
    _write(repo, CONFIG, "rules:\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\ncontext: |\n  at most 2 requirements across all its specs and at most 9 words in total.\n")
    assert csp.read_change_budget(repo) == ({}, {})
    # A commented-out line inside rules: is not read either.
    _write(repo, CONFIG, "rules:\n  proposal:\n    # - at most 2 requirements across all its specs and at most 9 words in total\n  specs:\n    - \"500 characters or fewer, at most 3 scenarios.\"\n")
    assert csp.read_change_budget(repo) == ({}, {})
