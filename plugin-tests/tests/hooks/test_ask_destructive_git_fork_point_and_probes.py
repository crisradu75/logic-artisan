"""Tests for `ask-destructive-git.py`: fork-point rebases, `-c` settings, config-key comparison, and the ref and deadline probes. One of the files split from `test_ask_destructive_git.py`; helpers are in `ask_destructive_git_harness.py`."""

from __future__ import annotations
from ask_destructive_git_harness import _commit_off, _git, _history_probe, _reason, _run, _sha, history, hook, repo  # noqa: F401
import io
import json
import subprocess
import sys
import time
import types
from pathlib import Path
import pytest
# The hook is several files, and `ask-destructive-git.py` imports only the names
# its decision uses. A test reads every other name in the module that defines
# it: the shell reading and its caps in `_shell_read`, the rule tables in one
# `_destructive_git_*` module per verb family, the reasons in
# `_destructive_git_reasons`, the git probes in
# `_destructive_git_probes`. The probes look `_run_git`, `time` and their
# helpers up in their own module, so a test that REPLACES one patches it there:
# patching the hook's copy of a name would change nothing they call. All are on
# `sys.path` once the hook has loaded, and are the same module objects the hook
# imported.
import _destructive_git_history as history_rules  # noqa: E402
import _destructive_git_probes as gitprobes  # noqa: E402
import _destructive_git_reasons as reasons  # noqa: E402
import _shell_read as shell  # noqa: E402


# --- review round 2: fork-point and the no-replay set ---------------------------


@pytest.fixture
def rewound(history: Path) -> Path:
    """Branch `fp` holds Y and T, both pushed (`origin/fp`); its upstream
    `origin/base` once held Y and was then rewound to X. A fork-point rebase
    drops Y and replays T although X is an ancestor of `fp` (measured)."""
    x = _sha(history, "main~1")
    _git(history, "update-ref", "-m", "fetch", "refs/remotes/origin/base", x)
    y = _commit_off(history, x, "Y")
    _git(history, "update-ref", "-m", "fetch", "refs/remotes/origin/base", y)
    t = _commit_off(history, y, "T")
    _git(history, "update-ref", "refs/heads/fp", t)
    _git(history, "update-ref", "refs/remotes/origin/fp", t)
    _git(history, "branch", "-q", "--set-upstream-to=origin/base", "fp")
    _git(history, "update-ref", "-m", "forced-update", "refs/remotes/origin/base", x)
    _git(history, "switch", "-q", "fp")
    return history


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    ["git rebase", "git rebase --fork-point origin/base", "git rebase -q", "git -C . rebase"],
)
def test_a_fork_point_rebase_that_drops_a_pushed_commit_asks(
    command, rewound, monkeypatch, capsys
):
    payload = _run(command, monkeypatch, capsys, cwd=str(rewound))
    assert payload is not None, command
    assert reasons.REBASE_REASON in _reason(payload)


@pytest.mark.parametrize(
    "command",
    [
        "git rebase origin/base",
        "git rebase --no-fork-point",
        "git -c rebase.forkPoint=false rebase",
        "git -c rebase.forkpoint=no rebase",
    ],
)
def test_without_fork_point_the_same_branch_is_up_to_date(
    command, rewound, monkeypatch, capsys
):
    """An upstream operand turns fork-point off by default; so do the flag and
    the setting. Then X is an ancestor of `fp` and git moves nothing."""
    assert _run(command, monkeypatch, capsys, cwd=str(rewound)) is None, command


def test_the_fork_point_setting_in_the_repository_is_read(rewound, monkeypatch, capsys):
    _git(rewound, "config", "rebase.forkPoint", "false")
    assert _run("git rebase", monkeypatch, capsys, cwd=str(rewound)) is None
    assert _run("git -c rebase.forkPoint=true rebase", monkeypatch, capsys, cwd=str(rewound)) is not None


def test_the_fork_point_probe_names_a_ref_never_command_text(rewound, monkeypatch, capsys):
    calls = _history_probe(monkeypatch)
    _run("git rebase", monkeypatch, capsys, cwd=str(rewound))
    fork = [args for args, _ in calls if args[:2] == ["merge-base", "--fork-point"]]
    assert fork == [["merge-base", "--fork-point", "--end-of-options",
                     "refs/remotes/origin/base", _sha(rewound, "fp")]], calls


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        "git rebase --ignore-date main~1",
        "git rebase --whitespace=fix main~1",
        "git rebase --committer-date-is-author-date main~1",
        "git rebase --apply main~1",
        "git rebase -C3 main~1",
        # An abbreviation of a no-replay option is not in the measured set.
        "git rebase --autosq main~1",
    ],
)
def test_an_unmeasured_option_turns_the_up_to_date_shortcut_off(
    command, history, monkeypatch, capsys
):
    """Measured on git 2.43: the first three replay an up-to-date branch, and
    f1 is pushed. Anything outside the measured set is treated the same."""
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert reasons.REBASE_REASON in _reason(payload)


@pytest.mark.parametrize(
    "command",
    [
        "git rebase -r main~1",
        "git rebase --rebase-merges main~1",
        "git rebase --rebase-merges=rebase-cousins main~1",
        "git rebase --keep-base main~1",
        "git rebase --autosquash main~1",
        "git rebase -q main~1",
        "git rebase -v main~1",
        "git rebase -qv main~1",
        "git rebase --update-refs main~1",
        "git rebase -s ort main~1",
        "git rebase -X theirs main~1",
        "git rebase --strategy=ort main~1",
        "git rebase --strategy-option theirs main~1",
        "git rebase --autostash --no-verify --stat main~1",
        "git rebase -m main~1",
        # `-m`'s long form, and `-X theirs` with its value attached
        "git rebase --merge main~1",
        "git rebase -Xtheirs main~1",
    ],
)
def test_a_measured_no_replay_option_keeps_the_shortcut(
    command, history, monkeypatch, capsys
):
    """Each measured on git 2.43: an up-to-date branch is left as it was."""
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


# --- -c overrides ----------------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "git -c pull.rebase=true pull origin main",
        "git -c 'pull.rebase=true' pull origin main",
        'git -c "pull.rebase=merges" pull origin main',
        "git -c Pull.Rebase=true pull origin main",
        "git -c pull.rebase pull origin main",
        "git -c branch.feat.rebase=true pull origin main",
    ],
)
def test_a_dash_c_setting_makes_a_pull_rebase(command, history, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert reasons.REBASE_REASON in _reason(payload)


def test_a_dash_c_setting_outranks_the_repository(history, monkeypatch, capsys):
    _git(history, "config", "pull.rebase", "true")
    assert _run(
        "git -c pull.rebase=false pull origin main", monkeypatch, capsys, cwd=str(history)
    ) is None
    assert _run(
        "git -c branch.feat.rebase=false pull origin main", monkeypatch, capsys, cwd=str(history)
    ) is None


def test_config_keys_compare_as_git_does():
    assert history_rules._config_key("Pull.Rebase") == "pull.rebase"
    assert history_rules._config_key("BRANCH.Feat.REBASE") == "branch.Feat.rebase"
    assert history_rules._config_overrides("-c a.b=1 -c 'x.y=two words' -c z.w ") == {
        "a.b": "1", "x.y": "two words", "z.w": "true",
    }


# --- quoting ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "word,expected",
    [
        ("main", "main"),
        ("'main'", "main"),
        ('"main"', "main"),
        ('ma"in"', "main"),
        ("m'a'in", "main"),
        ("$'main'", "main"),
        ("$'ma\\x69n'", "main"),
        ("$'ma\\151n'", "main"),
        ("$'a\\tb'", "a\tb"),
        ("$'it\\'s'", "it's"),
        ('$"main"', "main"),
        ("ma\\in", "main"),
        ('"a\\"b"', 'a"b'),
        ('--force-create="uniq"', "--force-create=uniq"),
        ("'unterminated", "unterminated"),
    ],
)
def test_unquote_reads_a_word_as_the_shell_does(word, expected):
    assert shell._unquote(word) == expected


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        "git rebase $'main'",
        'git rebase ma"in"',
        "git rebase $'ma\\x69n'",
        "git rebase ':/m2'",
        "git pull --rebase . main",
        'git pull --rebase="true" origin main',
    ],
)
def test_a_quoted_or_searched_upstream_still_asks(command, history, monkeypatch, capsys):
    """`:/m2` is the commit whose message says m2 (main's tip); `.` is this
    repository, so `pull --rebase . main` is `git rebase main`."""
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert reasons.REBASE_REASON in _reason(payload)


@pytest.mark.parametrize(
    "command",
    [
        'git pull --rebase="false" origin main',
        'git pull "--rebase=false" origin main',
        "git pull --rebase . origin/feat",
    ],
)
def test_a_quoted_false_or_local_only_pull_stays_silent(command, history, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


@pytest.mark.parametrize(
    "command",
    ['git switch --force-create="uniq"', "git switch -C uniq ':/m2'", "git switch -C $'uniq'"],
)
def test_a_quoted_reset_name_or_searched_start_still_asks(
    command, history, monkeypatch, capsys
):
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert "orphans them" in _reason(payload)


# --- the history probes' refusals, driven directly ----------------------------------
# A probe that git refuses, or that cannot run, must not read as an answer. These
# drive `_Probes` and `_replays_nothing` with a fake git, because a real repository
# cannot be made to refuse one probe and answer the next.


def _fake_git(monkeypatch, answers: dict):
    """`gitprobes._run_git` answering from `answers`, keyed by the probe's first two
    arguments: a `(returncode, stdout)` pair, or None for a probe that cannot run.
    Returns the list of argv it was asked."""
    asked: list[list[str]] = []

    def run(cwd, args, timeout=None):
        asked.append(list(args))
        answer = answers.get(tuple(args[:2]))
        if answer is None:
            return None
        return subprocess.CompletedProcess(args, answer[0], stdout=answer[1], stderr="")

    monkeypatch.setattr(gitprobes, "_run_git", run)
    return asked


def test_a_ref_probe_reads_only_a_ref_that_git_confirmed(monkeypatch, tmp_path):
    probes = gitprobes._Probes(time.monotonic())
    asked = _fake_git(monkeypatch, {("rev-parse", "--verify"): (0, "refs/heads/x\n")})
    assert probes.ref(str(tmp_path), "--output=x") is None
    assert asked == [], "a revision that starts with `-` is never handed to git"
    assert probes.ref(str(tmp_path), "x") == "refs/heads/x"
    for answer in ((1, "refs/heads/y\n"), (0, "HEAD\n"), (0, "deadbeef\n")):
        _fake_git(monkeypatch, {("rev-parse", "--verify"): answer})
        assert gitprobes._Probes(time.monotonic()).ref(str(tmp_path), "y") is None, answer


def test_a_refusal_counts_only_in_a_directory_that_exists(monkeypatch, tmp_path):
    gone = str(tmp_path / "gone")
    _fake_git(monkeypatch, {("status", "--porcelain"): (128, "")})
    probes = gitprobes._Probes(time.monotonic())
    assert probes.git(str(tmp_path), ["status", "--porcelain"]).returncode == 128
    assert probes.missed == ""
    assert probes.git(gone, ["status", "--porcelain"]) is None
    assert probes.missed == gitprobes._NO_DIRECTORY + gone
    # An answer is an answer, wherever git found the repository.
    _fake_git(monkeypatch, {("status", "--porcelain"): (0, "")})
    assert gitprobes._Probes(time.monotonic()).git(gone, ["status", "--porcelain"]).returncode == 0


class _Answers:
    """A `_Probes` stand-in for `_replays_nothing`: `git` answers by the
    probe's first two arguments, `ref` gives one fixed name."""

    def __init__(self, answers: dict):
        self.answers = answers

    def git(self, directory, args):
        answer = self.answers.get(tuple(args[:2]))
        if answer is None:
            return None
        return subprocess.CompletedProcess(args, answer[0], stdout=answer[1], stderr="")

    def ref(self, directory, rev):
        return "refs/remotes/origin/main"


def test_a_probe_that_cannot_run_counts_as_up_to_date():
    """No ancestry answer, or no fork-point answer, reads as up to date, never as
    a replay: the guard then asks because the check could not run
    (`_Probes.missed`), not because it found a rewrite."""
    base, tip = "a" * 40, "b" * 40
    assert gitprobes._replays_nothing("d", "origin/main", base, tip, False, _Answers({}))
    ancestor = {("merge-base", "--is-ancestor"): (0, "")}
    assert gitprobes._replays_nothing("d", "origin/main", base, tip, True, _Answers(ancestor))
    assert not gitprobes._replays_nothing(
        "d", "origin/main", base, tip, False, _Answers({("merge-base", "--is-ancestor"): (1, "")})
    )


def test_a_refused_fork_point_probe_finds_no_fork_point():
    """A fork-point probe git refuses yields nothing, so the branch is up to
    date; one that names a different commit means git would replay."""
    base, tip = "a" * 40, "b" * 40
    answers = {("merge-base", "--is-ancestor"): (0, "")}
    refused = {**answers, ("merge-base", "--fork-point"): (1, "c" * 40 + "\n")}
    assert gitprobes._replays_nothing("d", "origin/main", base, tip, True, _Answers(refused))
    other = {**answers, ("merge-base", "--fork-point"): (0, "c" * 40 + "\n")}
    assert not gitprobes._replays_nothing("d", "origin/main", base, tip, True, _Answers(other))


def test_an_empty_setting_does_not_rebase():
    assert gitprobes._is_true("true") and gitprobes._is_true("merges")
    assert not gitprobes._is_true("") and not gitprobes._is_true("  ")


def test_a_line_found_twice_is_read_once(monkeypatch, capsys):
    """The same rewritten line from the command and from a wrapper body is one
    line, not two, so repeats cannot reach the line cap."""
    command = "X=status; " + "git $X; " * 40 + "bash -c '" + "git $X; " * 40 + "'"
    assert _run(command, monkeypatch, capsys) is None


def test_an_inline_merge_authorization_is_read_from_the_stripped_text(monkeypatch, capsys):
    """`ALLOW_PR_MERGE=1` before the one real merge authorizes it; a merge named
    inside quotes is text, and must not count as a second, unauthorized one."""
    command = 'ALLOW_PR_MERGE=1 gh pr merge 27 && echo "gh pr merge 5"'
    assert _run(command, monkeypatch, capsys) is None


# --- one deadline for every probe ------------------------------------------------
# The hook's declared `HOOK_WORST_CASE_SECONDS` holds only if the working-tree
# and stash probes draw on the same deadline as the history ones. Each test below
# starts the hook's clock at 100 and puts every later reading past the deadline:
# a probe that shares it is never started and fails closed; one with a deadline
# of its own would run, find nothing, and stay silent.


def _clock_past_the_deadline(monkeypatch) -> None:
    import itertools

    clock = itertools.chain([100.0], itertools.repeat(100.0 + gitprobes._PROBE_BUDGET_SECONDS + 1.0))
    fake = types.SimpleNamespace(monotonic=lambda: next(clock))
    monkeypatch.setattr(hook, "time", fake)
    monkeypatch.setattr(gitprobes, "time", fake)


@pytest.mark.parametrize(
    "command,reason",
    [
        ("git checkout -- tracked.txt", "UNCHECKED_REASON"),
        ("git clean -f", "UNCHECKED_REASON"),
        ("git stash", "STASH_UNCHECKED_REASON"),
        ("git switch -m main", "HISTORY_UNCHECKED_REASON"),
    ],
)
def test_a_fail_closed_probe_past_the_shared_deadline_asks(command, reason, repo, monkeypatch, capsys):
    """Clean tree, no merge: with time left each of these is silent."""
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, "non-vacuity"
    _clock_past_the_deadline(monkeypatch)
    prompt = _reason(_run(command, monkeypatch, capsys, cwd=str(repo)))
    assert getattr(reasons, reason) in prompt
    assert gitprobes._BUDGET_SPENT in prompt


def test_a_refused_working_tree_probe_is_not_reported_as_a_history_one(repo, monkeypatch, capsys):
    """The history reason counts history probes only: a discard probe the deadline
    refused asks on its own and does not add the history reason."""
    _clock_past_the_deadline(monkeypatch)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool_input": {"command": "git checkout -- tracked.txt"}, "cwd": str(repo)}
    )))
    assert hook.main() == 0
    reason = _reason(json.loads(capsys.readouterr().out))
    assert reasons.UNCHECKED_REASON in reason
    assert reasons.HISTORY_UNCHECKED_REASON not in reason
