"""Tests for `ask-destructive-git.py`: the history rules (rebase, branch reset, merging switch, rebasing pull), their probes and the shared probe budget. One of the files split from `test_ask_destructive_git.py`; helpers are in `ask_destructive_git_harness.py`."""

from __future__ import annotations
from ask_destructive_git_harness import SHIPPED_GIT_TIMEOUT, SHIPPED_PROBE_BUDGET, _commit_off, _completed, _git, _history_probe, _reason, _run, _sha, _shell_path, history, hook, windows_only  # noqa: F401
import io
import json
import os
import subprocess
import sys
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
import _destructive_git_common as common  # noqa: E402
import _destructive_git_probes as gitprobes  # noqa: E402
import _destructive_git_reasons as reasons  # noqa: E402


# --- git rebase ----------------------------------------------------------------


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        "git rebase main",
        "git rebase -i main",
        "git rebase --interactive main",
        "git rebase --onto main main~1",
        "git rebase --ont main main~1",
        "git rebase --root",
        "git rebase --ro",
        "git rebase main feat",
        "git rebase -x 'make test' main",
        "git rebase --exec true main",
        "git rebase -s ort -X theirs main",
        "git rebase --strategy ort main",
        "git rebase --strategy-option theirs main",
        "git rebase --whitespace fix main",
        "git rebase --empty drop main",
        "git rebase -C 3 main",
        "git rebase -xtrue main",
        "git rebase -Sx main",
        'git rebase "main"',
        # `-` is git's `@{-1}`, here `lonely`: every commit of feat moves.
        "git rebase -",
        "git rebase 2> err.log main",
        "git rebase main 2>/dev/null",
        "git rebase main > rebase.log",
        "git rebase main # onto the new base",
        "(git rebase main)",
        "git rebase \\\n  main",
        "git -c core.editor=true rebase main",
        "git -C . rebase main",
        "git fetch && git rebase main",
        "git rebase --continue && git rebase main",
    ],
)
def test_a_rebase_of_a_pushed_commit_asks(command, history, monkeypatch, capsys):
    """`main..feat` holds f1, which is on `origin/feat`: rewriting it needs a
    force-push and leaves anyone who fetched it with duplicates."""
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "rewrites commits already on a remote-tracking branch" in _reason(payload)


def test_a_rebase_asks_from_another_directory_through_dash_c(
    history, tmp_path, monkeypatch, capsys
):
    """The probe runs where `-C` points, not at the hook's cwd -- here a
    directory that is not a repository at all."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    payload = _run(f"git -C {history} rebase main", monkeypatch, capsys, cwd=str(elsewhere))
    assert payload is not None
    assert reasons.REBASE_REASON in _reason(payload)


def test_a_rebase_of_a_branch_pushed_without_an_upstream_asks(
    history, monkeypatch, capsys
):
    """Published means on ANY remote-tracking branch, not only the upstream: a
    branch pushed without `-u` has no upstream and is published all the same."""
    _git(history, "branch", "-q", "--unset-upstream", "feat")
    payload = _run("git rebase main", monkeypatch, capsys, cwd=str(history))
    assert payload is not None
    assert reasons.REBASE_REASON in _reason(payload)


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        # Onto its own upstream: only f2, which is local, is rewritten.
        "git rebase",
        "git rebase origin/feat",
        "git rebase origin/feat feat",
        # A local-only branch onto a fresh base: routine.
        "git rebase main uniq",
        "git rebase --onto main~1 main uniq",
        "git rebase --root lonely",
        # Forced, so they reach the counts: only f2 / u1, which are local.
        "git rebase -f origin/feat",
        "git rebase --no-ff origin/feat",
        "git rebase -i origin/feat",
    ],
)
def test_a_rebase_of_local_commits_stays_silent(command, history, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        "git rebase --continue",
        "git rebase --abort",
        "git rebase --skip",
        "git rebase --quit",
        "git rebase --edit-todo",
        "git rebase --show-current-patch",
        "git rebase --con",
        "git rebase --ab",
        "git rebase --sk",
        "git -C . rebase --abort",
    ],
)
def test_an_action_on_a_rebase_under_way_stays_silent(
    command, history, monkeypatch, capsys
):
    """These act on the rebase already running and rewrite nothing new. The
    probe would otherwise count `@{upstream}..HEAD` and could ask."""
    calls = _history_probe(monkeypatch)
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command
    assert calls == [], calls


def test_a_rebase_with_no_upstream_stays_silent(history, monkeypatch, capsys):
    """`uniq` has no upstream, so a bare `git rebase` is refused by git and the
    probe's `@{upstream}` is refused the same way."""
    _git(history, "switch", "-q", "uniq")
    assert _run("git rebase", monkeypatch, capsys, cwd=str(history)) is None


def test_a_rebase_on_a_dirty_tree_of_local_commits_stays_silent(
    history, monkeypatch, capsys
):
    """git refuses a rebase over unstaged or staged changes itself, and
    `--autostash` keeps them in the stash when the re-apply conflicts
    (measured, git 2.43), so a dirty tree alone loses nothing."""
    (history / "f2.txt").write_text("edited\n", encoding="utf-8")
    _git(history, "add", "f2.txt")
    (history / "tracked.txt").write_text("edited\n", encoding="utf-8")
    for command in ("git rebase origin/feat", "git rebase --autostash origin/feat"):
        assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


@pytest.mark.parametrize(
    "command",
    ["GIT_DIR=/x/.git git rebase main", "git --git-dir=/x/.git rebase main"],
)
def test_a_rebase_whose_repository_cannot_be_named_stays_silent(
    command, history, monkeypatch, capsys
):
    """Unlike the stash check, which asks: no probe failed here, there was no
    repository to probe."""
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


# requirement: git-guards / A git check that could not run asks first
@pytest.mark.parametrize("directory", ["gone", '"$REPO"', "~/repo", "/c/no/such/repo"])
@pytest.mark.parametrize(
    "rest",
    ["rebase main", "pull --rebase origin main", "switch -C uniq", "checkout -B uniq", "switch -m main"],
)
def test_a_history_check_in_a_directory_that_is_not_there_asks(
    rest, directory, history, monkeypatch, capsys
):
    """git exits 128 for a missing directory, as for a repository it refuses, but
    the shell may resolve a path this hook cannot, or create it first, so it is
    no answer. The prompt names the directory."""
    payload = _run(f"git -C {directory} {rest}", monkeypatch, capsys, cwd=str(history))
    assert payload is not None, rest
    reason = _reason(payload)
    assert reasons.HISTORY_UNCHECKED_REASON in reason
    assert gitprobes._NO_DIRECTORY in reason and Path(directory.strip('"')).name in reason


# requirement: git-guards / A git check that could not run asks first
@pytest.mark.parametrize(
    "target",
    ['-C "$REPO/.."', "-C $REPO/..", "-C $REPO/../..", "-C ~/..", '-C "$A" -C ..', '-C .. -C "$A" -C ..',
     "-C `pwd`/..", '-C "."/$A/..', "-C '$REPO/..'"],
)
@pytest.mark.parametrize(
    "rest,unchecked",
    [
        ("rebase main", "HISTORY_UNCHECKED_REASON"),
        ("clean -fd", "UNCHECKED_REASON"),
        ("checkout -- tracked.txt", "UNCHECKED_REASON"),
        ("stash", "STASH_UNCHECKED_REASON"),
    ],
)
def test_a_dash_c_only_the_shell_can_work_out_asks(
    rest, unchecked, target, history, monkeypatch, capsys
):
    """Joined and normalised, each of these is a directory that exists (the
    hook's own, or its parent), so the hook probed that and was silent. git is
    not run at all: whatever it said would be about another directory."""
    _git(history, "switch", "-q", "uniq")  # nothing at stake where the hook is
    calls = _history_probe(monkeypatch)
    payload = _run(f"git {target} {rest}", monkeypatch, capsys, cwd=str(history))
    assert payload is not None, (target, rest)
    reason = _reason(payload)
    assert getattr(reasons, unchecked) in reason and gitprobes._NO_DIRECTORY in reason
    assert calls == [], calls


# requirement: git-guards / A directory only the shell can work out asks first
@pytest.mark.parametrize(
    "target", ["-C sub*/..", "-C ?ub/..", "-C [s]ub/..", "-C .. -C re*", '-C "."/s*/..']
)
def test_a_glob_in_a_dash_c_asks(target, history, monkeypatch, capsys):
    """The shell picks the directory. Joined and normalised, `sub*/..` is the
    hook's own directory, which exists and has nothing at stake."""
    calls = _history_probe(monkeypatch)
    payload = _run(f"git {target} clean -fd", monkeypatch, capsys, cwd=str(history))
    assert payload is not None, target
    assert reasons.UNCHECKED_REASON in _reason(payload) and gitprobes._NO_DIRECTORY in _reason(payload)
    assert calls == [], calls


# requirement: git-guards / A directory only the shell can work out asks first
@pytest.mark.parametrize(
    "command",
    [
        'git -C "%REPO%/.." clean -fd',
        "git -C %REPO%/.. clean -fd",
        "git -C %REPO:a=b%/.. clean -fd",
        'cmd /c "git -C %REPO%/.. clean -fd"',
        "git -C %ProgramFiles(x86)%/.. clean -fd",
        'for /d %i in (*) do git -C "%i/.." clean -fd',
    ],
)
def test_a_cmd_variable_in_a_dash_c_asks_on_windows(command, history, monkeypatch, capsys):
    """cmd expands `%NAME%`, inside quotes too; no other platform has cmd."""
    calls = _history_probe(monkeypatch)
    monkeypatch.setattr(common, "_WINDOWS", True)
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert reasons.UNCHECKED_REASON in _reason(payload) and gitprobes._NO_DIRECTORY in _reason(payload)
    assert calls == [], calls


@pytest.mark.parametrize(
    "word,windows,expected",
    [
        ("$REPO/..", False, True), ("`pwd`/..", False, True), ("~/x", False, True), ('"~/x"', False, True),
        ("a*/..", False, True), ("a?", False, True), ("[ab]", False, True), ('"/x/"*', False, True),
        # A quoted glob is literal text to every shell.
        ('"app/[id]"', True, False), ("'a*'", True, False), ("a~b", True, False),
        ("%REPO%/..", True, True), ('"%REPO%/.."', True, True), ("%REPO%/..", False, False),
        # Not a variable: a lone percent sign, and percent-encoded text.
        # A cmd loop variable.
        ("%i/..", True, True), ("%%i", True, True), ('"%~dpi"', True, True), ("%i/..", False, False),
        ("50%", True, False), ("a%2Fb", True, False), ("100%ab/..", True, False), ("feature%2Ffoo%2Fbar", True, False), ("a%20b%20c", True, False),
    ],
)
def test_which_dash_c_words_only_the_shell_can_work_out(word, windows, expected, monkeypatch):
    monkeypatch.setattr(common, "_WINDOWS", windows)
    assert common._shell_only(word) is expected


@pytest.mark.parametrize(
    "target",
    ["-C .", '-C "."', "-C .. -C repo", "-C sub/..", "-C 'a~b'", '-C "a[1]/.."', "-C 100%/..", "-C a%2Fb%2Fc/.."],
)
def test_a_plain_dash_c_to_an_existing_directory_does_not_ask(target, history, monkeypatch, capsys):
    for name in ("sub", "a~b", "a[1]", "100%", "a%2Fb%2Fc"):
        (history / name).mkdir()
    for rest in ("rebase origin/feat", "clean -fd", "checkout -- tracked.txt", "stash"):
        assert _run(f"git {target} {rest}", monkeypatch, capsys, cwd=str(history)) is None, rest


# requirement: git-guards / A Git Bash drive path is checked where it points
@windows_only
@pytest.mark.parametrize("prefix", ["", "/cygdrive"], ids=["git-bash", "cygwin"])
@pytest.mark.parametrize(
    "command,expected",
    [
        ("git -C {repo} rebase main", "REBASE_REASON"),
        ('git -C "{repo}" pull --rebase origin main', "REBASE_REASON"),
        ("git -C {parent} -C repo switch -C uniq", "BRANCH_RESET_REASON"),
        ("git -C {repo} checkout -- tracked.txt", "DISCARD_REASON"),
        # Nothing at stake there: the prompt this translation removes.
        ("git -C {repo} rebase origin/feat", None),
        ("git -C {repo} checkout main", None),
        ("git -C {repo} pull origin main", None),
        ("git -C {repo} clean -fd", None),
        ("git -C {repo} stash", None),
    ],
)
def test_a_git_bash_drive_path_is_probed_where_it_points(
    command, expected, prefix, history, tmp_path, monkeypatch, capsys
):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    if expected == "DISCARD_REASON":
        (history / "tracked.txt").write_text("edited\n", encoding="utf-8")
    command = command.format(
        repo=_shell_path(history, prefix), parent=_shell_path(history.parent, prefix)
    )
    payload = _run(command, monkeypatch, capsys, cwd=str(elsewhere))
    if expected is None:
        assert payload is None, command
    else:
        reason = _reason(payload)
        assert getattr(reasons, expected) in reason and "COULD NOT BE RUN" not in reason


# requirement: git-guards / A Git Bash drive path is checked where it points
@windows_only
def test_a_drive_path_that_maps_nowhere_still_asks(history, monkeypatch, capsys):
    unused = next(d for d in "zyxwvutsrqponmlkji" if not os.path.isdir(d + ":/"))
    reason = _reason(_run(
        f"git -C /{unused}/no/such/repo rebase main", monkeypatch, capsys, cwd=str(history)
    ))
    assert reasons.HISTORY_UNCHECKED_REASON in reason and gitprobes._NO_DIRECTORY in reason
    assert "may be created earlier in the same command" in reason


@pytest.mark.parametrize(
    "path,present,windows,expected",
    [
        ("/c/x", {"C:/x"}, True, "C:/x"),
        ("/C/x", {"C:/x"}, True, "C:/x"),
        ("/c", {"C:/"}, True, "C:/"),
        ("/cygdrive/d/x", {"D:/x"}, True, "D:/x"),
        # As given wins when it is there.
        ("/c/x", {"/c/x", "C:/x"}, True, "/c/x"),
        ("/c/x", set(), True, "/c/x"),
        # Not a drive path.
        ("/cc/x", {"C:/x", "CC:/x"}, True, "/cc/x"),
        ("c/x", {"C:/x"}, True, "c/x"),
        ("/tmp/x", {"T:/x"}, True, "/tmp/x"),
        # Elsewhere `/c/x` is an ordinary path.
        ("/c/x", {"C:/x"}, False, "/c/x"),
    ],
)
@pytest.mark.parametrize("file", [False, True], ids=["directory", "file"])
def test_drive_path_translates_only_to_a_path_that_is_there(
    path, present, windows, expected, file, monkeypatch
):
    """The helper on any platform: `present` is every path that exists, all of
    them directories for a `-C` value and files for an operand."""
    monkeypatch.setattr(common, "_WINDOWS", windows)
    monkeypatch.setattr(common, "os", types.SimpleNamespace(path=types.SimpleNamespace(
        isdir=lambda p: not file and p in present, lexists=lambda p: file and p in present,
        join=lambda base, p: p,
    )))
    assert common._drive_path("base", path, file=file) == expected


@pytest.mark.parametrize(
    "operands,windows,expected",
    [
        (["f.txt", "/c/x"], True, (["f.txt", "C:/x"], [])),
        (["f.txt", "/c/gone", "/cygdrive/z/g"], True, (["f.txt"], ["/c/gone", "/cygdrive/z/g"])),
        (["/d/as-given"], True, (["/d/as-given"], [])),
        (["gone.txt", "../gone", "C:/gone"], True, (["gone.txt", "../gone", "C:/gone"], [])),
        # Another Git Bash mount: the hook does not know where it points.
        (["f.txt", "/tmp/gone", "/tmp/there"], True, (["f.txt", "/tmp/there"], ["/tmp/gone"])),
        (["/tmp/gone"], False, (["/tmp/gone"], [])),
        (["/c/x", "/c/gone"], False, (["/c/x", "/c/gone"], [])),
        ([], True, ([], [])),
    ],
)
def test_operands_are_translated_or_reported_as_not_found(operands, windows, expected, monkeypatch):
    present = {"C:/x", "/d/as-given", "/tmp/there"}
    monkeypatch.setattr(common, "_WINDOWS", windows)
    monkeypatch.setattr(common, "os", types.SimpleNamespace(path=types.SimpleNamespace(
        lexists=present.__contains__, join=lambda base, p: p,
    )))
    assert common._probe_paths("base", operands) == expected


# requirement: git-guards / A file under another Git Bash mount asks first
@pytest.mark.parametrize("rest", ["checkout --", "restore", "clean -fd"])
def test_a_file_under_another_git_bash_mount_asks_on_windows(rest, history, monkeypatch, capsys):
    calls = _history_probe(monkeypatch)
    monkeypatch.setattr(common, "_WINDOWS", True)
    lost = "/no-such-mount/repo/f.txt"
    reason = _reason(_run(f"git {rest} {lost}", monkeypatch, capsys, cwd=str(history)))
    assert reasons.UNCHECKED_REASON + " (why: " + gitprobes._NO_PATH + lost in reason
    assert calls == [], calls


def test_a_rebase_outside_a_repository_stays_silent(tmp_path, monkeypatch, capsys):
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    assert _run("git rebase main", monkeypatch, capsys, cwd=str(plain)) is None


def test_a_rebase_quoted_in_prose_stays_silent(history, monkeypatch, capsys):
    assert _run(
        'git commit -m "then git rebase main"', monkeypatch, capsys, cwd=str(history)
    ) is None


# --- git switch -C / git checkout -B ---------------------------------------------


# requirement: git-guards / A branch reset that would orphan commits asks first
@pytest.mark.parametrize(
    "command",
    [
        "git switch -C uniq",
        "git switch -C uniq main~1",
        "git switch --force-create uniq",
        "git switch --force-create=uniq",
        "git switch --force- uniq",
        "git switch -Cuniq",
        "git switch -fC uniq",
        "git checkout -B uniq",
        "git checkout -B uniq main~1",
        "git checkout -fB uniq",
        "git checkout -Buniq",
        "git switch -C uniq -t origin/feat",
        "git switch -C uniq --conflict diff3",
        "git -C . switch -C uniq",
        "git -c core.x=y checkout -B uniq",
        "git status && git switch -C uniq",
        "git switch -C \\\n  uniq",
    ],
)
def test_a_reset_of_a_branch_with_unique_commits_asks(
    command, history, monkeypatch, capsys
):
    """u1 is on `uniq` and nowhere else: resetting `uniq` to HEAD (feat) or to
    main~1 orphans it, and git does it without a word (measured)."""
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "orphans them" in _reason(payload)


# requirement: git-guards / A branch reset that would orphan commits asks first
@pytest.mark.parametrize(
    "command",
    [
        # A new branch: nothing to lose.
        "git switch -C brand-new",
        "git checkout -B brand-new main",
        # Onto a start point that already holds every commit of the branch.
        "git switch -C uniq uniq",
        "git checkout -B main origin/main",
        # The current branch onto HEAD, its own tip.
        "git switch -C feat",
        # `-c` takes the rest of the cluster: this creates a branch named `C`.
        "git switch -cC uniq",
        "git switch -c uniq2",
        "git checkout -b uniq2",
        # A bare switch: git refuses on conflict and moves no ref.
        "git switch uniq",
        "git checkout uniq",
        # Out of scope, named in the module docstring.
        "git branch -f uniq main",
    ],
)
def test_a_branch_change_that_orphans_nothing_stays_silent(
    command, history, monkeypatch, capsys
):
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


def test_a_reset_whose_commits_are_on_another_branch_stays_silent(
    history, monkeypatch, capsys
):
    """Reachable from another branch means nothing is orphaned."""
    _git(history, "branch", "keep", "uniq")
    assert _run("git switch -C uniq", monkeypatch, capsys, cwd=str(history)) is None


# --- merging switch ----------------------------------------------------------


@pytest.fixture
def staged(history: Path) -> Path:
    """`history` with a staged change to `tracked.txt`."""
    (history / "tracked.txt").write_text("staged\n", encoding="utf-8")
    _git(history, "add", "tracked.txt")
    return history


# requirement: git-guards / A merging branch change over staged work asks first
@pytest.mark.parametrize(
    "command",
    [
        "git switch -m main",
        "git switch --merge main",
        "git switch --m main",
        "git switch --conflict=diff3 main",
        "git switch -qm main",
        "git checkout -m main",
        "git checkout --merge main",
        "git checkout --conflict=zdiff3 main",
        "git checkout --c=merge main",
        "git -C . switch -m main",
        "git -c core.x=y checkout -m main",
        "git status && git switch -m main",
        "git switch -m \\\n  main",
    ],
)
def test_a_merging_switch_over_staged_work_asks(command, staged, monkeypatch, capsys):
    """git-checkout(1): 'When switching branches with --merge, staged changes
    may be lost.' git 2.43 refuses that case itself (measured); older git does
    not, so the guard asks."""
    payload = _run(command, monkeypatch, capsys, cwd=str(staged))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "merging branch change" in _reason(payload)


def test_a_merging_switch_over_unstaged_work_stays_silent(history, monkeypatch, capsys):
    """An unstaged change survives a conflicted merge switch, in the conflict
    markers and as index stage 3 (measured), so nothing is lost."""
    (history / "tracked.txt").write_text("unstaged\n", encoding="utf-8")
    for command in ("git switch -m main", "git checkout --merge main"):
        assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


# requirement: git-guards / A merging branch change over staged work asks first
@pytest.mark.parametrize(
    "command",
    [
        # Not a merging switch.
        "git switch main",
        "git checkout main",
        # `-b`/`-c` take the rest of the cluster: a branch named `mainline`.
        # All letters, so `_SHORT_CLUSTER` reads it as a cluster; a digit
        # (`-bmain2`) would keep the walk from ever seeing the `m`.
        "git checkout -bmainline",
        "git switch -cmainline",
        # The path form re-creates a conflict; the discard check owns it.
        "git checkout -m -- tracked.txt",
        # `-m` belongs to rebase here, and means something else.
        "git rebase -m origin/feat",
    ],
)
def test_a_non_merging_branch_change_over_staged_work_stays_silent(
    command, staged, monkeypatch, capsys
):
    payload = _run(command, monkeypatch, capsys, cwd=str(staged))
    assert payload is None or "merging branch change" not in _reason(payload), command


def test_a_merging_switch_on_a_clean_tree_stays_silent(history, monkeypatch, capsys):
    assert _run("git switch -m main", monkeypatch, capsys, cwd=str(history)) is None


def test_an_untracked_file_is_not_staged_work(history, monkeypatch, capsys):
    """`??` has `?` in column X, so the probe leaves untracked files out."""
    (history / "new.txt").write_text("untracked\n", encoding="utf-8")
    assert _run("git switch -m main", monkeypatch, capsys, cwd=str(history)) is None


# --- shared behaviour: override, probes that cannot run, budget --------------------------


@pytest.mark.parametrize(
    "command,fixture",
    [
        ("git rebase main", "history"),
        ("git switch -C uniq", "history"),
        ("git switch -m main", "staged"),
    ],
)
def test_allow_destructive_git_silences_the_history_checks(
    command, fixture, request, monkeypatch, capsys
):
    directory = request.getfixturevalue(fixture)
    monkeypatch.setenv("ALLOW_DESTRUCTIVE_GIT", "1")
    monkeypatch.setattr(
        sys, "stdin",
        io.StringIO(json.dumps({"tool_input": {"command": command}, "cwd": str(directory)})),
    )
    assert hook.main() == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == ""
    assert "DISABLED" in captured.err


def test_allow_pr_merge_does_not_silence_a_rebase(history, monkeypatch, capsys):
    monkeypatch.setenv("ALLOW_PR_MERGE", "1")
    payload = _run("git rebase main", monkeypatch, capsys, cwd=str(history))
    assert payload is not None
    assert "ALLOW_DESTRUCTIVE_GIT" in _reason(payload)


def test_all_three_reasons_are_reported_together(staged, monkeypatch, capsys):
    reason = _reason(_run(
        "git rebase main && git switch -C uniq && git switch -m main",
        monkeypatch, capsys, cwd=str(staged),
    ))
    for expected in (reasons.REBASE_REASON, reasons.BRANCH_RESET_REASON, reasons.MERGE_SWITCH_REASON):
        assert reason.count(expected) == 1, expected


def test_each_history_reason_is_reported_once(staged, monkeypatch, capsys):
    reason = _reason(_run(
        "git rebase main && git rebase --root && git switch -C uniq"
        " && git checkout -B uniq && git switch -m main && git checkout -m main",
        monkeypatch, capsys, cwd=str(staged),
    ))
    for expected in (reasons.REBASE_REASON, reasons.BRANCH_RESET_REASON, reasons.MERGE_SWITCH_REASON):
        assert reason.count(expected) == 1, expected


def test_a_history_reason_adds_to_the_earlier_ones(history, monkeypatch, capsys):
    reason = _reason(_run(
        "git push --force origin x && git rebase main", monkeypatch, capsys, cwd=str(history)
    ))
    assert "force-push" in reason and reasons.REBASE_REASON in reason


@pytest.mark.parametrize(
    "command,expected",
    [
        ("git --git-dir=/x/.git rebase main && git switch -C uniq", "BRANCH_RESET_REASON"),
        ("git rebase main && git --git-dir=/x/.git switch -C uniq", "REBASE_REASON"),
        ("git --git-dir=/x/.git pull --rebase origin main && git switch -C uniq",
         "BRANCH_RESET_REASON"),
    ],
)
def test_an_unnamed_repository_skips_only_its_own_invocation(
    command, expected, history, monkeypatch, capsys
):
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert getattr(reasons, expected) in _reason(payload)


def test_run_git_passes_a_shorter_timeout_through(monkeypatch):
    """The history probes depend on it: without it every call gets 3s and the
    hook's shared deadline (its declared `HOOK_WORST_CASE_SECONDS`) is no longer true."""
    import _dispatch_lib

    seen: list = []
    monkeypatch.setattr(
        _dispatch_lib.subprocess, "run", lambda *a, **kw: seen.append(kw["timeout"])
    )
    _dispatch_lib.run_git(".", ["status"], timeout=0.5)
    _dispatch_lib.run_git(".", ["status"])
    assert seen == [0.5, _dispatch_lib.GIT_TIMEOUT_SECONDS]


def test_a_history_reason_keeps_the_merge_prompt_last(history, monkeypatch, capsys):
    """`main()` relies on the merge reason being appended last."""
    found = hook._reasons("gh pr merge 3 && git rebase main", str(history))
    assert found == [reasons.REBASE_REASON, reasons.MERGE_REASON]


# requirement: git-guards / A git check that could not run asks first
@pytest.mark.parametrize(
    "error",
    [
        subprocess.TimeoutExpired(["git"], 3),
        FileNotFoundError("git"),
    ],
    ids=["timeout", "git-missing"],
)
@pytest.mark.parametrize(
    "command",
    [
        "git rebase main",
        # Silent when the probes run: the guard cannot know that here.
        "git rebase origin/feat",
        "git rebase",
        "git switch -C uniq",
        "git checkout -B brand-new",
        "git switch -m main",
        "git pull --rebase origin main",
        "git pull origin main",
    ],
)
def test_a_history_probe_that_cannot_run_asks(command, error, history, monkeypatch, capsys):
    """Not looking is not evidence that nothing is at stake: on a loaded machine
    these probes time out, and silence then let a rebase of pushed commits
    through as if it had been checked. The reason says the check did not run and
    why, and claims no finding."""
    import _dispatch_lib

    def fail(*args, **kwargs):
        raise error

    # What `run_git` calls, so its own handling of both errors is covered too.
    monkeypatch.setattr(_dispatch_lib, "subprocess", types.SimpleNamespace(
        run=fail, SubprocessError=subprocess.SubprocessError,
    ))
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, f"expected an ask for: {command!r}"
    reason = _reason(payload)
    assert reasons.HISTORY_UNCHECKED_REASON in reason
    assert gitprobes._NO_ANSWER in reason
    for finding in (reasons.REBASE_REASON, reasons.BRANCH_RESET_REASON, reasons.MERGE_SWITCH_REASON):
        assert finding not in reason


@pytest.mark.parametrize(
    "command,fixture",
    [
        ("git rebase main", "history"),
        ("git rebase", "history"),
        ("git pull origin main", "history"),
        ("git switch -C uniq", "history"),
        ("git switch -m main", "staged"),
    ],
)
def test_whichever_history_probe_cannot_run_the_guard_asks(
    command, fixture, request, monkeypatch, capsys
):
    """Each probe has its own return path, so each is failed in turn while git
    answers the others for real."""
    directory = str(request.getfixturevalue(fixture))
    _git(Path(directory), "config", "pull.rebase", "true")
    real = gitprobes._run_git
    calls = _history_probe(monkeypatch)
    _run(command, monkeypatch, capsys, cwd=directory)
    total = len(calls)
    assert total, "non-vacuity: this command is probed"
    for failing in range(total):
        seen: list = []

        def run(cwd, args, timeout=None):
            seen.append(args)
            return None if len(seen) == failing + 1 else real(cwd, args, timeout=timeout)

        monkeypatch.setattr(gitprobes, "_run_git", run)
        payload = _run(command, monkeypatch, capsys, cwd=directory)
        assert payload is not None, (command, seen[failing])
        assert reasons.HISTORY_UNCHECKED_REASON in _reason(payload), (command, seen[failing])


# requirement: git-guards / A git check that could not run asks first
@pytest.mark.parametrize(
    "command",
    ["git rebase --continue", "git pull --no-rebase origin main", "git switch main", "git status"],
)
def test_a_command_that_needs_no_history_probe_stays_silent_when_git_cannot_run(
    command, history, monkeypatch, capsys
):
    """The ask is for a check that was needed and did not run, not for every git
    command on a slow machine."""
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: None)
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


@pytest.mark.parametrize(
    "command,fixture",
    [
        ("git rebase main", "history"),
        ("git switch -C uniq", "history"),
        ("git switch -m main", "staged"),
    ],
)
def test_a_history_probe_that_git_refuses_stays_silent(
    command, fixture, request, monkeypatch, capsys
):
    directory = request.getfixturevalue(fixture)
    monkeypatch.setattr(
        gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(128, "9\n")
    )
    assert _run(command, monkeypatch, capsys, cwd=str(directory)) is None


def test_a_raise_in_the_history_check_keeps_the_other_guards_and_says_so(
    history, monkeypatch, capsys
):
    def boom(*args, **kwargs):
        raise RuntimeError("history exploded")

    monkeypatch.setattr(gitprobes, "_rebase_range", boom)
    monkeypatch.setattr(
        sys, "stdin",
        io.StringIO(json.dumps({
            "tool_input": {"command": "git push --force origin x && git rebase main"},
            "cwd": str(history),
        })),
    )
    assert hook.main() == 0
    captured = capsys.readouterr()
    reason = _reason(json.loads(captured.out))
    assert "force-push" in reason
    assert reasons.REBASE_REASON not in reason
    assert reasons.HISTORY_UNCHECKED_REASON in reason
    assert "the check raised RuntimeError" in reason
    assert "the rebase and branch-change check raised RuntimeError" in captured.err


def test_a_raise_after_a_history_reason_keeps_that_reason(history, monkeypatch, capsys):
    """The real raising site, with nothing patched: a NUL in a `-C` value makes
    the second command's probe raise after the first one's rebase was found."""
    reason = _reason(_run(
        "git rebase main && git -C a\u0000b switch -m main", monkeypatch, capsys, cwd=str(history)
    ))
    assert reasons.REBASE_REASON in reason
    assert reasons.HISTORY_UNCHECKED_REASON in reason and "the check raised ValueError" in reason


def test_the_history_probes_share_the_hook_budget(history, monkeypatch, capsys):
    """The hook's declared `HOOK_WORST_CASE_SECONDS` stays true only if
    these probes spend what the four earlier ones left: each gets at most
    `GIT_TIMEOUT_SECONDS`, and less as the deadline nears."""
    import _dispatch_lib

    assert SHIPPED_PROBE_BUDGET == hook.HOOK_WORST_CASE_SECONDS
    monkeypatch.setattr(gitprobes, "_PROBE_BUDGET_SECONDS", SHIPPED_PROBE_BUDGET)
    monkeypatch.setattr(gitprobes, "GIT_TIMEOUT_SECONDS", SHIPPED_GIT_TIMEOUT)
    # `_reasons` reads the clock once, then each probe once: two rev-parses, the
    # ancestry check, and the first rev-list, after which the 6s are spent.
    clock = iter([100.0, 100.0, 103.5, 104.0, 105.0, 106.5])
    # The hook's and the probes' own `time` only, one clock for both; patching
    # the shared module would reach pytest.
    fake = types.SimpleNamespace(monotonic=lambda: next(clock))
    monkeypatch.setattr(hook, "time", fake)
    monkeypatch.setattr(gitprobes, "time", fake)
    calls = _history_probe(monkeypatch)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool_input": {"command": "git rebase main"}, "cwd": str(history)}
    )))
    assert hook.main() == 0
    reason = _reason(json.loads(capsys.readouterr().out))
    # The library's constant, not the hook's own name for it.
    assert [t for _, t in calls] == [_dispatch_lib.GIT_TIMEOUT_SECONDS, 2.5, 2.0, 1.0], calls
    # The second count never started, so whether f1 is pushed is not known.
    assert reasons.HISTORY_UNCHECKED_REASON in reason
    assert gitprobes._BUDGET_SPENT in reason
    assert reasons.REBASE_REASON not in reason


def test_no_history_probe_starts_once_the_budget_is_spent(history, monkeypatch, capsys):
    monkeypatch.setattr(gitprobes, "_PROBE_BUDGET_SECONDS", 0.0)
    calls = _history_probe(monkeypatch)
    reason = _reason(_run(
        "git rebase main && git switch -C uniq", monkeypatch, capsys, cwd=str(history)
    ))
    assert calls == []
    # One reason for both commands, not one each.
    assert reason.count(reasons.HISTORY_UNCHECKED_REASON) == 1
    assert gitprobes._BUDGET_SPENT in reason


def test_an_identical_history_probe_runs_once(history, monkeypatch, capsys):
    """Silent rebases, so the second is probed rather than skipped as already
    reported."""
    calls = _history_probe(monkeypatch)
    assert _run(
        "git rebase origin/feat && git -C . rebase origin/feat",
        monkeypatch, capsys, cwd=str(history),
    ) is None
    # Two rev-parses and the ancestry check, once.
    assert len(calls) == 3, calls


def test_a_rebase_probe_counts_against_the_remotes(history, monkeypatch, capsys):
    """The ask is the difference between the two counts, so both must reach git
    over the same range, the second leaving out what `--remotes` reaches."""
    calls = _history_probe(monkeypatch)
    _run("git rebase main", monkeypatch, capsys, cwd=str(history))
    head = _sha(history, "HEAD")
    main = _sha(history, "main")
    assert [args for args, _ in calls] == [
        ["rev-parse", "--verify", "--quiet", "--end-of-options", "HEAD^{commit}"],
        ["rev-parse", "--verify", "--quiet", "--end-of-options", "main^{commit}"],
        ["merge-base", "--is-ancestor", main, head],
        ["rev-list", "--count", head, "^" + main, "--"],
        ["rev-list", "--count", head, "^" + main, "--not", "--remotes", "--"],
    ]


# --- review round: no command text reaches git as an option -------------------
# `rev-list` honours `--output=<file>` and opens the file for writing. A quoted
# operand once reached it bare, so the hook truncated a file before the user was
# asked anything. Every revision now goes through `rev-parse --end-of-options`
# and only SHAs reach the other probes.


@pytest.mark.parametrize(
    "template",
    [
        'git rebase main "--output={f}"',
        "git rebase main '--output={f}'",
        'git rebase "--output={f}" main',
        'git rebase --root "--output={f}"',
        'git switch -C topic "--output={f}"',
        "git checkout -B topic '--output={f}'",
        'git switch -C "--output={f}"',
        'git switch -C uniq "--output={f}"',
        'git pull --rebase origin "--output={f}"',
        'git pull --rebase "--output={f}" main',
    ],
)
def test_a_quoted_option_never_reaches_git(template, history, tmp_path, monkeypatch, capsys):
    victim = tmp_path / "victim"
    victim.write_bytes(b"ninebytes")
    fresh = tmp_path / "fresh"
    calls = _history_probe(monkeypatch)
    for target in (victim, fresh):
        _run(template.format(f=target), monkeypatch, capsys, cwd=str(history))
    assert victim.read_bytes() == b"ninebytes"
    assert not fresh.exists()
    assert not [args for args in (a for a, _ in calls) if _reads_as_option(args, "--output")], calls


def _reads_as_option(args: list[str], option: str) -> bool:
    """True when `option` sits where git would read it as one: before any `--`
    or `--end-of-options`."""
    for arg in args:
        if arg in ("--", "--end-of-options"):
            return False
        if arg.startswith(option):
            return True
    return False


def test_every_revision_probe_ends_its_options(history, monkeypatch, capsys):
    """Only `rev-parse --end-of-options` sees command text; every other probe
    gets SHAs, `--` and options this hook wrote itself."""
    calls = _history_probe(monkeypatch)
    _run(
        "git rebase main feat && git pull --rebase origin main && git switch -C uniq main",
        monkeypatch, capsys, cwd=str(history),
    )
    assert calls
    for args, _ in calls:
        if args[0] == "rev-parse":
            assert args[:4] == ["rev-parse", "--verify", "--quiet", "--end-of-options"], args
        elif args[0] in ("rev-list", "merge-base"):
            for arg in args[1:]:
                # SHA-1 or SHA-256 object names, never command text.
                assert arg.startswith("-") or len(arg.lstrip("^")) in (40, 64), args


# --- quoted options read like their unquoted forms ---------------------------


@pytest.mark.parametrize(
    "command,fragment",
    [
        ('git rebase "-i" main', "rewrites commits already"),
        ('git rebase "--root"', "rewrites commits already"),
        ("git rebase '--onto' main main~1", "rewrites commits already"),
        ('git switch "-C" uniq', "orphans them"),
        ('git checkout "-B" uniq', "orphans them"),
    ],
)
def test_a_quoted_option_reads_like_its_unquoted_form(
    command, fragment, history, monkeypatch, capsys
):
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert fragment in _reason(payload)


def test_a_quoted_merge_flag_reads_like_its_unquoted_form(staged, monkeypatch, capsys):
    payload = _run('git switch "-m" main', monkeypatch, capsys, cwd=str(staged))
    assert payload is not None
    assert "merging branch change" in _reason(payload)


def test_a_quoted_action_is_still_an_action(history, monkeypatch, capsys):
    calls = _history_probe(monkeypatch)
    assert _run('git rebase "--continue"', monkeypatch, capsys, cwd=str(history)) is None
    assert calls == []


# --- a rebase that replays nothing -------------------------------------------


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command", ["git rebase main~1", "git rebase origin/feat", "git rebase -r main~1"]
)
def test_a_rebase_onto_an_ancestor_replays_nothing_and_stays_silent(
    command, history, monkeypatch, capsys
):
    """`main~1` is where feat forked, so git reports it up to date and moves
    nothing, though f1 is pushed."""
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


# requirement: git-guards / A rebase of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        "git rebase -f main~1",
        "git rebase --force-rebase main~1",
        "git rebase --no-ff main~1",
        "git rebase --signoff main~1",
        "git rebase --reset-author-date main~1",
        "git rebase -i main~1",
        "git rebase --interactive main~1",
        "git rebase -x true main~1",
        "git rebase --exec true main~1",
        "git rebase --onto main main~1",
        # The `=` forms: the option is read from the part before `=`.
        "git rebase --onto=main main~1",
        "git rebase --exec=true main~1",
    ],
)
def test_an_option_that_replays_an_up_to_date_branch_asks(
    command, history, monkeypatch, capsys
):
    """Measured on git 2.43: these rewrite an up-to-date branch (or hand the
    todo list, a command or a new base the chance to)."""
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, command
    assert reasons.REBASE_REASON in _reason(payload)


# --- git pull with rebase ------------------------------------------------------


# requirement: git-guards / A rebasing pull of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        # Explicit remote and branch: origin/main..HEAD holds f1, pushed.
        "git pull --rebase origin main",
        "git pull -r origin main",
        "git pull --rebase=merges origin main",
        "git pull --rebase=interactive origin main",
        "git pull --reb origin main",
        "git pull -vr origin main",
        "git pull --rebase origin refs/heads/main",
        "git pull --rebase origin main:main",
        'git pull "--rebase" origin main',
        "git -C . pull --rebase origin main",
        "git -c core.x=y pull --rebase origin main",
        "git fetch && git pull --rebase origin main",
        "git pull --rebase \\\n  origin main",
        "git pull --rebase --depth 5 origin main",
        "git pull --rebase --refmap x origin main",
        "git pull --rebase --negotiation-tip HEAD origin main",
        "git pull --rebase -s ort origin main",
        "git pull -rmerges origin main",
    ],
)
def test_a_rebasing_pull_of_a_pushed_commit_asks(command, history, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys, cwd=str(history))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert reasons.REBASE_REASON in _reason(payload)


# requirement: git-guards / A rebasing pull of pushed commits asks first
@pytest.mark.parametrize(
    "command",
    [
        # Onto its own upstream (origin/feat): only f2, unpushed, moves.
        "git pull --rebase",
        "git pull -r",
        "git pull --rebase origin",
        "git pull --rebase origin feat",
        # Not a rebase.
        "git pull origin main",
        "git pull --no-rebase origin main",
        "git pull --rebase=false origin main",
        "git pull -r --no-rebase origin main",
        "git pull -rfalse origin main",
        # `-S` owns the rest of its cluster: a key named `r`, not `-r`.
        "git pull -Sr origin main",
        # More than one branch: git refuses to rebase onto them.
        "git pull --rebase origin main feat",
        # A URL names no remote-tracking ref this hook can read.
        "git pull --rebase https://example.invalid/r.git main",
    ],
)
def test_a_pull_that_moves_no_pushed_commit_stays_silent(
    command, history, monkeypatch, capsys
):
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


def test_a_pull_rebased_by_the_pull_setting_asks(history, monkeypatch, capsys):
    _git(history, "config", "pull.rebase", "true")
    payload = _run("git pull origin main", monkeypatch, capsys, cwd=str(history))
    assert payload is not None
    assert reasons.REBASE_REASON in _reason(payload)


def test_the_branch_setting_overrides_the_pull_setting(history, monkeypatch, capsys):
    _git(history, "config", "pull.rebase", "true")
    _git(history, "config", "branch.feat.rebase", "false")
    assert _run("git pull origin main", monkeypatch, capsys, cwd=str(history)) is None
    _git(history, "config", "pull.rebase", "false")
    _git(history, "config", "branch.feat.rebase", "merges")
    assert _run("git pull origin main", monkeypatch, capsys, cwd=str(history)) is not None


def test_a_rebasing_pull_ignores_up_to_date(history, monkeypatch, capsys):
    """The fetch can move the upstream past HEAD, so an up-to-date upstream
    before it proves nothing: `main~1` is an ancestor of feat now."""
    _git(history, "update-ref", "refs/remotes/origin/base", "main~1")
    payload = _run("git pull --rebase origin base", monkeypatch, capsys, cwd=str(history))
    assert payload is not None
    assert reasons.REBASE_REASON in _reason(payload)


# --- branch reset: what counts as reachable elsewhere ---------------------------


def test_a_reset_of_commits_held_by_a_tag_stays_silent(history, monkeypatch, capsys):
    tip = _commit_off(history, "main", "t1")
    _git(history, "update-ref", "refs/heads/tagged", tip)
    _git(history, "tag", "v1", tip)
    assert _run("git switch -C tagged", monkeypatch, capsys, cwd=str(history)) is None
    _git(history, "tag", "-d", "v1")
    assert _run("git switch -C tagged", monkeypatch, capsys, cwd=str(history)) is not None


def test_a_reset_of_commits_held_by_a_remote_stays_silent(history, monkeypatch, capsys):
    tip = _commit_off(history, "main", "r1")
    _git(history, "update-ref", "refs/heads/remoted", tip)
    _git(history, "update-ref", "refs/remotes/origin/remoted", tip)
    assert _run("git switch -C remoted", monkeypatch, capsys, cwd=str(history)) is None
    _git(history, "update-ref", "-d", "refs/remotes/origin/remoted")
    assert _run("git switch -C remoted", monkeypatch, capsys, cwd=str(history)) is not None


@pytest.mark.parametrize(
    "command", ["git checkout --force-create uniq", "git checkout --force- uniq"]
)
def test_checkout_has_no_force_create(command, history, monkeypatch, capsys):
    """Only `switch` takes `--force-create`; git rejects it on checkout."""
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None, command


def test_a_probe_that_runs_adds_no_unchecked_reason(history, monkeypatch, capsys):
    reason = _reason(_run(
        "git rebase main && git switch -C uniq", monkeypatch, capsys, cwd=str(history)
    ))
    assert "COULD NOT BE RUN" not in reason


def test_the_unchecked_history_reason_keeps_the_merge_prompt_last(history, monkeypatch):
    """`main()` relies on the merge reason being appended last."""
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: None)
    found = hook._reasons("gh pr merge 3 && git rebase main", str(history))
    assert len(found) == 2 and found[0].startswith(reasons.HISTORY_UNCHECKED_REASON)
    assert found[1] == reasons.MERGE_REASON


def test_a_revision_starting_with_a_dash_is_never_probed(history, monkeypatch):
    calls = _history_probe(monkeypatch)
    probes = gitprobes._Probes(hook.time.monotonic())
    assert probes.commit(str(history), "--output=x") is None
    assert probes.commit(str(history), "") is None
    assert calls == []


def test_only_a_sha_comes_back_from_a_revision_probe(history, monkeypatch):
    """Whatever rev-parse prints, only a commit id goes on to another probe."""
    monkeypatch.setattr(
        gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(0, "--output=x\n")
    )
    probes = gitprobes._Probes(hook.time.monotonic())
    assert probes.commit(str(history), "main") is None


@pytest.mark.parametrize(
    "command", ['git switch --force-create=-x', 'git switch -C "-x"', "git checkout -B-x"]
)
def test_a_branch_name_starting_with_a_dash_is_never_probed(
    command, history, monkeypatch, capsys
):
    calls = _history_probe(monkeypatch)
    assert _run(command, monkeypatch, capsys, cwd=str(history)) is None
    assert calls == [], calls


def test_a_refused_revision_probe_yields_nothing(history, monkeypatch):
    """A non-zero rev-parse is a refusal, whatever it printed."""
    monkeypatch.setattr(
        gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(1, "a" * 40 + "\n")
    )
    probes = gitprobes._Probes(hook.time.monotonic())
    assert probes.commit(str(history), "main") is None


@pytest.mark.parametrize(
    "command",
    [
        "git rebase main no-such-branch",
        "git rebase no-such-base",
        "git switch -C uniq no-such-start",
        "git pull --rebase origin no-such-branch",
    ],
)
def test_an_unresolvable_revision_is_silence_not_an_error(
    command, history, monkeypatch, capsys
):
    """Silent because the revision does not resolve, not because a `None` reached
    a probe and the exception handler swallowed it."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool_input": {"command": command}, "cwd": str(history)}
    )))
    assert hook.main() == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == ""
    assert "raised" not in captured.err, captured.err


def test_a_pull_whose_setting_probes_cannot_run_asks_without_an_error(
    history, monkeypatch, capsys
):
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: None)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool_input": {"command": "git pull origin main"}, "cwd": str(history)}
    )))
    assert hook.main() == 0
    captured = capsys.readouterr()
    assert reasons.HISTORY_UNCHECKED_REASON in _reason(json.loads(captured.out))
    assert "raised" not in captured.err
