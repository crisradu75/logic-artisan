"""Tests for `check_spec_proof.py`: scenario-free requirements, code fences, purpose notes, console encodings and git-failure errors. One of the files split from `test_check_spec_proof.py`; helpers are in `check_spec_proof_harness.py`."""

from __future__ import annotations
from check_spec_proof_harness import FACTS, FOUR, NEW_REQ, SPEC, _config, _delta_text, _fmt, _git, _marker, _purpose_out, _scn, _spec_text, _with_purpose, _write, csp, repo, run  # noqa: F401
import sys
from pathlib import Path
import pytest


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_git_refused_working_directory_is_an_error_when_no_root_is_given(tmp_path, capsys, monkeypatch):
    root = tmp_path / "broken2"
    _write(root, SPEC, _spec_text(NEW_REQ))
    (root / ".git").mkdir()
    monkeypatch.chdir(root)
    code = csp.main([])
    assert code == 2 and "git refused" in capsys.readouterr().err


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_requirement_with_no_scenario_is_reported_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Bare", "Bare SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert f"PROBLEM empty: {SPEC}: requirement 'Bare' has no '#### Scenario:' heading" in out
    assert "'Old rule'" not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_live_spec_with_only_a_bare_requirement_gets_the_generic_line_and_names_it_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "beta", "Old case"))
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(repo, SPEC, _spec_text(("Bare", "Bare SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert [l for l in out.splitlines() if f"PROBLEM empty: {SPEC}" in l] == [
        f"PROBLEM empty: {SPEC}: a live spec with no scenario parsed",
        f"PROBLEM empty: {SPEC}: requirement 'Bare' has no '#### Scenario:' heading, so none is checked",
    ]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_scenario_free_requirement_is_fine_in_requirement_mode(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Bare", "Bare SHALL.")))
    _write(repo, "tests/test_bare.py", _marker("requirement", "alpha", "Bare"))
    assert run(repo, capsys)[0] == 0


# requirement: spec-proof / A checker reports proof that points at nothing
def test_an_unclosed_code_fence_is_reported_per_file(repo, capsys):
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(("Cut", "SHALL.\n\n```\nnever closed\n\n### Requirement: Hidden\n\nSHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert "PROBLEM fence: openspec/specs/beta/spec.md" in out
    assert "PROBLEM fence: " + SPEC not in out


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_closed_code_fence_is_not_reported(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n```\nx\n```\n\n" + _scn("Old case"))))
    assert "PROBLEM fence" not in run(repo, capsys)[1]


GOOD_PURPOSES = [
    "**Serves:** maintainers.\n\nWhat the plugin promises.",
    "**Serves:** maintainers.\nWhat the plugin promises.",
    "**Serves:** the U.S. team at Acme Inc. and approx. 5 others.\n\nPromises one thing about No. 5 and `a. b` and https://x.io/a.b in a row...  still one.",
]


@pytest.mark.parametrize("purpose", GOOD_PURPOSES)
def test_a_serves_line_and_one_sentence_gets_no_note(repo, capsys, purpose):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0 and notes == []


def test_a_purpose_with_no_serves_line_gets_a_note_and_still_exits_zero(repo, capsys):
    code, notes = _purpose_out(repo, capsys, "What the plugin promises.")
    assert code == 0
    assert notes == [f"NOTE purpose: {SPEC}: Purpose does not open with a '**Serves:** <who or what it serves>' line"]


@pytest.mark.parametrize("purpose", ["TBD", "tbd - created by archiving change x. Update Purpose after archive.", "**TBD**", "**Serves:** TBD\n\nTBD."])
def test_a_tbd_purpose_gets_a_note(repo, capsys, purpose):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0 and notes == [f"NOTE purpose: {SPEC}: Purpose is empty or TBD"]


def test_an_empty_purpose_and_a_missing_purpose_get_a_note(repo, capsys):
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(repo, SPEC, text.replace("## Purpose\n\nSomething.\n", "## Purpose\n"))
    assert f"NOTE purpose: {SPEC}: Purpose is empty or TBD" in run(repo, capsys)[1]
    _write(repo, SPEC, text.replace("## Purpose\n\nSomething.\n\n", ""))
    assert f"NOTE purpose: {SPEC}: has no '## Purpose' section" in run(repo, capsys)[1]


def test_a_lower_case_purpose_heading_is_read(repo, capsys):
    text = _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")))
    _write(repo, SPEC, text.replace("## Purpose\n\nSomething.", "## purpose\n\n**Serves:** maintainers.\n\nOne sentence."))
    assert [l for l in run(repo, capsys)[1].splitlines() if l.startswith("NOTE purpose")] == []


def test_a_two_sentence_purpose_gets_a_note(repo, capsys):
    code, notes = _purpose_out(repo, capsys, "**Serves:** maintainers.\n\nFirst thing. Second thing.")
    assert code == 0
    assert notes == [f"NOTE purpose: {SPEC}: Purpose has 2 sentences after the Serves line, expected one"]


def test_a_serves_line_with_nothing_after_it_gets_a_note(repo, capsys):
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: Purpose has no sentence after the Serves line"]


def test_a_serves_line_holding_two_sentences_gets_a_note(repo, capsys):
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers. Also users.\n\nOne.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: the Serves line holds more than one sentence"]


def test_an_empty_serves_line_gets_the_missing_serves_note(repo, capsys):
    assert "does not open with" in _purpose_out(repo, capsys, "**Serves:**\n\nOne sentence.")[1][0]


def test_a_purpose_in_an_active_delta_or_archive_is_not_noted(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "tests/test_new.py", _marker("requirement", "alpha", "New rule"))
    out = run(repo, capsys)[1]
    _write(repo, "openspec/changes/archive/2026-01-01-c0/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    out = run(repo, capsys)[1]
    assert "NOTE purpose: openspec/changes" not in out


def test_a_purpose_note_is_not_a_problem(repo, capsys):
    _with_purpose(repo, "TBD")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "PROBLEM" not in out and "problems: 0" in out


def _commit_on_base(root: Path, rel: str, text: str) -> None:
    """Add a file to `main`, then bring the feature branch level with it, so the branch does not touch it."""
    _git(root, "checkout", "-q", "main")
    _write(root, rel, text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base2")
    _git(root, "checkout", "-q", "feat")
    _git(root, "merge", "-q", "main")


BETA = "openspec/specs/beta/spec.md"


def _beta_text() -> str:
    return _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))).replace("# alpha", "# beta")


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
def test_an_untouched_spec_with_a_plain_purpose_gets_no_note(repo, capsys):
    _commit_on_base(repo, BETA, _beta_text())
    _with_purpose(repo, "**Serves:** maintainers.\n\nOne sentence.")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "NOTE purpose" not in out
    assert "purpose notes: 1 live spec(s) the branch touches" in out


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
def test_a_spec_edited_on_the_branch_is_noted_and_its_untouched_neighbour_is_not(repo, capsys):
    _commit_on_base(repo, BETA, _beta_text())
    _with_purpose(repo, "What the plugin promises.")
    code, out, _ = run(repo, capsys)
    notes = [l for l in out.splitlines() if l.startswith("NOTE purpose")]
    assert code == 0
    assert notes == [f"NOTE purpose: {SPEC}: Purpose does not open with a '**Serves:** <who or what it serves>' line"]


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
@pytest.mark.parametrize(
    "rel",
    ["openspec/changes/c1/specs/beta/spec.md", "openspec/changes/archive/2026-01-01-c0/specs/beta/spec.md"],
)
def test_a_spec_named_by_a_delta_of_the_branch_is_noted(repo, capsys, rel):
    _commit_on_base(repo, BETA, _beta_text())
    _with_purpose(repo, "**Serves:** maintainers.\n\nOne sentence.")
    _write(repo, rel, _delta_text(modified=[("Old rule", "Old SHALL, edited.\n\n" + _scn("Old case"))]))
    _write(repo, "tests/test_old2.py", _marker("requirement", "beta", "Old rule"))
    out = run(repo, capsys)[1]
    assert f"NOTE purpose: {BETA}: Purpose does not open with" in out
    assert f"NOTE purpose: {SPEC}" not in out


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
def test_every_live_spec_is_noted_when_there_is_no_base_to_compare_with(tmp_path, capsys):
    root = tmp_path / "nogit"
    _write(root, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(root, "openspec/specs/beta/spec.md", _beta_text())
    _write(root, "tests/test_old.py", _marker("requirement", "alpha", "Old rule") + _marker("requirement", "beta", "Old rule"))
    code = csp.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert code == 0
    assert f"NOTE purpose: {SPEC}" in out and f"NOTE purpose: {BETA}" in out
    assert "purpose notes: every live spec, since the touched specs are unknown" in out


@pytest.mark.parametrize(
    "path, name",
    [
        ("openspec/specs/alpha/spec.md", "alpha"),
        ("openspec/changes/c1/specs/beta/spec.md", "beta"),
        ("openspec/changes/archive/2026-01-01-c0/specs/gamma/spec.md", "gamma"),
    ],
)
def test_spec_names_come_from_live_active_and_archived_paths(path, name):
    assert csp._spec_names_in({path, "openspec/changes/c1/tasks.md", "README.md"}) == {name}


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
@pytest.mark.parametrize(
    "purpose",
    [
        "**Serves:** maintainers who release the\nplugin and the repos that install it.\n\nWhat the plugin promises.",
        "**Serves:** maintainers who release the\nplugin and the repos that\ninstall it.\n\nWhat the plugin promises\nin a wrapped line.",
    ],
)
def test_a_hard_wrapped_serves_line_gets_no_note(repo, capsys, purpose):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0 and notes == []


def test_a_wrapped_serves_line_is_still_checked_for_extra_sentences(repo, capsys):
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers\nwho release it. Also users.\n\nOne.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: the Serves line holds more than one sentence"]
    notes = _purpose_out(repo, capsys, "**Serves:** maintainers\nwho release it.\n\nOne. Two.")[1]
    assert notes == [f"NOTE purpose: {SPEC}: Purpose has 2 sentences after the Serves line, expected one"]


# requirement: spec-proof / A checker reports proof that points at nothing
def test_a_live_spec_of_bare_requirements_names_each_one_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, "tests/test_old.py", _marker("scenario", "beta", "Old case"))
    _write(repo, "openspec/specs/beta/spec.md", _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case"))))
    _write(repo, SPEC, _spec_text(("Bare one", "Bare SHALL."), ("Bare two", "Bare SHALL.")))
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert [l for l in out.splitlines() if f"PROBLEM empty: {SPEC}" in l] == [
        f"PROBLEM empty: {SPEC}: a live spec with no scenario parsed",
        f"PROBLEM empty: {SPEC}: requirement 'Bare one' has no '#### Scenario:' heading, so none is checked",
        f"PROBLEM empty: {SPEC}: requirement 'Bare two' has no '#### Scenario:' heading, so none is checked",
    ]


def _stdout_in(monkeypatch, encoding: str):
    import io

    buf = io.BytesIO()
    wrapper = io.TextIOWrapper(buf, encoding=encoding, errors="strict", newline="\n")
    monkeypatch.setattr(sys, "stdout", wrapper)
    return wrapper, buf


def test_non_ascii_output_does_not_crash_a_cp1252_console(repo, monkeypatch):
    heading = "Café ✓ done"
    _write(repo, "tests/test_u.py", _marker("requirement", "alpha", heading))
    wrapper, buf = _stdout_in(monkeypatch, "cp1252")
    code = csp.main(["--root", str(repo), "--base", "main"])
    wrapper.flush()
    text = buf.getvalue().decode("cp1252")
    assert code == 1  # the dangling marker is a PROBLEM; a crash would be an uncaught error
    assert "Café \\u2713 done" in text and "problems: 1" in text


def test_non_ascii_output_is_unchanged_on_a_utf8_console(repo, monkeypatch):
    heading = "Café ✓ done"
    _write(repo, "tests/test_u.py", _marker("requirement", "alpha", heading))
    wrapper, buf = _stdout_in(monkeypatch, "utf-8")
    csp.main(["--root", str(repo), "--base", "main"])
    wrapper.flush()
    assert "Café ✓ done" in buf.getvalue().decode("utf-8")


def _deep_archived_path(root: Path) -> str:
    """An archived delta path that fits the Windows 260-character limit under `root`, while `root` plus
    the 41-character `<sha>:` prefix plus the path does not (what `git show` stats as a file name)."""
    head, tail = "openspec/changes/archive/2026-01-01-", "/specs/alpha/spec.md"
    pad = 235 - len(str(root)) - 1 - len(head) - len(tail)
    if pad < 1:
        pytest.skip("the temp folder path is too long to build the case")
    return head + "p" * pad + tail


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="only Windows' 260-character path limit makes `git show` fail on the long path, so elsewhere this passes with or "
    "without the fix; test_a_path_git_lists_but_cannot_read_is_an_error_not_a_new_file below proves the fix on every platform",
)
def test_a_long_archive_path_in_a_deep_repo_reports_no_false_uncovered(repo, capsys):
    # Unchanged since the base, so no unit is changed. Where git cannot read the base copy by the long
    # path, the file was read as new and each of its units drew a false `uncovered`.
    _commit_on_base(repo, _deep_archived_path(repo), _delta_text(added=[NEW_REQ]))
    code, out, _ = run(repo, capsys)
    assert code == 0 and "PROBLEM" not in out, out
    assert "changed requirements: 0" in out


def test_the_base_copy_is_none_only_for_a_path_absent_at_base(repo):
    base = csp.resolve_base(repo, "main")[0]
    assert "Old rule" in csp._base_text(repo, base, SPEC)
    assert csp._base_text(repo, base, "openspec/specs/zzz/spec.md") is None


def test_a_git_failure_reading_the_base_is_an_error_not_a_new_file(repo, monkeypatch):
    monkeypatch.setattr(csp, "_git", lambda root, *args: (128, "", ""))
    with pytest.raises(csp.CheckerError, match="cannot read"):
        csp._base_text(repo, "0" * 40, SPEC)


def test_a_path_git_lists_but_cannot_read_is_an_error_not_a_new_file(repo, monkeypatch, capsys):
    # The long-path failure on Windows: cat-file fails although the path is in the tree.
    real = csp._git

    def fake(root, *args):
        if args[0] == "cat-file":
            return 128, "", ""
        return real(root, *args)

    monkeypatch.setattr(csp, "_git", fake)
    base = csp.resolve_base(repo, "main")[0]
    with pytest.raises(csp.CheckerError, match="cat-file exit 128, ls-tree exit 0"):
        csp._base_text(repo, base, SPEC)
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL, edited.\n\n" + _scn("Old case"))))
    assert run(repo, capsys)[0] == 2


def test_a_failed_changed_path_list_is_an_error_not_an_empty_list(repo, monkeypatch):
    real = csp._git
    monkeypatch.setattr(csp, "_git", lambda root, *args: (128, "", "") if args[0] == "diff" else real(root, *args))
    base = csp.resolve_base(repo, "main")[0]
    with pytest.raises(csp.CheckerError, match="changed paths are unknown"):
        csp.changed_paths(repo, base)


@pytest.mark.parametrize(
    "text, n",
    [
        ("", 0),
        ("   ", 0),
        ("One sentence.", 1),
        ("No terminator", 1),
        ("One. Two.", 2),
        ("One! Two? Three.", 3),
        # a second sentence may open with a code span, digit, quote, paren or bold
        ("It does x. `check` runs it.", 2),
        ("It does x. 3 more things follow.", 2),
        ('It does x. "Quoted" things follow.', 2),
        ("It does x. (Aside) things follow.", 2),
        ("It does x. **Bold** things follow.", 2),
        ("It does x. \u201cCurly\u201d things follow.", 2),
        ('He said "stop." Then left.', 2),
        # abbreviations are not boundaries
        ("Built for the U.S. market.", 1),
        ("Built for U.S. Customs and e.g. others.", 1),
        ("Owned by Acme Inc. and Beta Ltd. together.", 1),
        ("Costs approx. five euros.", 1),
        ("It waits 5 ms. Then it retries.", 2),
        ("Costs approx. 5 euros.", 1),
        ("See No. 5 for this.", 1),
        ("Dogs, cats, etc. and more.", 1),
        # `No.` that is not before a digit ends a sentence
        ("The answer is no. Next thing.", 2),
        ("The answer is No. Next thing.", 2),
        # urls, code spans and link targets
        ("See https://example.com/a.b/c.html for it.", 1),
        ("See https://example.com/a. Then more.", 2),
        ("See www.example.com for it.", 1),
        ("Run `a. b. c` now.", 1),
        # the pattern that matched any single-backtick pair read this as `` + `a. b` + `` and counted 2
        ("Run ``a. b`` now.", 1),
        ("See [the doc](http://x.io/a. b) now.", 1),
        # a backtick left unpaired must not pair with a later one and hide the break between them
        ("A stray ` mark. Then `code` here.", 2),
        ("Two spans `a. b` and `c. d` stay masked.", 1),
        # ellipses never end a sentence
        ("Wait... and then more.", 1),
        ("Wait\u2026 and then more.", 1),
        ("Wait.... and then more.", 1),
        # a period with no space after is not a boundary; a closing quote or paren is skipped over
        ("Version 1.2 shipped.", 1),
        ("It does x.) Then y.", 2),
        ("It does **x.** Then y.", 2),
    ],
)
def test_count_sentences(text, n):
    assert csp.count_sentences(text) == n


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_lower_case_requirement_heading_cannot_dodge_the_requirement_count(repo, capsys):
    _config(repo, reqs="at most 2 requirements")
    reqs = [("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("B", "SHALL."), ("C", "SHALL.")]
    text = _spec_text(*reqs).replace("### Requirement: B", "### requirement: B").replace("### Requirement: C", "### REQUIREMENT: C")
    _write(repo, SPEC, text)
    _write(repo, "tests/test_bc.py", _marker("requirement", "alpha", "B") + _marker("requirement", "alpha", "C"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "3 requirements, the limit is 2" in fmt


# requirement: spec-proof / A checker reports specs over the repo's format limits
def test_a_lower_case_scenario_heading_cannot_dodge_the_scenario_count(repo, capsys):
    _config(repo)
    four = FOUR[1].replace("#### Scenario:", "#### scenario:")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Four", four)))
    _write(repo, "tests/test_four.py", _marker("requirement", "alpha", "Four"))
    code, fmt = _fmt(repo, capsys)
    assert code == 1 and "'Four' has 4 scenarios" in fmt


def test_a_delta_with_lower_case_requirement_headings_under_no_section_is_reported(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", "# d\n\n## Requirements\n\n### requirement: X\n\nSHALL.\n")
    assert "PROBLEM empty: openspec/changes/c1/specs/alpha/spec.md" in run(repo, capsys)[1]
