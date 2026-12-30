"""Tests for `ask-destructive-git.py`: the rule-by-construct matrix and `git stash` during a merge, cherry-pick or revert. One of the files split from `test_ask_destructive_git.py`; helpers are in `ask_destructive_git_harness.py`."""

from __future__ import annotations
from ask_destructive_git_harness import _completed, _counting_probe, _git, _reason, _run, dirty, hook, repo, staged_only  # noqa: F401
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
import _destructive_git_probes as gitprobes  # noqa: E402
import _destructive_git_reasons as reasons  # noqa: E402


# =========================================================================== #
# The construct matrix
#
# WHY THIS EXISTS. Four review rounds over this hook each found roughly five
# real bypasses, and every one after the first had the SAME shape: a construct
# was handled correctly for one rule and not carried to the others. The list is
# not anecdote -- each row below is a bug that shipped and was found by a human
# or an agent reading the file, never by a test:
#
#   line continuation abutting a flag   fixed for `branch -D`, missed on
#                                       `--force` and `--hard` for three rounds
#   continuation at a separator         fixed at `git`->subcommand, missed
#                                       inside `GIT_GLOBAL_OPTS`
#   long-option abbreviation            fixed for `branch`, then for four new
#                                       commands, never carried back to `reset`
#   `.exe`/case spelling of `git`       fixed for force-push, missed on
#                                       branch-delete until a mutation caught it
#
# The cause is structural: every rule is hand-written per command, so each new
# construct has to be manually carried to N places and one gets missed. A test
# per bug cannot fix that -- it pins the instance, not the class.
#
# So this is a CROSS PRODUCT, not a list of cases. Every rule x every construct.
# Adding a rule to `RULES` immediately demands it handle every construct;
# adding a construct to `CONSTRUCTS` immediately demands every rule handle it.
# The displacement becomes a red test rather than the next reviewer's finding.
#
# HOW TO EXTEND. Add the rule or construct and run it. If a cell legitimately
# does not apply -- a command has no long flag to abbreviate, say -- put it in
# `_INAPPLICABLE` with the reason. An empty exemption is not allowed to be
# silent, which `test_no_inapplicable_cell_is_a_placeholder` enforces.
# =========================================================================== #


# (id, a command that MUST prompt, the reason fragment it must carry)
RULES = [
    ("force-push", "git push --force origin feat", "force-push"),
    ("force-push-short", "git push -f origin feat", "force-push"),
    ("reset-hard", "git reset --hard", "reset --hard"),
    ("branch-delete", "git branch -D feat", "force-delete"),
    ("discard-pathed", "git checkout -- tracked.txt", "discard of uncommitted work"),
    ("discard-restore", "git restore tracked.txt", "discard of uncommitted work"),
    ("discard-forced", "git checkout -f", "FORCED checkout or switch"),
    ("clean", "git clean -fd", "git clean"),
    ("rebase-published", "git rebase --root main", "rewrites commits already on a remote"),
    ("branch-reset", "git switch -C uniq", "orphans them"),
    ("branch-reset-checkout", "git checkout -B uniq", "orphans them"),
    ("merge-switch", "git switch -m feat", "merging branch change"),
]


# Each construct rewrites a command's text. `None` from a rewriter means the
# construct does not apply to that command, which `_INAPPLICABLE` must justify.


def _exe_spelling(command):
    return command.replace("git ", "git.exe ", 1)


def _upper_spelling(command):
    return command.replace("git ", "GIT ", 1)


def _continuation_after_git(command):
    return command.replace("git ", "git \\\n", 1)


def _continuation_before_flag(command):
    """A continuation immediately BEFORE the first flag."""
    parts = command.split(" ")
    for i, tok in enumerate(parts):
        if tok.startswith("-"):
            return " ".join(parts[:i]) + " \\\n" + " ".join(parts[i:])
    return None


def _continuation_abutting_flag(command):
    """A continuation with NO space before it, abutting the flag it follows.

    The shell strips `\\`+newline before word-splitting, so this really runs --
    and a terminator of `(?:\\s|$)` rejects it because the backslash sits
    directly against the flag's last character. Missed on `--force`/`--hard`
    for three rounds after being fixed on `git branch -D`.
    """
    parts = command.split(" ")
    for i, tok in enumerate(parts):
        if tok.startswith("-") and i + 1 < len(parts):
            return " ".join(parts[: i + 1]) + "\\\n  " + " ".join(parts[i + 1:])
    return None


def _global_option(command):
    return command.replace("git ", "git -C . ", 1)


def _global_option_continuation(command):
    return command.replace("git ", "git -C . \\\n", 1)


def _chained(command):
    return "git status --porcelain && " + command


CONSTRUCTS = [
    ("exe-spelling", _exe_spelling),
    ("upper-spelling", _upper_spelling),
    ("continuation-after-git", _continuation_after_git),
    ("continuation-before-flag", _continuation_before_flag),
    ("continuation-abutting-flag", _continuation_abutting_flag),
    ("global-option", _global_option),
    ("global-option-continuation", _global_option_continuation),
    ("chained", _chained),
]


# (rule_id, construct_id) -> why the cell cannot apply. Every entry is a claim
# that must be re-derivable; a bare "n/a" is rejected by the test below.
_INAPPLICABLE: dict[tuple[str, str], str] = {
    # `git checkout -f` has no token after its flag, so there is nothing for a
    # continuation to abut. The `-f main` form is covered by its own test.
    ("discard-forced", "continuation-abutting-flag"):
        "no token follows the flag in this command, so the construct has no site",
    ("clean", "continuation-abutting-flag"):
        "no token follows the flag in this command, so the construct has no site",
    ("reset-hard", "continuation-abutting-flag"):
        "no token follows the flag in this command; the `--hard HEAD~1` form is "
        "covered by test_a_continuation_abutting_the_hard_flag_still_prompts",
    # `git checkout -- tracked.txt` and `git restore tracked.txt`: the first
    # dash-prefixed token is the `--` separator itself, so inserting a
    # continuation before or abutting it produces a different command shape
    # rather than the same one spelled differently.
    ("discard-pathed", "continuation-abutting-flag"):
        "the only dash-prefixed token is the `--` separator, not a flag",
    # `git restore tracked.txt` carries no flag at all, so neither
    # flag-positioned continuation has anywhere to go. The flagged forms of the
    # same rule (`--staged`, `--worktree`) are covered by their own tests above.
    ("discard-restore", "continuation-before-flag"):
        "this command carries no flag, so a flag-positioned construct has no site",
    ("discard-restore", "continuation-abutting-flag"):
        "this command carries no flag, so a flag-positioned construct has no site",
}


@pytest.fixture
def matrix_repo(repo: Path) -> Path:
    """Dirty enough that EVERY rule above has something real to find: the seed
    commit is on `origin/main` (a rebase rewrites it), `uniq` holds a commit
    nothing else reaches (a reset orphans it), and `staged.txt` is staged."""
    _git(repo, "branch", "feat")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    tree = subprocess.run(
        ["git", "-C", str(repo), "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "u1"],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    _git(repo, "update-ref", "refs/heads/uniq", tree)
    (repo / "staged.txt").write_text("staged\n", encoding="utf-8")
    _git(repo, "add", "staged.txt")
    (repo / "tracked.txt").write_text("original\nuncommitted\n", encoding="utf-8")
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    return repo


@pytest.mark.parametrize("rule_id,command,fragment", RULES, ids=[r[0] for r in RULES])
@pytest.mark.parametrize("construct_id,rewrite", CONSTRUCTS, ids=[c[0] for c in CONSTRUCTS])
def test_every_rule_survives_every_construct(
    rule_id, command, fragment, construct_id, rewrite, matrix_repo, monkeypatch, capsys
):
    if (rule_id, construct_id) in _INAPPLICABLE:
        pytest.skip(_INAPPLICABLE[(rule_id, construct_id)])
    rewritten = rewrite(command)
    assert rewritten is not None, (
        f"{construct_id} could not be applied to {command!r}; either the "
        "rewriter is wrong or the cell belongs in _INAPPLICABLE with a reason"
    )
    payload = _run(rewritten, monkeypatch, capsys, cwd=str(matrix_repo))
    assert payload is not None, (
        f"{rule_id} went SILENT under {construct_id}: {rewritten!r}"
    )
    assert fragment in _reason(payload), (
        f"{rule_id} prompted for the wrong reason under {construct_id}: "
        f"{rewritten!r}"
    )


def test_the_matrix_is_not_vacuous(matrix_repo, monkeypatch, capsys):
    """Every base command must prompt UNMODIFIED. Without this the whole matrix
    could pass because the repo state stopped making any rule fire."""
    for rule_id, command, fragment in RULES:
        payload = _run(command, monkeypatch, capsys, cwd=str(matrix_repo))
        assert payload is not None, f"{rule_id} does not fire even unmodified"
        assert fragment in _reason(payload), rule_id


def test_no_inapplicable_cell_is_a_placeholder():
    """An exemption is a claim, and a claim with no reason is how a matrix
    quietly stops covering the thing it was built for."""
    for key, reason in _INAPPLICABLE.items():
        assert len(reason) > 30, f"{key} is exempted with no real reason: {reason!r}"
    stale = [
        k for k in _INAPPLICABLE
        if k[0] not in {r[0] for r in RULES} or k[1] not in {c[0] for c in CONSTRUCTS}
    ]
    assert not stale, f"_INAPPLICABLE names rules/constructs that no longer exist: {stale}"


def test_a_continuation_abutting_the_hard_flag_still_prompts(
    matrix_repo, monkeypatch, capsys
):
    """The cell `_INAPPLICABLE` defers, made explicit so the exemption is not a
    hole. This exact command was silent for three review rounds while the
    identical shape on `git branch -D` had already been fixed."""
    payload = _run(
        "git reset --hard\\\n  HEAD~1", monkeypatch, capsys, cwd=str(matrix_repo)
    )
    assert payload is not None
    assert "reset --hard" in _reason(payload)


@pytest.mark.parametrize(
    "command,fragment",
    [
        ("git reset --h", "reset --hard"),
        ("git reset --ha", "reset --hard"),
        ("git reset --har", "reset --hard"),
    ],
)
def test_an_abbreviated_hard_flag_still_prompts(
    command, fragment, matrix_repo, monkeypatch, capsys
):
    """`--hard` is `git reset`'s only `--h*` option, so every prefix down to
    `--h` resolves. Measured: `git reset --h` performed a full hard reset while
    the hook printed nothing -- the abbreviation reasoning was carried to
    `branch` and to four new commands, and never back to the rule the module
    docstring names first."""
    payload = _run(command, monkeypatch, capsys, cwd=str(matrix_repo))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert fragment in _reason(payload)


def test_push_force_is_not_abbreviated_because_git_refuses_it(
    matrix_repo, monkeypatch, capsys
):
    """The other half of the abbreviation rule, and the reason each floor has to
    be read off its OWN command's option set: `git push` also has
    `--follow-tags`, `--force-with-lease` and `--force-if-includes`, so `--forc`
    is ambiguous and git refuses it. Matching it would be a false positive on a
    command that cannot run."""
    assert _run(
        "git push --forc origin feat", monkeypatch, capsys, cwd=str(matrix_repo)
    ) is None


# --- pathed discards that also reset the index ------------------------------- #


@pytest.mark.parametrize(
    "command",
    [
        "git restore --staged --worktree tracked.txt",
        "git restore -SW tracked.txt",
        "git restore --staged --w tracked.txt",
        "git checkout HEAD -- tracked.txt",
        "git checkout main -- tracked.txt",
    ],
)
def test_a_pathed_discard_that_resets_the_index_prompts_on_staged_only_work(
    command, staged_only, monkeypatch, capsys
):
    """These are PATHED, so they took `{"worktree"}` -- and they reset the index
    too, so on a staged-but-clean-in-tree file they were silent while really
    wiping the staged content. Measured: running `git checkout HEAD --
    tracked.txt` left an empty status. The `--staged --w` spelling is the one the
    previous round added abbreviation matching for, which then reached a probe
    whose wanted-set made it silent anyway."""
    payload = _run(command, monkeypatch, capsys, cwd=str(staged_only))
    assert payload is not None, f"expected an ask for: {command!r}"
    assert "discard of uncommitted work" in _reason(payload)


def test_a_bare_pathed_discard_is_still_silent_on_staged_only_work(
    staged_only, monkeypatch, capsys
):
    """Non-vacuity partner, and the reason the wanted-set is per invocation
    rather than widened for everyone: a bare `git checkout -- <path>` copies the
    index over a file that already equals it, which really is a no-op."""
    assert _run(
        "git checkout -- tracked.txt", monkeypatch, capsys, cwd=str(staged_only)
    ) is None


def test_an_untracked_collision_prompts_on_a_forced_branch_change(
    repo, monkeypatch, capsys
):
    """`-f` also overrides git's refusal to clobber an untracked file colliding
    with one in the target branch. Measured: a tree holding only
    `?? collide.txt` was silent, and the real command overwrote it with the
    branch's version -- content in no commit and no reflog."""
    _git(repo, "checkout", "-q", "-b", "other")
    (repo / "collide.txt").write_text("from the branch\n", encoding="utf-8")
    _git(repo, "add", "collide.txt")
    _git(repo, "commit", "-qm", "add collide")
    _git(repo, "checkout", "-q", "main")
    (repo / "collide.txt").write_text("UNCOMMITTED UNTRACKED WORK\n", encoding="utf-8")
    payload = _run("git checkout -f other", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None
    assert "FORCED checkout or switch" in _reason(payload)


@pytest.mark.parametrize("command", ["git clean -f --d", "git clean -f --dr", "git clean -f --dry"])
def test_an_abbreviated_dry_run_still_deletes_nothing(
    command, repo, monkeypatch, capsys
):
    """`--dry-run` is clean's only `--d*` option, so these are genuine dry runs.
    Over-prompting on them is the noise this rule's own rationale says makes the
    checkpoint stop being read."""
    (repo / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


# --------------------------------------------------------------------------- #
# `git stash` during a merge, cherry-pick or revert (issue #398)
# --------------------------------------------------------------------------- #
# Real repositories throughout: the hook's whole signal is whether a marker file
# exists in the git dir, so a mocked probe would test the mock.


def _commit_file(repo: Path, name: str, text: str, msg: str) -> None:
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-qm", msg)


def _conflicted_merge(repo: Path) -> None:
    """Leave `repo` mid-merge with a conflict, so MERGE_HEAD exists."""
    _git(repo, "checkout", "-qb", "side")
    _commit_file(repo, "tracked.txt", "side\n", "side")
    _git(repo, "checkout", "-q", "main")
    _commit_file(repo, "tracked.txt", "main\n", "main")
    subprocess.run(["git", "-C", str(repo), "merge", "side"], capture_output=True)
    assert (repo / ".git" / "MERGE_HEAD").exists()


def _conflicted_pick(repo: Path, verb: str) -> None:
    """Mid cherry-pick or revert, conflicted, so the matching marker exists."""
    _git(repo, "checkout", "-qb", "side")
    _commit_file(repo, "tracked.txt", "side\n", "side")
    _git(repo, "checkout", "-q", "main")
    _commit_file(repo, "tracked.txt", "main\n", "main")
    target = "side" if verb == "cherry-pick" else "HEAD~1"
    subprocess.run(["git", "-C", str(repo), verb, target], capture_output=True)
    marker = "CHERRY_PICK_HEAD" if verb == "cherry-pick" else "REVERT_HEAD"
    assert (repo / ".git" / marker).exists()


_SAVING_STASHES = [
    "git stash",
    "git stash push",
    "git stash push -m wip",
    "git stash save wip",
    "git stash -u",
    "git stash --keep-index",
    "git stash push -- tracked.txt",
    "git -C {repo} stash",
    "git stash && git stash pop",
]


# requirement: git-guards / A stash during an unfinished merge asks first
@pytest.mark.parametrize("command", _SAVING_STASHES)
def test_a_saving_stash_during_a_merge_asks(command, repo, monkeypatch, capsys):
    _conflicted_merge(repo)
    payload = _run(command.format(repo=repo), monkeypatch, capsys, cwd=str(repo))
    assert payload is not None, command
    reason = _reason(payload)
    assert "MERGE_HEAD" in reason
    assert "git show <ref>:<path>" in reason and "scratch worktree" in reason


@pytest.mark.parametrize("verb", ["cherry-pick", "revert"])
def test_a_saving_stash_during_a_pick_or_revert_asks(verb, repo, monkeypatch, capsys):
    _conflicted_pick(repo, verb)
    payload = _run("git stash", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None
    assert "cherry-pick or revert" in _reason(payload)


def test_a_stash_with_no_operation_in_progress_is_silent(repo, monkeypatch, capsys):
    """Non-vacuity partner: the same commands, same repo, no marker file."""
    (repo / "tracked.txt").write_text("dirty\n", encoding="utf-8")
    for command in _SAVING_STASHES:
        assert _run(command.format(repo=repo), monkeypatch, capsys, cwd=str(repo)) is None, command


@pytest.mark.parametrize(
    "command",
    [
        "git stash list",
        "git stash show",
        "git stash show -p stash@{0}",
        "git stash pop",
        "git stash apply",
        "git stash drop",
        "git stash clear",
        "git stash create",
        "git stash store abc123",
        "git stash branch newbranch",
        "git status && git stash list",
        'echo "git stash"',
    ],
)
def test_non_saving_stash_forms_stay_silent_during_a_merge(
    command, repo, monkeypatch, capsys
):
    _conflicted_merge(repo)
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is None, command


def test_a_worktree_checks_its_own_marker(repo, tmp_path, monkeypatch, capsys):
    """A linked worktree keeps MERGE_HEAD in `.git/worktrees/<name>/`, not in
    the main `.git`. Each side must be judged on its own marker."""
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wtbranch", str(wt))
    _commit_file(wt, "other.txt", "wt\n", "wt change")
    _git(repo, "branch", "side", "main")
    _git(repo, "checkout", "-q", "side")
    _commit_file(repo, "other.txt", "side\n", "side change")
    _git(repo, "checkout", "-q", "main")
    subprocess.run(["git", "-C", str(wt), "merge", "side"], capture_output=True)
    marker = subprocess.run(
        ["git", "-C", str(wt), "rev-parse", "--absolute-git-dir"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    assert (Path(marker) / "MERGE_HEAD").exists()
    assert not (repo / ".git" / "MERGE_HEAD").exists()
    # The worktree is mid-merge, the main checkout is not.
    assert _run("git stash", monkeypatch, capsys, cwd=str(wt)) is not None
    assert _run("git stash", monkeypatch, capsys, cwd=str(repo)) is None
    # `git -C` redirects the probe from either starting directory.
    assert _run(f'git -C "{wt}" stash', monkeypatch, capsys, cwd=str(repo)) is not None
    assert _run(f"git -C {repo} stash", monkeypatch, capsys, cwd=str(wt)) is None


def test_a_relative_dash_c_resolves_against_the_cwd(repo, monkeypatch, capsys):
    _conflicted_merge(repo)
    (repo / "sub").mkdir()
    assert _run("git -C .. stash", monkeypatch, capsys, cwd=str(repo / "sub")) is not None
    assert _run("git -C . stash", monkeypatch, capsys, cwd=str(repo / "sub")) is not None


def test_stashes_in_two_directories_ask_without_probing_each(
    repo, tmp_path, monkeypatch, capsys
):
    """One probe at most keeps the stated worst case honest; two directories are
    asked about rather than probed, because a missed one would be a bypass."""
    other = tmp_path / "other"
    other.mkdir()
    calls = _counting_probe(monkeypatch)
    payload = _run(f"git stash && git -C {other} stash", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None
    reason = _reason(payload)
    assert reasons.STASH_MULTI_DIR_REASON in reason
    # Issue #438: the skip is deliberate, so the prompt must not report a fault.
    assert "COULD NOT BE RUN" not in reason
    assert calls == []


def test_a_raising_stash_check_still_runs_the_discard_and_clean_checks(
    dirty, monkeypatch, capsys
):
    """Issue #438: the stash block shared the discard check's handler, so a
    stash-side exception was logged as the discard check and skipped the discard
    and clean checks. The stash check now fails on its own and asks."""
    def boom(*args, **kwargs):
        raise ValueError("embedded null byte")

    (dirty / "new.txt").write_text("untracked\n", encoding="utf-8")
    monkeypatch.setattr(hook, "_stash_dirs", boom)
    monkeypatch.setattr(
        sys, "stdin",
        io.StringIO(json.dumps({
            "tool_input": {
                "command": "git stash && git checkout -- tracked.txt && git clean -f"
            },
            "cwd": str(dirty),
        })),
    )
    assert hook.main() == 0
    captured = capsys.readouterr()
    reason = _reason(json.loads(captured.out))
    assert reason.count(reasons.STASH_UNCHECKED_REASON) == 1
    assert reasons.DISCARD_REASON in reason
    assert reasons.CLEAN_REASON in reason
    assert "the check raised ValueError" in reason
    assert "the stash check raised ValueError: embedded null byte" in captured.err
    assert "discard check raised" not in captured.err


def test_a_nul_in_a_stash_dash_c_path_asks_and_keeps_the_discard_check(
    dirty, monkeypatch, capsys
):
    """The real raising site, with nothing patched: a NUL in a `-C` value makes
    the stash probe's subprocess call raise ValueError inside
    `_operation_in_progress`. The stash check asks once and the discard check
    still runs."""
    monkeypatch.setattr(
        sys, "stdin",
        io.StringIO(json.dumps({
            "tool_input": {"command": "git -C a\u0000b stash && git checkout -- tracked.txt"},
            "cwd": str(dirty),
        })),
    )
    assert hook.main() == 0
    captured = capsys.readouterr()
    reason = _reason(json.loads(captured.out))
    assert reason.count(reasons.STASH_UNCHECKED_REASON) == 1
    assert reasons.DISCARD_REASON in reason
    assert "the stash check raised ValueError" in captured.err


def test_a_stash_makes_exactly_one_probe(repo, monkeypatch, capsys):
    calls = _counting_probe(monkeypatch)
    _run("git stash && git stash push", monkeypatch, capsys, cwd=str(repo))
    assert len(calls) == 1, calls


def test_a_stash_probe_that_cannot_run_asks(repo, monkeypatch, capsys):
    """Fail-closed on 'could not look', like the discard check: git missing or a
    hang is not evidence that no merge is in progress."""
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: None)
    payload = _run("git stash", monkeypatch, capsys, cwd=str(repo))
    assert payload is not None
    assert "COULD NOT BE RUN" in _reason(payload)


def test_a_stash_probe_that_git_refuses_is_silent(repo, monkeypatch, capsys):
    """Not a repository: git rejects the stash itself. Same rule as a refused
    `git status` probe."""
    monkeypatch.setattr(gitprobes, "_run_git", lambda cwd, args, timeout=None: _completed(128, ""))
    assert _run("git stash", monkeypatch, capsys, cwd=str(repo)) is None


@pytest.mark.parametrize(
    "command",
    [
        "git stash 2>&1",
        "git stash >/dev/null",
        "git stash 2>/dev/null",
        "(git stash)",
        "git stash # wip",
        "git stash list 2>&1 && git stash 2>&1",
    ],
)
def test_a_saving_stash_with_an_unreadable_tail_still_asks(
    command, repo, monkeypatch, capsys
):
    _conflicted_merge(repo)
    assert _run(command, monkeypatch, capsys, cwd=str(repo)) is not None, command


@pytest.mark.parametrize(
    "command",
    [
        "git -C ~/repo stash",
        'git -C "$REPO" stash',
        "git -C $HOME/repo stash",
        "git --git-dir=/x/.git --work-tree=/x stash",
        "GIT_DIR=/x/.git git stash",
        "git -C /no/such/dir/at/all stash",
    ],
)
def test_a_stash_whose_repository_cannot_be_named_asks_as_unchecked(
    command, repo, monkeypatch, capsys
):
    """No merge is in progress anywhere here: the prompt is because the hook
    cannot tell, not because it found one."""
    payload = _run(command, monkeypatch, capsys, cwd=str(repo))
    assert payload is not None, command
    assert "COULD NOT BE RUN" in _reason(payload)


def test_equivalent_directory_spellings_count_once(repo, monkeypatch, capsys):
    calls = _counting_probe(monkeypatch)
    _run("git stash && git -C . stash && git -C sub/.. stash", monkeypatch, capsys, cwd=str(repo))
    assert len(calls) == 1, calls
