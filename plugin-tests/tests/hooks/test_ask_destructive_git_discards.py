"""Tests for `ask-destructive-git.py`: working-tree discards (`git checkout <path>`, `git restore`, `git clean`, forced switches), the probes behind them and abbreviated flags. One of the files split from `test_ask_destructive_git.py`; helpers are in `ask_destructive_git_harness.py`."""

from __future__ import annotations
from ask_destructive_git_harness import _build_repo, _completed, _counting_probe, _git, _reason, _run, _shell_path, dirty, hook, repo, staged_only, windows_only  # noqa: F401
import io
import json
import subprocess
import sys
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
import _destructive_git_discards as discards  # noqa: E402
import _destructive_git_probes as gitprobes  # noqa: E402
import _destructive_git_reasons as reasons  # noqa: E402
import _shell_read as shell  # noqa: E402


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize(
    "command",
    [
        "git checkout tracked.txt",
        "git checkout -- tracked.txt",
        "git restore tracked.txt",
        "git restore -- tracked.txt",
        # Behind a global option, and split across a line continuation -- the
        # two shapes every other matcher in this file was found broken on.
        "git -C . checkout tracked.txt",
        "git checkout \\\n-- tracked.txt",
        # Second in a chain, which is how it is actually typed mid-implementation.
        "git status && git checkout tracked.txt",
    ],
)
def test_a_discard_of_dirty_tracked_work_prompts(command, dirty, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "discard of uncommitted work" in _reason(payload)


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize(
    "command",
    [
        "git checkout tracked.txt",
        "git restore tracked.txt",
        "git checkout -- .",
    ],
)
def test_the_same_command_on_a_clean_path_stays_silent(
    command, repo, monkeypatch, capsys
):
    """The half that makes the rule affordable. `ask-destructive-git`'s own
    docstring rejected these commands for years because an unconditional prompt
    would bury the force-push one in noise; if this test can be made to fail by
    dropping the probe, the noise objection is back."""
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


def test_a_pathless_branch_checkout_stays_silent_even_in_a_dirty_tree(
    dirty, monkeypatch, capsys
):
    """Explicitly out of scope: git already refuses a branch switch that would
    clobber uncommitted changes. No branch-versus-path parser enforces this --
    `main` is passed to the probe as a pathspec, matches no file, and reports no
    work. This test is what says that resolution is intended rather than lucky."""
    assert _run("git checkout main", monkeypatch, capsys, cwd=str(dirty)) is None


def test_creating_a_branch_named_after_a_dirty_file_stays_silent(
    dirty, monkeypatch, capsys
):
    """`-b`'s value is a branch name, not a path operand. Without `_VALUE_OPTS`
    this prompts, because a file called `tracked.txt` is dirty right now."""
    assert _run(
        "git checkout -b tracked.txt", monkeypatch, capsys, cwd=str(dirty)
    ) is None


def test_an_untracked_file_does_not_make_a_checkout_prompt(repo, monkeypatch, capsys):
    """`git checkout <path>` does not touch untracked files, so their presence
    is not work it would destroy. This is why the probe distinguishes `??` lines
    from tracked-modified ones rather than testing for any output at all."""
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    assert _run("git checkout -- .", monkeypatch, capsys, cwd=str(repo)) is None


def test_a_quoted_path_containing_a_space_still_reaches_the_probe(
    repo, monkeypatch, capsys
):
    """The reason operands are tokenised against the quote-stripped tail and
    re-sliced from the raw one. Splitting the raw text would yield `"my` and
    `file.txt"`, neither of which is a path, and the guard would go silent on a
    real discard."""
    (repo / "my file.txt").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "my file.txt")
    _git(repo, "commit", "-qm", "add spaced")
    (repo / "my file.txt").write_text("a\nb\n", encoding="utf-8")
    payload = _run('git checkout -- "my file.txt"', monkeypatch, capsys, cwd=str(repo))
    assert payload is not None
    assert "discard of uncommitted work" in _reason(payload)


# --- git clean -------------------------------------------------------------- #


# requirement: git-guards / Discarding uncommitted work asks first
def test_clean_prompts_when_untracked_files_exist(repo, monkeypatch, capsys):
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run("git clean -fd", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None
    assert "git clean" in _reason(payload)


def test_clean_stays_silent_when_there_is_nothing_untracked_to_delete(
    dirty, monkeypatch, capsys
):
    """A dirty TRACKED file is not something `git clean` removes, so the tree
    being dirty is not by itself a reason to prompt."""
    assert _run("git clean -fd", monkeypatch, capsys, cwd=str(dirty)) is None


@pytest.mark.parametrize(
    "command", ["git clean -nd", "git clean --dry-run", "git clean -d"]
)
def test_a_clean_that_deletes_nothing_stays_silent(command, repo, monkeypatch, capsys):
    """`-n`/`--dry-run` print and delete nothing; without a force flag git
    refuses outright. Prompting on either is pure noise -- and `git clean -nd`
    is itself the probe issue #184 proposed for this case, so firing on it would
    make the guard prompt at anyone checking what a clean would do."""
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


# --- probe failure modes ---------------------------------------------------- #


def test_a_wedged_git_prompts_rather_than_going_silent(dirty, monkeypatch, capsys):
    """The probe not running is not evidence that nothing would be lost. A guard
    that allows because it failed to look is indistinguishable from one that
    looked and approved, which is the worst failure this layer has."""
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: None)
    for command in ("git checkout tracked.txt", "git switch -f main", "git clean -fd"):
        payload = _run(command, monkeypatch, capsys, cwd=str(dirty))
        assert payload is not None, command
        reason = _reason(payload)
        assert "COULD NOT BE RUN" in reason and gitprobes._NO_ANSWER in reason, command
        # Nothing was measured, so nothing may be claimed.
        for finding in (reasons.DISCARD_REASON, reasons.WHOLE_TREE_REASON, reasons.CLEAN_REASON):
            assert finding not in reason, command


@pytest.fixture
def other(tmp_path: Path) -> Path:
    """A second repository beside `repo`, holding a modified and an untracked file."""
    root = tmp_path / "other"
    root.mkdir()
    _build_repo(root)
    (root / "tracked.txt").write_text("original\nwork\n", encoding="utf-8")
    (root / "new.txt").write_text("untracked\n", encoding="utf-8")
    return root


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize(
    "command,expected",
    [
        ("git -C ../other checkout -- tracked.txt", "DISCARD_REASON"),
        ("git -C ../other restore tracked.txt", "DISCARD_REASON"),
        ("git -C .. -C other checkout tracked.txt", "DISCARD_REASON"),
        ("git -C ../other switch -f main", "WHOLE_TREE_REASON"),
        ("git -C ../other clean -fd", "CLEAN_REASON"),
        # Beside a harmless one here: each directory is probed for its own.
        ("git checkout -- tracked.txt && git -C ../other checkout -- tracked.txt", "DISCARD_REASON"),
        ("git clean -fd && git -C ../other clean -fd", "CLEAN_REASON"),
        # A refused batch falls back to the tree of its own directory.
        ("git -C ../other checkout -- ../outside && git -C ../other checkout -- tracked.txt",
         "DISCARD_REASON"),
    ],
)
def test_a_discard_is_probed_where_dash_c_points(
    command, expected, repo, other, monkeypatch, capsys
):
    """`repo`, the hook's own directory, is clean: probing it was silence."""
    payload = _run(command, monkeypatch, capsys, cwd=str(repo))
    assert payload is not None, command
    reason = _reason(payload)
    assert reason.count(getattr(reasons, expected)) == 1
    assert "COULD NOT BE RUN" not in reason


@pytest.mark.parametrize(
    "command", ["git -C ../other checkout -- tracked.txt", "git -C ../other clean -fd"]
)
def test_work_in_the_hooks_own_directory_is_not_at_stake_in_another(
    command, repo, other, monkeypatch, capsys
):
    """The mirror: the hook's directory is dirty and the one named is clean."""
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is not None, "non-vacuity"
    command = command.replace("../other", "../repo")
    assert _run(command, monkeypatch, capsys, cwd=str(other)) is None, command


# requirement: git-guards / A git check that could not run asks first
@pytest.mark.parametrize(
    "command",
    ["git -C gone checkout -- tracked.txt", 'git -C "$REPO" clean -fd', "git -C ~/x switch -f main"],
)
def test_a_discard_in_a_directory_that_is_not_there_is_unchecked(command, repo, monkeypatch, capsys):
    reason = _reason(_run(command, monkeypatch, capsys, cwd=str(repo)))
    assert reasons.UNCHECKED_REASON in reason and gitprobes._NO_DIRECTORY in reason


# requirement: git-guards / A file named by a drive path is checked where it points
@windows_only
@pytest.mark.parametrize("prefix", ["", "/cygdrive"], ids=["git-bash", "cygwin"])
@pytest.mark.parametrize(
    "command,expected",
    [
        ("git checkout -- {repo}/tracked.txt", "DISCARD_REASON"),
        ("git checkout {repo}/tracked.txt", "DISCARD_REASON"),
        ("git checkout HEAD -- '{repo}/tracked.txt'", "DISCARD_REASON"),
        ("git restore {repo}/tracked.txt", "DISCARD_REASON"),
        ("git restore --staged --worktree -- {repo}", "DISCARD_REASON"),
        ("git -C {repo} restore {repo}/tracked.txt", "DISCARD_REASON"),
        ("git clean -f {repo}/new.txt", "CLEAN_REASON"),
        ("git clean -fd -- {repo}", "CLEAN_REASON"),
        # Nothing at stake in what these name.
        ("git checkout -- {repo}/clean.txt", None),
        ("git restore {repo}/clean.txt", None),
        ("git clean -f {repo}/tracked.txt", None),
    ],
)
def test_a_drive_path_operand_is_probed_where_it_points(
    command, expected, prefix, repo, monkeypatch, capsys
):
    """git refuses `/c/x` as outside the repository, and one refused path was
    read as nothing at stake; the shell hands git `C:/x`, which it discards."""
    (repo / "clean.txt").write_text("clean\n", encoding="utf-8")
    _git(repo, "add", "clean.txt")
    _git(repo, "commit", "-qm", "clean")
    (repo / "tracked.txt").write_text("original\nwork\n", encoding="utf-8")
    (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
    command = command.format(repo=_shell_path(repo, prefix))
    payload = _run(command, monkeypatch, capsys, cwd=str(repo))
    if expected is None:
        assert payload is None, command
    else:
        reason = _reason(payload)
        assert getattr(reasons, expected) in reason and "COULD NOT BE RUN" not in reason


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("command,expected", [
    ("git clean -fd", "CLEAN_REASON"),
    ("git checkout -- tracked.txt", "DISCARD_REASON"),
    ("git checkout -- .", "DISCARD_REASON"),
    ("git restore .", "DISCARD_REASON"),
    ("git checkout -f", "WHOLE_TREE_REASON"),
])
@pytest.mark.parametrize("tail", [
    " > out.log", " >out.log", ">out.log", " >> out.log", " 2> out.log", " 2>/dev/null",
    " &> out.log", " 2>&1", " > out.log 2>&1", " < out.log", " <out.log", ' > "out log.txt"',
    " 2>'out log.txt'", " # a note", " 2>/dev/null # a note",
])
def test_a_redirection_or_comment_is_not_an_operand(
    command, expected, tail, dirty, monkeypatch, capsys
):
    """`git clean -fd 2>/dev/null` cleans the whole tree. Its redirection read as
    a path made the probe ask about `/dev/null` alone, which is silence."""
    for name in ("out.log", "out log.txt"):  # there and clean, so naming one hides the rest
        (dirty / name).write_text("log\n", encoding="utf-8")
    _git(dirty, "add", "out.log", "out log.txt")
    _git(dirty, "commit", "-qm", "logs", "--", "out.log", "out log.txt")
    (dirty / "new.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(command + tail, monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None, command + tail
    assert getattr(reasons, expected) in _reason(payload)


# requirement: git-guards / Discarding uncommitted work asks first
@windows_only
@pytest.mark.parametrize("operator", [">", "> ", "2>> ", "< "])
def test_a_drive_path_redirect_target_is_not_probed(operator, repo, monkeypatch, capsys):
    """The log exists and is tracked and clean. Translated and probed as a path,
    it was all git was asked about, and `new.txt` went unseen."""
    (repo / "clean.log").write_text("log\n", encoding="utf-8")
    _git(repo, "add", "clean.log")
    _git(repo, "commit", "-qm", "log")
    (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
    command = f"git clean -fd {operator}{_shell_path(repo, '')}/clean.log"
    payload = _run(command, monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.CLEAN_REASON in _reason(payload), command


@pytest.mark.parametrize("command", [
    "git checkout main # see /c/old", "git checkout main # not tracked.txt",
    "git checkout main > /c/no/such.log", "git checkout main >/c/no/such.log 2>/dev/null",
    "git checkout main < tracked.txt",
])
def test_a_comment_or_redirect_target_is_never_the_work_at_stake(command, dirty, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys, cwd=str(dirty)) is None, command


@pytest.mark.parametrize("name,typed", [("a#b.txt", "a#b.txt"), ("#c.txt", "'#c.txt'"), ("#d.txt", '"#d.txt"')])
def test_a_hash_inside_a_word_or_quotes_is_not_a_comment(name, typed, repo, monkeypatch, capsys):
    (repo / name).write_text("untracked\n", encoding="utf-8")
    payload = _run(f"git clean -f {typed}", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.CLEAN_REASON in _reason(payload)
    # Beside another path, a word dropped as a comment would leave only that one.
    payload = _run(f"git clean -f tracked.txt {typed}", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.CLEAN_REASON in _reason(payload)


@pytest.mark.parametrize("scanned,expected", [
    ("-- f.txt>out", "-- f.txt"), ("f2>out g", "f2 g"), ("a 2>out b", "a b"), ("a <<<x b", "a b"),
    ("a > \\\n out b", "a b"), ("a \\> b", "a \\> b"), ("a 2>", "a"), ("a#b #c d", "a#b"),
    ("a #c \\\nb", "a b"), ("a\\ #c b", "a\\ #c b"), ("a\\\n#c b", "a\\\n#c b"),
    ("a > x\\ y b", "a b"), ("a > log) b", "a b"), ("a 2>/dev/null`", "a `"), ("<path>", ""),
])
def test_what_is_left_of_a_tail_without_redirections(scanned, expected):
    left, raw = discards._arguments(scanned, scanned.upper())
    assert left.split() == expected.split() and raw.split() == expected.upper().split()
    assert len(left) == len(raw) == len(scanned), "the two texts keep their offsets"


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("command", [
    # A comment ends at the newline, a backslash before it or not.
    "git checkout -- clean.txt # undo \\\ngit checkout -- tracked.txt",
    "git checkout -- my\\ #1.txt tracked.txt",
    "git checkout -- clean.txt > my\\ log tracked.txt",
    "git checkout -- clean.txt > 'my log' tracked.txt",
])
def test_blanking_never_swallows_an_argument(command, dirty, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None and "COULD NOT" not in _reason(payload), command


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("target", ["my\\ log", '"my log"', "'my log'", 'my" "log', "$HOME/log"])
def test_a_redirect_target_with_a_space_is_one_word(target, repo, monkeypatch, capsys):
    assert _run(f"git clean -fd > {target}", monkeypatch, capsys, cwd=str(repo)) is None
    (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(f"git clean -fd > {target}", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.CLEAN_REASON in _reason(payload), target


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("target", [
    '"clean-$(date +%F).log"', '"a$(date "+%F %H").log"', "$(date; echo x)", "`date +%F`", ">(tee log)",
])
@pytest.mark.parametrize("rest", ["clean -fd", "checkout -- tracked.txt", "restore .", "switch -f main"])
def test_a_redirect_target_that_cannot_be_read_asks(rest, target, repo, monkeypatch, capsys):
    reason = _reason(_run(f"git {rest} > {target}", monkeypatch, capsys, cwd=str(repo)))
    assert reasons.UNCHECKED_REASON + " (why: " + gitprobes._NO_TARGET in reason


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("typed", [
    '"{parent}"/other', "'{parent}'/other", '{parent}/"other"', '"{parent}/oth"er', '{parent}/ot"he"r',
])
def test_a_partly_quoted_dash_c_is_read_whole(typed, repo, other, monkeypatch, capsys):
    typed = typed.format(parent=repo.parent.as_posix())
    payload = _run(f"git -C {typed} checkout -- tracked.txt", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.DISCARD_REASON in _reason(payload), typed


def test_a_dash_c_whose_quotes_hold_a_space_mid_word_is_read_whole(repo, other, monkeypatch, capsys):
    other.rename(repo.parent / "my other")
    payload = _run('git -C ../"my oth"er checkout -- tracked.txt', monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.DISCARD_REASON in _reason(payload)


# requirement: git-guards / A file named by a drive path is checked where it points
@windows_only
@pytest.mark.parametrize("rest", ["checkout --", "restore", "clean -fd"])
def test_a_drive_path_operand_that_maps_nowhere_asks(rest, repo, monkeypatch, capsys):
    lost = _shell_path(repo, "") + "/no/such.txt"
    calls = _counting_probe(monkeypatch)
    reason = _reason(_run(f"git {rest} {lost}", monkeypatch, capsys, cwd=str(repo)))
    assert reasons.UNCHECKED_REASON + " (why: " + gitprobes._NO_PATH + lost in reason
    assert reasons.DISCARD_REASON not in reason and reasons.CLEAN_REASON not in reason
    assert calls == [], "no path to probe is not the whole tree"


# requirement: git-guards / A file named by a drive path is checked where it points
@windows_only
def test_a_lost_drive_path_does_not_hide_the_path_beside_it(dirty, monkeypatch, capsys):
    lost = _shell_path(dirty, "") + "/no/such.txt"
    reason = _reason(_run(
        f"git checkout -- tracked.txt {lost}", monkeypatch, capsys, cwd=str(dirty)
    ))
    assert reasons.DISCARD_REASON in reason and reasons.UNCHECKED_REASON in reason


@windows_only
@pytest.mark.parametrize(
    "command",
    [
        "git checkout -- tracked.txt", "git checkout -- gone.txt", "git restore tracked.txt",
        "git checkout main", "git clean -fd .", "git checkout main > {repo}/new.log",
        "git switch -c feature", "git -C {repo} status",
    ],
)
def test_a_command_in_a_clean_repository_still_does_not_ask(command, repo, monkeypatch, capsys):
    command = command.format(repo=_shell_path(repo, ""))
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


def test_a_discard_is_not_given_the_stash_checks_cause(repo, monkeypatch, capsys):
    """Two checks that could not run for two causes: each reason gives its own."""
    real = gitprobes._run_git
    monkeypatch.setattr(
        gitprobes, "_run_git",
        lambda cwd, args, timeout=None: None if args[0] == "status" else real(cwd, args, timeout=timeout),
    )
    reason = _reason(_run(
        "git -C gone stash && git checkout -- tracked.txt", monkeypatch, capsys, cwd=str(repo)
    ))
    assert reasons.STASH_UNCHECKED_REASON + " (why: " + gitprobes._NO_DIRECTORY in reason
    assert reasons.UNCHECKED_REASON + " (why: " + gitprobes._NO_ANSWER in reason


def test_two_working_tree_probes_that_cannot_run_give_one_reason(dirty, monkeypatch, capsys):
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: None)
    reason = _reason(_run(
        "git checkout tracked.txt && git clean -fd", monkeypatch, capsys, cwd=str(dirty)
    ))
    assert reason.count(reasons.UNCHECKED_REASON) == 1


def test_an_unchecked_discard_does_not_hide_what_the_clean_probe_found(
    dirty, monkeypatch, capsys
):
    """One probe fails and the other answers: both are reported, each as what it is."""
    (dirty / "new.txt").write_text("untracked\n", encoding="utf-8")
    real = gitprobes._run_git
    monkeypatch.setattr(
        gitprobes, "_run_git",
        lambda cwd, args, timeout=None: None if "tracked.txt" in args else real(cwd, args, timeout=timeout),
    )
    reason = _reason(_run(
        "git checkout tracked.txt && git clean -fd", monkeypatch, capsys, cwd=str(dirty)
    ))
    assert reasons.UNCHECKED_REASON in reason and reasons.CLEAN_REASON in reason


def test_a_pathspec_git_itself_rejects_stays_silent(repo, monkeypatch, capsys):
    """The other failure mode, treated differently on purpose: git refusing the
    pathspec means the real command is about to be refused the same way, so
    there is nothing to destroy."""
    assert _run(
        "git checkout -- ../outside.txt", monkeypatch, capsys, cwd=str(repo)
    ) is None


def test_outside_a_repository_the_guard_stays_silent(tmp_path, monkeypatch, capsys):
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    (plain / "tracked.txt").write_text("x\n", encoding="utf-8")
    assert _run("git checkout tracked.txt", monkeypatch, capsys, cwd=str(plain)) is None


# --- interaction with the existing reasons ---------------------------------- #


def test_a_discard_and_a_force_push_in_one_command_report_both(
    dirty, monkeypatch, capsys
):
    reason = _reason(
        _run(
            "git checkout tracked.txt && git push --force origin x",
            monkeypatch, capsys, cwd=str(dirty),
        )
    )
    assert "discard of uncommitted work" in reason
    assert "force-push" in reason


def test_allow_pr_merge_does_not_silence_a_discard(dirty, monkeypatch, capsys):
    """The narrow hatch drops the merge reason only -- the whole point of having
    it separate from the broad one."""
    monkeypatch.setenv("ALLOW_PR_MERGE", "1")
    reason = _reason(
        _run(
            "git checkout tracked.txt && gh pr merge 27",
            monkeypatch, capsys, cwd=str(dirty),
        )
    )
    assert "discard of uncommitted work" in reason
    assert "PR merge" not in reason


def test_allow_destructive_git_covers_a_discard(dirty, monkeypatch, capsys):
    """Folded into the broad hatch rather than given its own, per issue #184:
    it is the same "I know this discards work" intent."""
    monkeypatch.setenv("ALLOW_DESTRUCTIVE_GIT", "1")
    # Driven directly rather than through `_run`, which drains capsys itself —
    # the same shape `test_the_override_announces_itself_on_a_command_it_
    # suppressed` uses, and for the same reason: stdout and stderr are two
    # assertions about one run.
    monkeypatch.setattr(
        sys, "stdin",
        io.StringIO(json.dumps({
            "tool_input": {"command": "git checkout tracked.txt"},
            "cwd": str(dirty),
        })),
    )
    assert hook.main() == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == "", "the override must suppress the prompt"
    assert "DISABLED" in captured.err and "ALLOW_DESTRUCTIVE_GIT" in captured.err


def test_a_discard_only_prompt_names_the_env_only_hatch(dirty, monkeypatch, capsys):
    """`ALLOW_PR_MERGE` is honoured from command text; the broad one is not, and
    the message must not send a reader to a variable that would silently do
    nothing as an inline prefix."""
    reason = _reason(
        _run("git checkout tracked.txt", monkeypatch, capsys, cwd=str(dirty))
    )
    assert "ALLOW_DESTRUCTIVE_GIT=1 in the environment" in reason


def test_the_discard_probe_is_not_vacuous(dirty, monkeypatch, capsys):
    """Structural non-vacuity guarantee for a guard, per test-quality-gates.md. The
    prompt-on-dirty and silence-on-clean assertions above are each satisfiable
    by a half-broken probe, so pin that BOTH outcomes are reachable from the
    SAME repository by changing only its state -- which no constant-returning
    probe can do."""
    assert _run(
        "git checkout tracked.txt", monkeypatch, capsys, cwd=str(dirty)
    ) is not None
    _git(dirty, "checkout", "--", "tracked.txt")
    assert _run("git checkout tracked.txt", monkeypatch, capsys, cwd=str(dirty)) is None


# --- forced checkout / switch ----------------------------------------------- #
# The first cut of this rule was SILENT on every command below. `_operands`
# drops `-f` as a flag, so a bare `git checkout -f` produced no operands and
# never probed; `git checkout -f other` produced the branch name, which matches
# no path and reports no work. Both were verified against real git to destroy
# the uncommitted change outright.


@pytest.mark.parametrize(
    "command",
    [
        "git checkout -f",
        "git checkout --force",
        "git checkout -f main",
        "git checkout --force main",
        "git switch -f main",
        "git switch --discard-changes main",
        # The two shapes every matcher in this file has historically broken on.
        "git -C . checkout -f main",
        "git checkout \\\n-f main",
    ],
)
def test_a_forced_checkout_or_switch_prompts_on_a_dirty_tree(
    command, dirty, monkeypatch, capsys
):
    """The forced path has its OWN reason. `DISCARD_REASON` asserts something
    about "the path(s) named here", and a forced checkout names none -- the same
    false-measurement defect `UNCHECKED_REASON` was split out to fix, left in the
    branch it was diagnosed from."""
    payload = _run(command, monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None, f"expected an ask for: {command!r}"
    reason = _reason(payload)
    assert "FORCED checkout or switch" in reason
    assert "path(s) named here" not in reason


@pytest.mark.parametrize(
    "command", ["git checkout -f", "git checkout -f main", "git switch -f main"]
)
def test_a_forced_checkout_stays_silent_on_a_clean_tree(
    command, repo, monkeypatch, capsys
):
    """Force does not make the command destructive by itself -- it makes the
    OPERANDS uninformative, so the probe widens to the whole tree. On a clean
    tree that still answers 'nothing at stake'."""
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


def test_a_bare_switch_to_a_branch_stays_silent(dirty, monkeypatch, capsys):
    """`git switch` is matched ONLY in its forced form. Bare `git switch` refuses
    on conflict exactly as bare `git checkout` does, so prompting on it would be
    the routine prompt this rule is shaped to avoid."""
    assert _run("git switch main", monkeypatch, capsys, cwd=str(dirty)) is None


# --- ignored files, which is where a clean is unrecoverable ------------------ #


@pytest.fixture
def ignored(repo: Path) -> Path:
    """A repository whose ONLY untracked content is gitignored -- the `.env`
    shape `/cla:new-worktree` deliberately carries between worktrees."""
    (repo / ".gitignore").write_text("secret.env\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-qm", "ignore")
    (repo / "secret.env").write_text("TOKEN=1\n", encoding="utf-8")
    return repo


@pytest.mark.parametrize("command", ["git clean -fdx", "git clean -fX", "git clean -fdX"])
def test_clean_prompts_on_an_ignored_file_it_would_delete(
    command, ignored, monkeypatch, capsys
):
    """`git status --porcelain` does not list an ignored file without
    `--ignored`, so every one of these was silent while deleting exactly the
    files nothing recovers."""
    payload = _run(command, monkeypatch, capsys, cwd=str(ignored))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "git clean" in _reason(payload)


def test_clean_without_x_stays_silent_on_an_ignored_file(
    ignored, monkeypatch, capsys
):
    """Non-vacuity partner: plain `git clean -fd` leaves ignored files alone, so
    the `--ignored` widening must not leak into the default predicate."""
    assert _run("git clean -fd", monkeypatch, capsys, cwd=str(ignored)) is None


def test_ignored_only_clean_stays_silent_on_a_merely_untracked_file(
    repo, monkeypatch, capsys
):
    """`-X` deletes ONLY ignored files. Reading the probe as 'any `??` line'
    was wrong in both directions at once: it prompted here, where `-X` deletes
    nothing, and stayed silent on the ignored files it does delete."""
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    assert _run("git clean -fX", monkeypatch, capsys, cwd=str(repo)) is None


@pytest.mark.parametrize(
    "command", ["git clean --force", "git clean -f", "git clean -ffd"]
)
def test_every_force_spelling_of_clean_prompts(command, repo, monkeypatch, capsys):
    """The eight-spellings-of-`branch -D` lesson, applied to `clean`. The first
    cut tested only `-fd`, so a regression in the long form would have shipped
    `git clean --force` deleting untracked files with no prompt."""
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(command, monkeypatch, capsys, cwd=str(repo))
    assert payload is not None, f"expected an ask for: {command!r}"


@pytest.mark.parametrize("command", ["git clean -f -n", "git clean -f --dry-run"])
def test_force_plus_dry_run_still_deletes_nothing(command, repo, monkeypatch, capsys):
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


def test_a_pathless_clean_keeps_its_scope_when_chained_with_a_pathed_one(
    repo, monkeypatch, capsys
):
    """Merging operands across invocations to hold the subprocess count down
    LOST the pathless invocation's scope: the union was `["sub"]`, so the probe
    never looked at the root and the first command's deletion went unannounced."""
    (repo / "sub").mkdir()
    (repo / "scratch.txt").write_text("untracked at the root\n", encoding="utf-8")
    payload = _run(
        "git clean -fd && git clean -fd sub", monkeypatch, capsys, cwd=str(repo)
    )
    assert payload is not None
    assert "git clean" in _reason(payload)


# --- false positives the worktree column removes ----------------------------- #


def test_unstaging_stays_silent(dirty, monkeypatch, capsys):
    """`git restore --staged <path>` rewrites the INDEX from HEAD and never
    touches the working tree. It is the canonical 'unstage this' command, so a
    prompt here is the routine prompt that makes every OTHER prompt unread.

    The file is staged and THEN modified again, so porcelain reads `MM`. That
    state is load-bearing: at plain `M ` the worktree column already reports
    'safe' and this test passes with the `--staged` skip deleted, which is
    exactly how it survived the mutation gate on its first cut. `MM` is the
    state where only the skip can keep it silent."""
    _git(dirty, "add", "tracked.txt")
    (dirty / "tracked.txt").write_text("original\nand more\n", encoding="utf-8")
    assert _run(
        "git restore --staged tracked.txt", monkeypatch, capsys, cwd=str(dirty)
    ) is None


def test_unstaging_that_also_restores_the_worktree_still_prompts(
    dirty, monkeypatch, capsys
):
    """Non-vacuity partner: `--staged --worktree` together DO reach the tree, so
    only the staged-WITHOUT-worktree form may be skipped."""
    _git(dirty, "add", "tracked.txt")
    (dirty / "tracked.txt").write_text("original\nmore still\n", encoding="utf-8")
    payload = _run(
        "git restore --staged --worktree tracked.txt",
        monkeypatch, capsys, cwd=str(dirty),
    )
    assert payload is not None
    assert "discard of uncommitted work" in _reason(payload)


def test_a_staged_file_whose_worktree_matches_the_index_stays_silent(
    dirty, monkeypatch, capsys
):
    """Porcelain `M ` -- staged, worktree identical to the index. `git checkout
    -- <path>` copies the index over a file that already equals it, so it is a
    literal no-op."""
    _git(dirty, "add", "tracked.txt")
    assert _run(
        "git checkout -- tracked.txt", monkeypatch, capsys, cwd=str(dirty)
    ) is None


def test_a_file_deleted_in_the_worktree_stays_silent(repo, monkeypatch, capsys):
    """Porcelain ` D`. A checkout RESTORES the file -- the one case where the
    command is the opposite of destructive."""
    (repo / "tracked.txt").unlink()
    assert _run(
        "git checkout -- tracked.txt", monkeypatch, capsys, cwd=str(repo)
    ) is None


# --- batch probing ----------------------------------------------------------- #


def test_one_bad_pathspec_does_not_silence_the_rest_of_the_batch(
    dirty, monkeypatch, capsys
):
    """Operands are merged into one probe to hold the subprocess count down, and
    git rejects the WHOLE call for one bad pathspec. 'git is about to reject the
    real command the same way' is true per invocation and false per batch: the
    shell runs the second command and it succeeds."""
    payload = _run(
        "git checkout -- ../outside.txt && git checkout -- tracked.txt",
        monkeypatch, capsys, cwd=str(dirty),
    )
    assert payload is not None
    assert "discard of uncommitted work" in _reason(payload)


def test_a_single_rejected_pathspec_is_still_silent(dirty, monkeypatch, capsys):
    """Non-vacuity partner for the test above: with ONE path the refusal
    argument is exactly true, so the fallback must not fire and turn a
    guaranteed-to-fail command into a prompt."""
    assert _run(
        "git checkout -- ../outside.txt", monkeypatch, capsys, cwd=str(dirty)
    ) is None


def test_the_probe_count_stays_bounded_however_long_the_chain(
    dirty, monkeypatch, capsys
):
    """The probes share one deadline (the hook's declared `HOOK_WORST_CASE_SECONDS`),
    so a long chain cannot overrun the handler; what keeps it from spending
    that deadline on one probe per invocation, and then asking as unchecked on
    an ordinary chain, is the batching. Nothing else in the suite counts
    subprocesses, so a refactor to a per-invocation probe would go unnoticed."""
    calls = _counting_probe(monkeypatch)
    chain = " && ".join("git checkout tracked.txt" for _ in range(6))
    _run(chain + " && git clean -fd && git clean -fd sub", monkeypatch, capsys,
         cwd=str(dirty))
    # Exactly two, not merely "at most three": one discard probe and one clean
    # probe. An upper bound of 3 is satisfied by a per-invocation probe on a
    # short chain, which is the mutation this is here to kill.
    assert len(calls) == 2, calls


def test_the_whole_tree_fallback_is_probed_at_most_once(
    dirty, monkeypatch, capsys
):
    """The memoisation, which the bounded-chain test above cannot reach: it
    never triggers a refusal, so the fallback is never called there. A bad
    pathspec in BOTH batches makes both fall back, and only the shared cache
    keeps that to one extra process rather than two."""
    (dirty / "sub").mkdir()
    calls = _counting_probe(monkeypatch)
    _run(
        "git checkout -- ../outside.txt && git checkout -- tracked.txt"
        " && git clean -fd ../outside && git clean -fd sub",
        monkeypatch, capsys, cwd=str(dirty),
    )
    assert len(calls) == 3, calls


def test_a_branch_name_reaches_the_probe_as_a_pathspec(dirty, monkeypatch, capsys):
    """`git checkout main` is silent because the probe resolves `main` as a
    pathspec that matches nothing -- NOT because anything parses branches. A
    bare `is None` cannot tell those apart, and would still pass if a parser
    were added, so assert the name actually reached the probe's argv."""
    calls = _counting_probe(monkeypatch)
    assert _run("git checkout main", monkeypatch, capsys, cwd=str(dirty)) is None
    assert any("main" in args for args in calls), calls


def test_two_quoted_paths_both_reach_the_probe(repo, monkeypatch, capsys):
    """The single-quoted-operand case catches a total failure of the offset
    round trip but not a DRIFT, where the first operand survives and later ones
    slide. Two spaced paths, only the SECOND dirty, is what discriminates."""
    for name in ("a b.txt", "c d.txt"):
        (repo / name).write_text("x\n", encoding="utf-8")
        _git(repo, "add", name)
    _git(repo, "commit", "-qm", "spaced")
    (repo / "c d.txt").write_text("x\ny\n", encoding="utf-8")
    payload = _run(
        'git checkout -- "a b.txt" "c d.txt"', monkeypatch, capsys, cwd=str(repo)
    )
    assert payload is not None
    assert "discard of uncommitted work" in _reason(payload)


def test_a_refusal_is_not_read_as_an_answer(repo, monkeypatch):
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(128, "?? x\n"))
    assert gitprobes._holds_work(
        str(repo), ["x"], {"untracked"}, False, lambda: []
    ) is False


def test_the_same_output_with_a_zero_return_is_read_as_an_answer(repo, monkeypatch):
    """Non-vacuity partner: without it, the test above passes against a probe
    that returns False for everything."""
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(0, "?? x\n"))
    assert gitprobes._holds_work(
        str(repo), ["x"], {"untracked"}, False, lambda: []
    ) is True


def test_a_refused_batch_whose_fallback_cannot_run_is_unchecked(repo, monkeypatch):
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(128, ""))
    assert gitprobes._holds_work(
        str(repo), ["x", "y"], {"untracked"}, False, lambda: None
    ) is None


def test_a_raise_in_the_probe_does_not_drop_the_other_guards(
    dirty, monkeypatch, capsys
):
    """The dispatcher DISCARDS an errored hook's stdout, so an exception in the
    new code -- which runs after the four text-only reasons are already
    collected -- would silently un-prompt a force-push. Failing to check is the
    'could not run' case, so it asks."""
    def boom(*args, **kwargs):
        raise RuntimeError("probe exploded")

    monkeypatch.setattr(gitprobes, "_status_lines", boom)
    reason = _reason(
        _run(
            "git push --force origin x && git checkout tracked.txt",
            monkeypatch, capsys, cwd=str(dirty),
        )
    )
    assert "force-push" in reason
    assert "COULD NOT BE RUN" in reason and "the check raised RuntimeError" in reason


def test_the_unchecked_reason_does_not_claim_a_measurement(
    repo, monkeypatch, capsys
):
    """`DISCARD_REASON` ends 'the path(s) named here hold such changes right
    now', which is a measurement -- and the exception path is the one branch
    where nothing was measured. Reusing it made the prompt assert a fact it did
    not have, in the one case where the guard is blind, for a command that names
    no path and runs no checkout."""
    def boom(*args, **kwargs):
        raise RuntimeError("probe exploded")

    monkeypatch.setattr(gitprobes, "_status_lines", boom)
    reason = _reason(_run("git clean -fdx", monkeypatch, capsys, cwd=str(repo)))
    assert "COULD NOT BE RUN" in reason
    assert "hold such changes right now" not in reason


def test_a_raise_leaves_a_trace_on_stderr(repo, monkeypatch, capsys):
    """Without it, a coding bug in the operand parser degrades this guard to
    'always ask' indefinitely and nothing says why."""
    def boom(*args, **kwargs):
        raise RuntimeError("probe exploded")

    monkeypatch.setattr(gitprobes, "_status_lines", boom)
    monkeypatch.setattr(
        sys, "stdin",
        io.StringIO(json.dumps({
            "tool_input": {"command": "git checkout -- tracked.txt"},
            "cwd": str(repo),
        })),
    )
    assert hook.main() == 0
    err = capsys.readouterr().err
    assert "RuntimeError" in err and "probe exploded" in err


# --- long-option abbreviations ----------------------------------------------- #
# git accepts any UNAMBIGUOUS abbreviation, and each command's floor depends on
# its own option set. `git branch`'s rules carried this reasoning; the four
# commands added here did not, so every row below was SILENT while really
# discarding the tree.


@pytest.mark.parametrize(
    "command",
    [
        "git checkout --forc",
        "git checkout --fo",
        "git checkout --f",
        "git checkout --f main",
        "git switch --discard-change main",
        "git switch --discar main",
        "git switch --di main",
    ],
)
def test_an_abbreviated_force_flag_still_prompts(command, dirty, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "FORCED checkout or switch" in _reason(payload)


@pytest.mark.parametrize("command", ["git clean --f", "git clean --forc -d"])
def test_an_abbreviated_clean_force_still_prompts(command, repo, monkeypatch, capsys):
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(command, monkeypatch, capsys, cwd=str(repo))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "git clean" in _reason(payload)


def test_an_abbreviated_worktree_flag_is_seen(dirty, monkeypatch, capsys):
    """`_RESTORE_WORKTREE` appears under a NOT, so failing to match an
    abbreviation DROPS the invocation rather than merely widening it.
    `git restore --staged --w <path>` resets index AND worktree, and was
    silent."""
    _git(dirty, "add", "tracked.txt")
    (dirty / "tracked.txt").write_text("original\nand more\n", encoding="utf-8")
    payload = _run(
        "git restore --staged --w tracked.txt", monkeypatch, capsys, cwd=str(dirty)
    )
    assert payload is not None
    assert "discard of uncommitted work" in _reason(payload)


def test_an_abbreviated_staged_flag_is_still_exempt(dirty, monkeypatch, capsys):
    """The other direction: `--st` is an unstage too, so the exemption must
    cover it or the routine-prompt problem returns for that spelling."""
    _git(dirty, "add", "tracked.txt")
    (dirty / "tracked.txt").write_text("original\nand more\n", encoding="utf-8")
    assert _run(
        "git restore --st tracked.txt", monkeypatch, capsys, cwd=str(dirty)
    ) is None


def test_the_abbreviation_generator_bottoms_out_at_the_floor():
    """A prefix SHORTER than the floor is ambiguous and git refuses it, so
    matching it would be a false positive. Asserted on the generator directly --
    the hand-written nesting it replaced shipped with unbalanced parentheses,
    which made the whole module fail to import and every check in it silently
    stop running."""
    import re as _re

    pattern = _re.compile(shell._abbrev("worktree", 1) + "$")
    assert pattern.match("worktree") and pattern.match("w") and pattern.match("work")
    assert not pattern.match("") and not pattern.match("worktrees")


@pytest.mark.parametrize(
    "command",
    ["git checkout -f other", "git switch -f other", "git switch --discard-changes other"],
)
def test_a_forced_branch_change_prompts_on_staged_only_work(
    command, staged_only, monkeypatch, capsys
):
    """Measured: really running `git checkout -f other` on this tree reverts
    `tracked.txt` and DELETES `newfile.txt`, leaving an empty status. The
    sibling `git reset --hard` rule already prompts on the identical tree, so
    calling this state safe made the two disagree."""
    payload = _run(command, monkeypatch, capsys, cwd=str(staged_only))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "FORCED checkout or switch" in _reason(payload)


def test_a_pathed_discard_stays_silent_on_the_same_staged_only_tree(
    staged_only, monkeypatch, capsys
):
    """Non-vacuity partner, and the reason the two callers want different kinds:
    a PATHED `git checkout --` copies the index over a file that already equals
    it, which really is a no-op. Widening both callers would reintroduce the
    routine prompt the worktree-column fix removed."""
    assert _run(
        "git checkout -- tracked.txt", monkeypatch, capsys, cwd=str(staged_only)
    ) is None


def test_a_forced_checkout_on_a_conflicted_tree_prompts(repo, monkeypatch, capsys):
    """Unmerged `UD` has `D` in the worktree column and was classified safe, so
    a forced checkout threw away the conflict resolution silently. The work in a
    conflicted file exists in no commit and no reflog."""
    _git(repo, "checkout", "-q", "-b", "side")
    (repo / "tracked.txt").write_text("side change\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "side")
    _git(repo, "checkout", "-q", "main")
    (repo / "tracked.txt").unlink()
    _git(repo, "commit", "-qam", "delete on main")
    merge = subprocess.run(
        ["git", "-C", str(repo), "merge", "side"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert merge.returncode != 0, "expected a modify/delete conflict"
    (repo / "tracked.txt").write_text("HOURS OF RESOLUTION WORK\n", encoding="utf-8")
    payload = _run("git checkout -f", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None, _git_status(repo)
    assert "FORCED checkout or switch" in _reason(payload)


def _git_status(repo: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout


@pytest.mark.parametrize(
    "porcelain,expected",
    [
        ("?? new.txt", "untracked"),
        ("!! ign.txt", "ignored"),
        (" M a.txt", "worktree"),
        ("MM a.txt", "worktree"),
        ("M  a.txt", "index"),
        ("A  a.txt", "index"),
        ("MD a.txt", "index"),
        (" D a.txt", "safe"),
        ("R  a -> b", "index"),
        ("UD a.txt", "worktree"),
        ("UU a.txt", "worktree"),
        ("DD a.txt", "worktree"),
        ("AA a.txt", "worktree"),
        ("DU a.txt", "worktree"),
    ],
)
def test_the_porcelain_classification(porcelain, expected):
    """The table, so a change to one state cannot silently move another. `MD`
    is the one worth reading twice: deleted in the worktree (so a pathed
    checkout restores it) but STAGED-modified, so a forced one loses that."""
    assert discards._line_kind(porcelain) == expected


# --- git switch is matched only in its forced form --------------------------- #


@pytest.mark.parametrize(
    "command", ["git switch -c docs", "git switch --create docs", "git switch -C docs"]
)
def test_creating_a_branch_by_switch_never_prompts(command, repo, monkeypatch, capsys):
    """`_VALUE_OPTS` carries `-b`/`-B` for checkout but not switch's `-c`/`-C`,
    so the branch name reached the probe as a pathspec and `git switch -c docs`
    prompted whenever a `docs/` path was dirty. A bare switch refuses on
    conflict, so every path it contributes is pure false-positive surface --
    which the module docstring already claimed was handled. (`-C` over an
    EXISTING branch holding unique commits does ask; `docs` does not exist.)"""
    (repo / "docs").mkdir()
    (repo / "docs" / "x.md").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "docs/x.md")
    _git(repo, "commit", "-qm", "docs")
    (repo / "docs" / "x.md").write_text("a\nb\n", encoding="utf-8")
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


# --- the last separator position ---------------------------------------------- #
# `_SEP` was introduced to stop a backslash continuation being a silent bypass,
# and was applied at every position EXCEPT inside `GIT_GLOBAL_OPTS`, which kept
# a plain `\s+`. That one omission disarmed every rule in this file at once --
# force-push and `reset --hard` included, neither of which this change is about.
# Verified in a real shell: `git -C <repo> \`+newline+`status --porcelain`
# exits 0 with correct output, so the shape really runs.


@pytest.mark.parametrize(
    "command,expected",
    [
        ("git -C . \\\ncheckout -f", "FORCED checkout or switch"),
        # The continuation BETWEEN a global option and its value, which is a
        # different separator position inside the same blob. Without this row a
        # mutation reverting only the `-[cC]` separator survives every case
        # above, because those all continue AFTER the option-value pair.
        ("git -C \\\n. checkout -f", "FORCED checkout or switch"),
        ("git --git-dir \\\n.git push --force origin f", "force-push"),
        ("git -C . \\\npush --force origin f", "force-push"),
        ("git -C . \\\nreset --hard", "reset --hard"),
        ("git --no-pager \\\nreset --hard", "reset --hard"),
        ("git -c core.x=y \\\nclean -fdx", "git clean"),
        ("git --git-dir .git \\\nbranch -D feature/x", "force-delete"),
    ],
)
def test_a_continuation_after_a_global_option_does_not_disarm_a_rule(
    command, expected, dirty, monkeypatch, capsys
):
    (dirty / "junk.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(command, monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert expected in _reason(payload)


def test_a_bare_newline_after_a_global_option_is_still_a_command_boundary(
    dirty, monkeypatch, capsys
):
    """The same plain `\\s+` was wrong in BOTH directions: it also matched a bare
    newline, so a global option on one line and a subcommand word on the next
    read as ONE command. `_SEP` fixes both, and this pins the direction that is
    easy to lose while fixing the other.

    The command is synthetic, and every part of its shape is load-bearing. The
    newline must sit IMMEDIATELY after the global options, and the next line must
    start with the bare subcommand word. Two earlier cuts were vacuous and each
    passed against the bug it was written to catch:

      git -c x=y status\\ngit push origin f   -- line 2 matches on its own merits
      git -c x=y status\\npush --force …      -- `status` sits between the options
                                                and the newline, so `push` never
                                                lines up under either separator

    Only with the options abutting the newline does the option-consuming blob
    have to cross it, which is the thing being pinned."""
    assert _run(
        "git -c core.x=y\npush --force origin f",
        monkeypatch, capsys, cwd=str(dirty),
    ) is None
