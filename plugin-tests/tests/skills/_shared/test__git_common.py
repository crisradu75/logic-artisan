"""_git_common.py tests.

`probe_state.py`, the one consumer, monkeypatches its own module-level
`REPO_ROOT` directly in tests, so `repo_root()`'s git invocation and its
refusal are never exercised there. These tests close that gap.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

import _git_common
import _proc


def test_resolves_the_real_toplevel_from_a_nested_directory(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert _git_common.repo_root(nested).resolve() == tmp_path.resolve()


@pytest.mark.parametrize("failure", ["missing", "timeout", "not-a-repo"])
def test_an_unresolvable_root_raises_instead_of_returning_the_start(
    monkeypatch, capsys, tmp_path: Path, failure: str
) -> None:
    """It used to fall back to the working directory, and the probe then read
    the wrong tree and reported plausible negatives. Every way git can fail to
    name the root now raises, naming the start and why, and returns nothing."""
    def fake(*_a, **_kw):
        if failure == "missing":
            raise FileNotFoundError("git not on PATH")
        if failure == "timeout":
            raise subprocess.TimeoutExpired(cmd="git", timeout=10)
        return subprocess.CompletedProcess(
            args=["git", "rev-parse", "--show-toplevel"],
            returncode=128, stdout="", stderr="fatal: not a git repository",
        )

    monkeypatch.setattr(_proc.subprocess, "run", fake)
    with pytest.raises(_proc.RootNotFound) as caught:
        _git_common.repo_root(tmp_path)
    message = str(caught.value)
    assert str(tmp_path) in message, "the error names where it looked"
    expected = {"missing": "git not on PATH", "timeout": "did not finish",
                "not-a-repo": "not a git repository"}[failure]
    assert expected in message, "and git's own reason"
    assert capsys.readouterr().out == "", "nothing on stdout, which carries a JSON contract"


def test_the_success_path_stays_silent(capsys, tmp_path: Path) -> None:
    """Non-vacuity partner: a warning on every ordinary resolution is noise
    that trains the reader to skip the one that matters."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    capsys.readouterr()

    _git_common.repo_root(tmp_path)
    assert capsys.readouterr().err == ""


# --------------------------------------------------------------------------- #
# MD-15 / MD-12 — the branch prefix was hardcoded in the scripts that both
# CREATE the branch and LOOK IT UP, and a miss read as a clean negative.
# --------------------------------------------------------------------------- #


def test_prefix_from_text_reads_the_flat_frontmatter_key():
    """Flat `key: value` between `---` fences — the format every other overlay
    in the plugin used, back when there were others. This one
    originally read "the first non-comment line", a third syntax for the third
    overlay, which gave the value no name at the point of use."""
    assert _git_common.prefix_from_text("---\nbranch_prefix: claude/fix/\n---\n") == "claude/fix/"
    assert _git_common.prefix_from_text(
        "---\nother_key: x\nbranch_prefix: wip/\n---\nbody text\n"
    ) == "wip/"


def test_the_prefix_is_used_verbatim_with_no_trailing_slash_forced(capsys):
    """Forcing a trailing `/` ruled out a flat prefix like `wip-`, which a repo
    may legitimately want. The default carries its own slash, so nothing is lost
    by leaving the choice to whoever writes the overlay."""
    assert _git_common.prefix_from_text("---\nbranch_prefix: wip-\n---\n") == "wip-"
    assert capsys.readouterr().err == ""


# --- the diagnostics, and the split that makes them meaningful --------------- #
#
# These four are the entire argument for this implementation over the silent
# one, and they are the part a suite most easily fails to hold: measured before
# they existed, neutering every `_warn` call left the whole scope green. A
# diagnostic nobody asserts on can be deleted by a refactor, a mutation, or a
# sync — which returns you to the silent fallback, with the code still looking
# correct.


def test_an_unusable_key_warns_and_falls_back(capsys):
    assert _git_common.prefix_from_text("---\nbranch_prefix:\n---\n") is None
    assert "no usable" in capsys.readouterr().err


def test_a_missing_frontmatter_fence_warns(capsys):
    assert _git_common.prefix_from_text("claude/fix/\n") is None
    err = capsys.readouterr().err
    # "does not start with", not merely "---": a mutation disabling this check
    # falls through to the UNCLOSED-fence branch, whose message also contains
    # `---` and the overlay name, so the looser assertion passed on the wrong
    # branch. The two degradations have different causes and must stay
    # distinguishable to whoever has to fix the overlay.
    assert "does not start with" in err
    assert _git_common._BRANCH_PREFIX_OVERLAY in err


def test_an_unclosed_frontmatter_fence_warns(capsys):
    assert _git_common.prefix_from_text("---\nbranch_prefix: wip/\n") is None
    assert "closing" in capsys.readouterr().err


# requirement: repo-context / Optional per-skill overlays
def test_an_absent_overlay_is_silent(monkeypatch, capsys, tmp_path):
    """The non-vacuity partner, and the one case that must stay quiet: not
    configured is the ORDINARY state, so a warning here would fire in every repo
    carrying no overlay — which is most of them, including this one.

    The overlay path is relative to the root the caller passes, so the test
    passes a fresh folder of its own: a repo that has an overlay would be read.
    """
    monkeypatch.delenv("CLA_BRANCH_PREFIX", raising=False)
    assert not _git_common.overlay_path(tmp_path).is_file()
    assert _git_common.branch_prefix(tmp_path) == _git_common.DEFAULT_BRANCH_PREFIX
    assert capsys.readouterr().err == "", "an un-configured repo must not be warned at"


# requirement: repo-context / Optional per-skill overlays
def test_a_present_overlay_is_actually_read_end_to_end(monkeypatch, tmp_path, capsys):
    """The join between `overlay_path()` and `prefix_from_text()` — the ONE path
    that matters in a configured repo, and the one nothing covered.

    Measured: mutating `branch_prefix`'s final line to `return
    DEFAULT_BRANCH_PREFIX` survived both this scope and `consistency-checks`.
    Every other test here either exercises `prefix_from_text` as a pure function,
    forces the overlay absent, or sets `CLA_BRANCH_PREFIX` — which short-circuits
    before the file is ever opened. A developer's shell may set that env var, so
    it must be deleted here.

    What the gap costs, in this module's own words: a configured repo silently
    gets `feature/`, and `probe_state` then reports finished work as not started
    — which the orchestrator answers by redoing it and opening a duplicate PR.
    """
    monkeypatch.delenv("CLA_BRANCH_PREFIX", raising=False)
    overlay = tmp_path / "cla.io" / "overlays" / _git_common._BRANCH_PREFIX_OVERLAY
    overlay.parent.mkdir(parents=True)
    overlay.write_text("---\nbranch_prefix: claude/feature/\n---\n", encoding="utf-8")
    assert _git_common.overlay_path(tmp_path) == overlay, "the reader is looking elsewhere"
    assert _git_common.branch_prefix(tmp_path) == "claude/feature/"
    assert _git_common.branch_name("add-thing", tmp_path) == "claude/feature/add-thing"
    assert capsys.readouterr().err == "", "a valid overlay must not warn"


def test_the_env_var_overrides_everything(monkeypatch, tmp_path):
    monkeypatch.setenv("CLA_BRANCH_PREFIX", "claude/fix/")
    assert _git_common.branch_name("my-change", tmp_path) == "claude/fix/my-change"


def test_the_env_var_is_also_used_verbatim(monkeypatch, tmp_path):
    """Was `test_the_env_var_gets_a_trailing_slash_too`. The env var and the
    overlay must agree about this, or the same string means two branches
    depending on where it was configured."""
    monkeypatch.setenv("CLA_BRANCH_PREFIX", "wip-")
    assert _git_common.branch_name("x", tmp_path) == "wip-x"


def test_the_default_is_feature_when_nothing_is_configured(monkeypatch, tmp_path):
    """`feature/` stays the default — this is a generalization, not a change of
    behaviour for repos already on that convention."""
    monkeypatch.delenv("CLA_BRANCH_PREFIX", raising=False)
    assert _git_common.branch_name("my-change", tmp_path) == "feature/my-change"
