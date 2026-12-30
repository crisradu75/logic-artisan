"""Shared helpers and fixtures for the `ask-destructive-git.py` tests, which were one file (`test_ask_destructive_git.py`) until it was split by rule family. Each `test_ask_destructive_git_*.py` beside this module imports what it uses from here.

The original module docstring follows.

Tests for `ask-destructive-git.py` — the one hook that escalates rather than
blocks.

Its whole value is the middle tier: `Bash(git *)` is allowed wholesale and the
launcher runs `--permission-mode auto`, so a force-push to a feature branch and
a `reset --hard` both run unattended today. A hard block would be wrong (both
are legitimate often enough that people would set the override permanently), so
this hook exits 0 and emits `permissionDecision: "ask"` instead.

The two properties most worth pinning are the boundaries: `--force-with-lease`
must NOT prompt (it is the guarded form; prompting on it makes the prompt
routine, which is how a checkpoint stops being read), and an ordinary push or
reset must stay silent.
"""

from __future__ import annotations
import importlib.util
import io
import json
import os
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


_HOOKS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"


def _load():
    spec = importlib.util.spec_from_file_location(
        "ask_destructive_git", _HOOKS_DIR / "ask-destructive-git.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hook = _load()

# The limits the hook ships with, read at import: `_ample_git_time` in
# `conftest.py` raises both for every test.
SHIPPED_GIT_TIMEOUT = gitprobes.GIT_TIMEOUT_SECONDS
SHIPPED_PROBE_BUDGET = gitprobes._PROBE_BUDGET_SECONDS


def _run(command: str, monkeypatch, capsys, cwd: str | None = None) -> dict | None:
    """Run the hook on `command`; return its parsed stdout JSON, or None.

    `cwd` populates the payload field the working-tree probes resolve against.
    Omitting it is what every text-only test does: the hook then falls back to
    the process cwd, and none of those commands reaches a probe anyway.
    """
    payload: dict = {"tool_input": {"command": command}}
    if cwd is not None:
        payload["cwd"] = cwd
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    code = hook.main()
    assert code == 0, "this hook must never block — it escalates instead"
    out = capsys.readouterr().out.strip()
    return json.loads(out) if out else None


def _shell_path(path: Path, prefix: str) -> str:
    """`C:\\x\\y` as Git Bash (`/c/x/y`) or Cygwin (`/cygdrive/c/x/y`) spells it."""
    drive, rest = os.path.splitdrive(str(path))
    return prefix + "/" + drive[0].lower() + rest.replace("\\", "/")


windows_only = pytest.mark.skipif(os.name != "nt", reason="drive paths exist on Windows only")


def _reason(payload: dict) -> str:
    assert payload["hookSpecificOutput"]["permissionDecision"] == "ask"
    return payload["hookSpecificOutput"]["permissionDecisionReason"]


# --------------------------------------------------------------------------- #
# Working-tree discards -- `git checkout <path>`, `git restore <path>`,
# `git clean`. Unlike every rule above, these are CONDITIONAL on the paths
# actually holding work, so each test needs a real repository in a known state:
# a matcher test alone would prove nothing about the half that keeps the prompt
# affordable.
# --------------------------------------------------------------------------- #


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cached_git_repo) -> Path:
    """A repository with one committed file, `tracked.txt`, and a clean tree.

    Pinned against the developer's own git configuration, which this repo has no
    CI to catch. Measured on the first cut: `core.excludesFile` ignoring `*.txt`
    and `commit.gpgsign = true` each errored all 26 of these tests in the
    fixture, and `status.showUntrackedFiles = no` turned one red. None produced
    a FALSE GREEN, so the exposure was someone else's broken run rather than
    absent coverage -- but `init.defaultBranch` did produce a silently weaker
    test, so the whole surface is pinned rather than the one axis.

    `-b main` is part of that: without it the branch is whatever
    `init.defaultBranch` says, and
    `test_a_pathless_branch_checkout_stays_silent_even_in_a_dirty_tree` then
    asserts about a name that is not a branch at all -- a strictly weaker claim
    than the one its docstring makes, on any machine defaulting to `master`.
    """
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(tmp_path / "gitconfig-system"))
    # Built under the pinned config above (the first test builds it), then copied.
    return cached_git_repo("ask_destructive_git", _build_repo, tmp_path / "repo")


def _build_repo(root: Path) -> None:
    _git(root, "init", "-q", "-b", "main", ".")
    _git(root, "config", "user.email", "t@example.invalid")
    _git(root, "config", "user.name", "t")
    (root / "tracked.txt").write_text("original\n", encoding="utf-8")
    _git(root, "add", "tracked.txt")
    _git(root, "commit", "-qm", "seed")


@pytest.fixture
def dirty(repo: Path) -> Path:
    """The same repository with uncommitted work in `tracked.txt` -- the exact
    state issue #184's incident was in when `git checkout <file>` erased it."""
    (repo / "tracked.txt").write_text("original\nfifty more lines\n", encoding="utf-8")
    return repo


# --- claims the code's own comments make ------------------------------------- #


def _counting_probe(monkeypatch):
    """Wrap `_run_git` with a call counter, delegating to the real one."""
    calls: list[list[str]] = []
    real = gitprobes._run_git

    def counted(cwd, args, timeout=None):
        calls.append(list(args))
        return real(cwd, args, timeout=timeout)

    monkeypatch.setattr(gitprobes, "_run_git", counted)
    return calls


# --- the probe seam, tested directly ----------------------------------------- #
# Real git cannot produce a non-zero return WITH matching output, so the branch
# that distinguishes "git refused" from "git looked and found nothing" is
# unreachable from a repository fixture -- both produce empty output, and
# deleting the branch entirely left the whole suite green. test-quality-gates.md's
# answer to a state planting cannot reach is to prove it structurally.


def _completed(returncode: int, stdout: str):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout)


# --- the index column, which a FORCED discard puts at stake ------------------ #


@pytest.fixture
def staged_only(repo: Path) -> Path:
    """Staged, with the worktree matching the index -- porcelain `M ` and `A `.
    `newfile.txt` is in no commit anywhere, so a forced checkout deletes it with
    nothing to recover from."""
    _git(repo, "branch", "other")
    (repo / "tracked.txt").write_text("original\nSTAGED WORK\n", encoding="utf-8")
    (repo / "newfile.txt").write_text("NEVER COMMITTED ANYWHERE\n", encoding="utf-8")
    _git(repo, "add", "tracked.txt", "newfile.txt")
    return repo


# =========================================================================== #
# Rebase, branch reset and merging switch
#
# Three history changes git does NOT refuse on its own, each CONDITIONAL like the
# discards: a rebase asks only when it rewrites a commit already on a
# remote-tracking branch, a `switch -C`/`checkout -B` only when the branch it
# resets holds commits nothing else reaches, and a merging switch only when
# changes are staged. Each needs a real repository in a known state.
#
# The `history` repo, built once and copied:
#
#   main     seed -- m2                    origin/main = m2
#   feat     seed -- f1 -- f2  (HEAD)      origin/feat = f1, feat's upstream
#   uniq     m2 -- u1                       on no remote, no other branch
#   lonely   l1                             an unrelated root, on no remote
# =========================================================================== #


def _build_history(root: Path) -> None:
    _build_repo(root)
    _git(root, "config", "remote.origin.url", "https://example.invalid/r.git")
    _git(root, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")

    def commit(name: str) -> None:
        (root / f"{name}.txt").write_text(name + "\n", encoding="utf-8")
        _git(root, "add", f"{name}.txt")
        _git(root, "commit", "-qm", name)

    commit("m2")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(root, "switch", "-qc", "uniq")
    commit("u1")
    _git(root, "switch", "-qc", "feat", "main~1")
    commit("f1")
    _git(root, "update-ref", "refs/remotes/origin/feat", "HEAD")
    commit("f2")
    _git(root, "branch", "-q", "--set-upstream-to=origin/feat", "feat")
    _git(root, "switch", "-q", "--orphan", "lonely")
    commit("l1")
    _git(root, "switch", "-q", "feat")


@pytest.fixture
def history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cached_git_repo) -> Path:
    """The repo drawn above, under the same pinned git config as `repo`."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(tmp_path / "gitconfig-system"))
    return cached_git_repo("ask_destructive_git_history", _build_history, tmp_path / "repo")


def _sha(repo: Path, rev: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", rev],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()


def _commit_off(repo: Path, parent: str, message: str) -> str:
    """A new commit on top of `parent`, made without touching the worktree."""
    return subprocess.run(
        ["git", "-C", str(repo), "commit-tree", parent + "^{tree}", "-p", parent, "-m", message],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()


def _history_probe(monkeypatch):
    """Record each history probe's argv and timeout, delegating to the real one."""
    calls: list[tuple[list[str], float | None]] = []
    real = gitprobes._run_git

    def counted(cwd, args, timeout=None):
        calls.append((list(args), timeout))
        return real(cwd, args, timeout=timeout)

    monkeypatch.setattr(gitprobes, "_run_git", counted)
    return calls
