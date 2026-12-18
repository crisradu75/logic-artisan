"""Tests for `check_spec_proof.py`: spec-named manual lines, three-part scenario markers, report-writing failures and fence and heading edge cases. One of the files split from `test_check_spec_proof.py`; helpers are in `check_spec_proof_harness.py`."""

from __future__ import annotations
from check_spec_proof_harness import FACTS, NEW_REQ, SPEC, _delta_text, _marker, _problems, _purpose_out, _scenario_repo, _scn, _spec_text, _write, csp, repo, run  # noqa: F401
import shutil
import subprocess
import sys
from pathlib import Path
import pytest


# ---- the `manual: <spec> / <heading>` line, and the older heading-only form ----


def _two_specs_share_a_heading(root: Path) -> None:
    """Change c1 adds `New rule` to both alpha and beta, so one heading is changed in two specs."""
    _write(root, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(added=[NEW_REQ]))
    _write(root, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))


# requirement: spec-proof / A manual line names its spec, and the older form still counts
# requirement: spec-proof / A checker reports requirements with no proof
def test_a_manual_line_naming_a_spec_covers_that_spec_only(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: alpha / New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert len(_problems(out)) == 1 and "PROBLEM uncovered" in out and "beta / New rule" in out
    assert "alpha / New rule" not in out
    # the suggestion in the message is the new form, with the spec named
    assert "no 'manual: beta / New rule: <reason>' line" in out
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: alpha / New rule: a\n- [x] 1.2 manual: beta / New rule: b\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "NOTE manual" not in out and "manual lines: 2" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_the_older_heading_only_line_still_covers_every_spec_of_its_change_and_draws_a_note(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert _problems(out) == []
    notes = [l for l in out.splitlines() if l.startswith("NOTE manual")]
    assert notes == [
        "NOTE manual: openspec/changes/c1/tasks.md: 'manual: New rule: ...' names only the heading, so it covers 'New rule' in every "
        "spec of the change; write 'manual: <spec> / New rule: ...' to cover one spec (specs holding it: alpha, beta)"
    ]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_spec_named_line_for_a_heading_holding_a_colon_matches_the_longest_heading(repo, capsys):
    # "Resume" is a prefix of the other heading, so only the longest match names the right requirement.
    heading = "Resume: partly done"
    _write(
        repo,
        SPEC,
        _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Resume", "Short."), (heading, "SHALL.\n\n" + _scn("c"))),
    )
    _write(repo, "tests/test_short.py", _marker("requirement", "alpha", "Resume"))
    _write(repo, "openspec/changes/c1/tasks.md", f"- [x] 1.1 manual: alpha / {heading}: a reason\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "NOTE manual" not in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_the_note_names_the_one_spec_that_holds_the_heading(repo, capsys):
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: New rule: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "write 'manual: beta / New rule: ...' to cover one spec" in out and "specs holding it" not in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_an_older_line_in_an_archived_change_draws_no_note_since_an_archive_is_not_edited(repo, capsys):
    _write(repo, "openspec/changes/archive/2026-01-01-c0/tasks.md", "manual: Old rule: long ago\n")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "NOTE manual" not in out and "manual lines: 1" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
@pytest.mark.parametrize(
    "line", ["manual: gamma / New rule: x", "manual: alpha / No such rule: x", "manual: beta / Old rule: x"]
)
def test_a_line_naming_a_spec_or_heading_that_is_not_there_is_dangling(repo, capsys, line):
    # beta holds New rule, not Old rule; gamma is no spec; alpha holds no `No such rule`.
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[NEW_REQ]))
    _write(repo, "openspec/changes/c1/tasks.md", f"- [x] 1.1 {line}\n- [x] 1.2 manual: beta / New rule: fine\n")
    code, out, _ = run(repo, capsys)
    assert code == 1
    assert _problems(out) == [f"PROBLEM dangling: openspec/changes/c1/tasks.md: '{line}' names no requirement heading"]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_prompt_half_line_and_a_waiting_line_read_the_new_form_too(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: the skill step (prompt half)\nwaiting: beta / New rule: later change\n")
    code, out, _ = run(repo, capsys)
    assert code == 1
    problems = _problems(out)
    assert len(problems) == 1 and problems[0].startswith("PROBLEM prompt-half: openspec/changes/c1/specs/alpha/spec.md: alpha / New rule: ")
    assert "waiting lines: 1 (covering a changed requirement: 1)" in out
    _write(repo, "tests/test_new.py", _marker("requirement", "alpha", "New rule"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_manual_line_for_one_spec_does_not_make_another_spec_waiting_line_stale(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nwaiting: beta / New rule: later\n")
    code, out, _ = run(repo, capsys)
    assert code == 0 and "already proven" not in out, out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nwaiting: alpha / New rule: later\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM waiting" in out and "'New rule' is already proven" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_an_older_waiting_line_stays_while_one_spec_named_manual_line_leaves_a_spec_unproven(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nwaiting: New rule: later\n")
    code, out, _ = run(repo, capsys)
    # beta's New rule is still unproven, so the older waiting line (which stands for it) is not stale
    assert "already proven" not in out and "PROBLEM uncovered" not in out, out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\nmanual: beta / New rule: b\nwaiting: New rule: later\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and "PROBLEM waiting" in out and "'New rule' is already proven" in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_the_note_lists_only_the_specs_the_change_touches(repo, capsys):
    # alpha holds `Old rule` live and the change adds it to beta: the change's note names beta alone
    _write(repo, "openspec/changes/c1/specs/beta/spec.md", _delta_text(added=[("Old rule", "SHALL.\n\n" + _scn("c"))]))
    _write(repo, "openspec/changes/c1/tasks.md", "- [x] 1.1 manual: Old rule: by hand\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "write 'manual: beta / Old rule: ...' to cover one spec" in out and "specs holding it" not in out


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_repo_wide_coverage_counts_a_spec_named_line_for_its_spec_only(repo, capsys):
    _two_specs_share_a_heading(repo)
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New rule: a\n")
    out = run(repo, capsys)[1]
    assert "repo-wide coverage (information only): 2/3" in out
    _write(repo, "openspec/changes/c1/tasks.md", "manual: New rule: a\n")
    assert "repo-wide coverage (information only): 3/3" in run(repo, capsys)[1]


# requirement: spec-proof / A manual line names its spec, and the older form still counts
def test_a_scenario_heading_takes_the_new_form_in_scenario_mode(repo, capsys):
    _write(repo, FACTS, "- Test proof granularity: scenario\n")
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case"))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: beta / New case: wrong spec\n")
    code, out, _ = run(repo, capsys)
    assert code == 1 and any("PROBLEM dangling" in p for p in _problems(out))
    _write(repo, "openspec/changes/c1/tasks.md", "manual: alpha / New case: needs a live run\n")
    code, out, _ = run(repo, capsys)
    assert code == 0, out


TWO_REQS = (
    ("Old rule", "Old SHALL.\n\n" + _scn("Old case")),
    ("New rule", "New SHALL.\n\n" + _scn("New case")),
)


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_scenario_marker_proves_its_scenario(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    assert "repo-wide coverage (information only): 2/2" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_under_the_wrong_requirement_says_so(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "New rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "wrong requirement: scenario 'Old case' sits under 'Old rule', not under requirement 'New rule'" in dangling[0]
    assert "names no scenario" not in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_with_an_unknown_requirement_says_so(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Gone rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "unknown requirement: spec 'alpha' has no requirement 'Gone rule'" in dangling[0]
    assert "names no scenario" not in dangling[0]
    assert "repo-wide coverage (information only): 1/2" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_naming_no_scenario_keeps_the_plain_message(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old rule / No such case") + _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "'scenario: alpha / Old rule / No such case' names no scenario in any live spec or active delta" in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_names_no_spec_that_does_not_exist(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "beta", "Old rule / Old case") + _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'scenario: beta / Old rule / Old case' names no scenario" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_that_two_readings_both_prove_is_ambiguous(repo, capsys):
    """Issue #431: `A / B / C` reads as scenario `B / C` under `A` and as scenario `C` under `A / B`. Both are
    real here, so the first split used to win silently, and the marker could prove another scenario than meant."""
    reqs = (
        ("A", "SHALL.\n\n" + _scn("B / C")),
        ("A / B", "SHALL.\n\n" + _scn("C")),
    )
    _scenario_repo(repo, *reqs)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "A / B / C") + _marker("scenario", "alpha", "C"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "ambiguous: it reads as scenario 'B / C' under requirement 'A'; scenario 'C' under requirement 'A / B'" in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_with_one_valid_reading_still_proves_it(repo, capsys):
    # Both splits name a real scenario, but only one names the requirement it sits under: `C` sits under `Z`,
    # not under `A / B`. One reading proves, so the marker is not ambiguous and proves `B / C`.
    reqs = (
        ("A", "SHALL.\n\n" + _scn("B / C")),
        ("A / B", "SHALL.\n\n" + _scn("D")),
        ("Z", "SHALL.\n\n" + _scn("C")),
    )
    _scenario_repo(repo, *reqs)
    markers = _marker("scenario", "alpha", "A / B / C") + _marker("scenario", "alpha", "D") + _marker("scenario", "alpha", "Z / C")
    _write(repo, "tests/test_old.py", markers)
    code, out, _ = run(repo, capsys)
    assert code == 0, out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_marker_that_is_a_whole_heading_and_a_valid_split_is_ambiguous(repo, capsys):
    # `A / B / C` is a scenario heading of its own, and `C` sits under requirement `A / B`: both readings hold.
    reqs = (
        ("X", "SHALL.\n\n" + _scn("A / B / C")),
        ("A / B", "SHALL.\n\n" + _scn("C")),
    )
    _scenario_repo(repo, *reqs)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "A / B / C") + _marker("scenario", "alpha", "C"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "ambiguous: it reads as scenario 'A / B / C'; scenario 'C' under requirement 'A / B'" in dangling[0]


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_slashes_inside_headings_do_not_confuse_either_form(repo, capsys):
    reqs = (
        ("Input / output", "SHALL.\n\n" + _scn("Read / write works") + "\n\n" + _scn("Plain")),
        ("Other", "SHALL.\n\n" + _scn("Third")),
    )
    _scenario_repo(repo, *reqs)
    # two-part with a slash in the scenario heading; three-part with a slash in the requirement and in the scenario
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Read / write works") + _marker("scenario", "alpha", "Input / output / Plain") + _marker("scenario", "alpha", "Other / Third"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Input / output / Read / write works") + _marker("scenario", "alpha", "Input / output / Plain") + _marker("scenario", "alpha", "Third"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out
    # a three-part marker whose scenario holds the slash, filed under the wrong requirement, is still named
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Other / Read / write works") + _marker("scenario", "alpha", "Input / output / Plain") + _marker("scenario", "alpha", "Third"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "wrong requirement: scenario 'Read / write works' sits under 'Input / output', not under requirement 'Other'" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_marker_that_fits_both_forms_proves_neither(repo, capsys):
    # "Other / Third" is a whole scenario heading under "Input", and also "requirement Other, scenario Third".
    # Issue #431: both readings hold, so the marker is ambiguous and proves neither. (Until #456 the two-part
    # reading won silently.)
    _scenario_repo(repo, ("Input", "SHALL.\n\n" + _scn("Other / Third")), ("Other", "SHALL.\n\n" + _scn("Third", then="differently")))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Other / Third"))
    code, out, _ = run(repo, capsys)
    dangling = [p for p in _problems(out) if "PROBLEM dangling" in p]
    assert code == 1 and len(dangling) == 1, out
    assert "ambiguous: it reads as scenario 'Other / Third'; scenario 'Third' under requirement 'Other'" in dangling[0]
    uncovered = [p for p in _problems(out) if "uncovered" in p]
    assert len(uncovered) == 1 and "alpha / Third:" in uncovered[0], out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_three_part_marker_reads_a_scenario_moved_by_an_active_delta(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    # the delta MODIFIES "New rule" and puts "Old case" under it as well, so both requirements hold that scenario
    _write(repo, "openspec/changes/c1/specs/alpha/spec.md", _delta_text(modified=[("New rule", "New SHALL.\n\n" + _scn("New case") + "\n\n" + _scn("Old case"))]))
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "New rule / Old case") + _marker("scenario", "alpha", "Old rule / Old case") + _marker("scenario", "alpha", "New case"))
    code, out, _ = run(repo, capsys)
    assert not [p for p in _problems(out) if "dangling" in p], out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_requirement_repo_gets_no_three_part_form_for_either_marker(repo, capsys):
    # requirement granularity (the fixture default): a scenario marker is the wrong kind, in either form
    _write(repo, "tests/test_old2.py", _marker("scenario", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'scenario: alpha / Old rule / Old case' is a scenario marker; this repo proves per requirement" in out
    # and a requirement marker keeps everything after the spec as its heading: no split into parts
    _write(repo, "tests/test_old2.py", _marker("requirement", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'requirement: alpha / Old rule / Old case' names no requirement in any live spec or active delta" in out


# requirement: spec-proof / A repo chooses proof per requirement or per scenario
def test_a_scenario_repo_still_calls_a_requirement_marker_the_wrong_kind_in_either_form(repo, capsys):
    _scenario_repo(repo, *TWO_REQS)
    _write(repo, "tests/test_old.py", _marker("scenario", "alpha", "Old case") + _marker("scenario", "alpha", "New case") + _marker("requirement", "alpha", "Old rule / Old case"))
    code, out, _ = run(repo, capsys)
    assert code == 1 and "'requirement: alpha / Old rule / Old case' is a requirement marker; this repo proves per scenario" in out


# ---- purpose notes: where the Serves line ends ----


# requirement: spec-proof / A checker notes a touched spec's Purpose without failing the run
@pytest.mark.parametrize(
    ("purpose", "expected"),
    [
        # the first line already ends the Serves sentence; the rest of that paragraph and the next are text after it
        ("**Serves:** maintainers.\nOne sentence.\n\nMore text here.", "Purpose has 2 sentences after the Serves line, expected one"),
        ("**Serves:** maintainers.\nOne sentence. Two.\n\nMore.", "Purpose has 3 sentences after the Serves line, expected one"),
        # a hard-wrapped Serves line is still one line, also when it breaks after an abbreviation
        ("**Serves:** maintainers who\nrelease the plugin.\n\nOne sentence.", None),
        ("**Serves:** teams at Acme Inc.\nand friends.\n\nOne sentence.", None),
        ("**Serves:** the U.S.\nteam.\n\nOne sentence.", None),
        # a wrapped Serves line that holds two sentences is still reported
        ("**Serves:** maintainers\nwho release. And others.\n\nOne sentence.", "the Serves line holds more than one sentence"),
    ],
)
def test_text_after_a_serves_sentence_is_not_read_as_a_wrapped_serves_line(repo, capsys, purpose, expected):
    code, notes = _purpose_out(repo, capsys, purpose)
    assert code == 0
    assert notes == ([] if expected is None else [f"NOTE purpose: {SPEC}: {expected}"])


# ---- failure paths ----


def test_git_returns_what_it_said_on_stderr(repo):
    rc, out, err = csp._git(repo, "rev-parse", "--verify", "no-such-ref")
    assert rc != 0 and out == "" and err.strip()


def test_git_that_cannot_start_returns_127_and_the_os_error(repo, monkeypatch):
    def boom(*a, **k):
        raise OSError("no git here")

    monkeypatch.setattr(csp.subprocess, "run", boom)
    assert csp._git(repo, "status") == (127, "", "no git here")


def test_a_git_failure_reading_the_base_quotes_what_git_said(repo):
    # A base that is no object: git's own words are in the message beside the exit codes.
    with pytest.raises(csp.CheckerError) as err:
        csp._base_text(repo, "0" * 40, SPEC)
    assert "git cat-file exit" in str(err.value) and "; git said: " in str(err.value)


def test_a_failed_changed_path_list_quotes_what_git_said(repo, monkeypatch):
    real = csp._git
    monkeypatch.setattr(csp, "_git", lambda root, *args: (128, "", "fatal: bad\nrevision") if args[0] == "diff" else real(root, *args))
    with pytest.raises(csp.CheckerError, match=r"git diff failed \(exit 128; git said: fatal: bad revision\)"):
        csp.changed_paths(repo, csp.resolve_base(repo, "main")[0])


class _ClosedPipe:
    """A stdout whose reader has gone away (`| head`): every write and flush raises BrokenPipeError."""

    encoding = "utf-8"

    def write(self, text):
        raise BrokenPipeError(32, "Broken pipe")

    def flush(self):
        raise BrokenPipeError(32, "Broken pipe")


def test_a_report_that_cannot_be_written_exits_two_and_says_so_even_when_the_run_was_clean(repo, capsys, monkeypatch):
    assert run(repo, capsys)[0] == 0
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())
    code = csp.main(["--root", str(repo), "--base", "main"])
    assert code == 2
    assert "cannot write the report" in capsys.readouterr().err


def test_a_report_that_cannot_be_written_exits_two_when_there_were_problems_too(repo, capsys, monkeypatch):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), NEW_REQ))
    monkeypatch.setattr(sys, "stdout", _ClosedPipe())
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


def test_a_report_with_no_stdout_at_all_exits_two_and_does_not_raise(repo, capsys, monkeypatch):
    # `python check_spec_proof.py >&-`: descriptor 1 was closed at start, so sys.stdout is None.
    monkeypatch.setattr(sys, "stdout", None)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2
    assert "cannot write the report: standard output is closed" in capsys.readouterr().err


def test_a_report_to_a_closed_stdout_and_a_closed_stderr_still_exits_two(repo, monkeypatch):
    import io

    for name in ("stdout", "stderr"):
        closed = io.StringIO()
        closed.close()
        monkeypatch.setattr(sys, name, closed)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


def test_a_report_to_a_closed_stdout_exits_two(repo, capsys, monkeypatch):
    import io

    closed = io.StringIO()
    closed.close()
    monkeypatch.setattr(sys, "stdout", closed)
    assert csp.main(["--root", str(repo), "--base", "main"]) == 2


def test_an_unknown_console_encoding_falls_back_to_ascii_escapes(monkeypatch):
    class Odd:
        encoding = "no-such-codec"

    monkeypatch.setattr(sys, "stdout", Odd())
    assert csp._console_safe("Café ✓ done") == "Caf\\xe9 \\u2713 done"


# --- #462: a fence closes only on its own marker; a requirement name drops a closing `#` run ---


def _req_names(text: str, delta: bool = False) -> list[str]:
    return [h for h, _, _ in csp._blocks(text, delta)]


@pytest.mark.parametrize(
    "opener, inner, closer",
    [
        ("```", "~~~", "```"),  # a tilde line inside a backtick fence is content
        ("~~~", "```", "~~~"),  # and the other way round
        ("````", "```", "````"),  # a shorter run does not close
        ("```", "```python", "```"),  # a run with an info string does not close
    ],
)
def test_a_mismatched_fence_marker_does_not_close_a_fence(opener, inner, closer):
    text = f"## Requirements\n\n### Requirement: Real\n\nSHALL.\n\n{opener}\n{inner}\n### Requirement: Fenced\n{closer}\n"
    assert _req_names(text) == ["Real"]
    assert csp._unclosed_fence(text) is False
    # the same fence in a delta's REMOVED section hides its example heading from the operations
    delta = f"## REMOVED Requirements\n\n### Requirement: Gone\n\n{opener}\n{inner}\n### Requirement: Fenced\n{closer}\n"
    assert csp._delta_ops(delta)[0] == {"Gone"}


@pytest.mark.parametrize("indent", ["", "   ", "    ", "        "])
@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_a_fence_indented_any_amount_counts_as_a_fence(indent, eol):
    # Pins the documented intent (`_fence_step`): a fence inside a list item sits 4 or more spaces in and still
    # renders as a fence, so indentation is not capped at 3. An indented closer closes it too.
    lines = ["## Requirements", "", "### Requirement: Real", "", "SHALL.", "", f"{indent}```",
             "### Requirement: Fenced", f"{indent}```", "", "### Requirement: After", "", "SHALL."]
    text = eol.join(lines) + eol
    assert _req_names(text) == ["Real", "After"]
    assert csp._unclosed_fence(text) is False


def test_a_fence_still_open_after_a_mismatched_marker_is_unclosed():
    assert csp._unclosed_fence("```\n~~~\nx\n") is True
    assert csp._unclosed_fence("````\n```\nx\n") is True


def test_a_mismatched_marker_in_a_statement_or_purpose_does_not_end_the_fence():
    assert "#### Scenario: hidden" in csp._statement(["SHALL.", "```", "~~~", "#### Scenario: hidden", "```", "#### Scenario: real"])
    assert "#### Scenario: real" not in csp._statement(["SHALL.", "```", "~~~", "x", "```", "#### Scenario: real"])
    purpose = "## Purpose\n\nOne.\n\n```\n~~~\n## Requirements\n```\n\nTwo.\n\n## Requirements\n"
    paras = csp._purpose_paragraphs(purpose)
    assert paras is not None and ["Two."] in paras and ["```", "~~~", "## Requirements", "```"] in paras


def test_a_closing_hash_run_is_not_part_of_a_requirement_name():
    text = "## Requirements\n\n### Requirement: Foo ##\n\nSHALL.\n\n### Requirement: C#\n\nSHALL.\n\n### Requirement: Bar #  \n\nSHALL.\n"
    assert _req_names(text) == ["Foo", "C#", "Bar"]
    delta = (
        "## RENAMED Requirements\n\n- FROM: `### Requirement: Old ##`\n- TO: `### Requirement: New ###`\n\n"
        "## REMOVED Requirements\n\n### Requirement: Gone ##\n\n- `### Requirement: Also gone #`\n\n"
        "## MODIFIED Requirements\n\n### Requirement: Mod ##\n"
    )
    removed, renames, modified = csp._delta_ops(delta)
    assert removed == {"Gone", "Also gone"} and renames == {"Old": "New"} and modified == {"Mod"}
    assert csp._removed_headings(delta) == {"Gone"}


def test_a_hash_only_requirement_name_is_empty_and_a_scenario_name_drops_a_closing_hash_run():
    text = (
        "## Requirements\n\n### Requirement: ##\n\nSHALL.\n\n### Requirement: Real\n\nSHALL.\n\n"
        "#### Scenario: Case ##\n\n#### Scenario: C#\n"
    )
    blocks = csp._blocks(text, False)
    assert [h for h, _, _ in blocks] == ["", "Real"]
    assert [s for s, _ in blocks[1][2]] == ["Case", "C#"]


def test_a_requirement_with_a_closing_hash_run_is_proven_by_its_bare_name(repo, capsys):
    _write(repo, SPEC, _spec_text(("Old rule", "Old SHALL.\n\n" + _scn("Old case")), ("Hashed ##", "SHALL.\n\n" + _scn("Hashed case"))))
    _write(repo, "tests/test_h.py", _marker("requirement", "alpha", "Hashed"))
    code, out, _ = run(repo, capsys)
    assert code == 0, out


@pytest.mark.parametrize("damage", ["missing", "syntax"])
def test_a_missing_part_module_exits_2_not_1(tmp_path, damage):
    """Review of the split (PR 550): a part that cannot be imported, as in a partial or stale
    install, must read as "could not run" (exit 2). Callers treat exit 1 as "problems found"
    and exit 2 as unchecked, so a crash on exit 1 would pass as a finding list."""
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    src = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills" / "_shared" / "scripts"
    dst = tmp_path / "scripts"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    part = dst / "spec_proof_notes.py"
    if damage == "missing":
        part.unlink()
    else:  # a half-written file, e.g. an interrupted install
        part.write_text(part.read_text(encoding="utf-8") + "\ndef broken(:\n", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-I", str(dst / "check_spec_proof.py"), "--root", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    assert "cannot load its parts" in r.stderr
    assert "spec_proof_notes" in r.stderr or damage == "syntax"
