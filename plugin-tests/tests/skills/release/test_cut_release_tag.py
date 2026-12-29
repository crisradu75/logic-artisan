"""`cut_release_tag.py` tags only a real release commit, and never moves a tag.

Every test builds a real repo with a local bare `origin` (no network) holding a
`main` at 1.0.0 and a `release/1.1.0` branch, then breaks one condition. The
refusals assert the tag is still absent on the remote, because the exit code
alone would pass against a script that refused after pushing.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[4]
_SCRIPT = _REPO_ROOT / ".claude" / "skills" / "release" / "scripts" / "cut_release_tag.py"
_WORKFLOW = _REPO_ROOT / ".github" / "workflows" / "release-tag.yml"

_CLAUDE_MANIFEST = ".claude/plugins/cla/.claude-plugin/plugin.json"
_COPILOT_MANIFEST = ".claude/plugins/cla/plugin.json"
_CLAUDE_CATALOG = ".claude-plugin/marketplace.json"
_COPILOT_CATALOG = ".github/plugin/marketplace.json"
_TAG = "cla--v1.1.0"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()


def _write(work: Path, rel: str, text: str) -> None:
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _version_file(rel: str, version: str) -> str:
    if rel == "CLAUDE.md":
        return f"**Current release: `cla--v{version}`.**\n"
    if rel in (_CLAUDE_CATALOG, _COPILOT_CATALOG):
        return json.dumps({"plugins": [{"name": "cla", "source": {"ref": f"cla--v{version}"}}]})
    return json.dumps({"name": "cla", "version": version})


_VERSION_FILES = (
    _CLAUDE_MANIFEST, _COPILOT_MANIFEST, _CLAUDE_CATALOG, _COPILOT_CATALOG, "CLAUDE.md",
)


def _bump(work: Path, version: str) -> None:
    for rel in _VERSION_FILES:
        _write(work, rel, _version_file(rel, version))


def _commit(work: Path, message: str) -> str:
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", message)
    return _git(work, "rev-parse", "HEAD")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """`main` at 1.0.0 on origin, with `release/1.1.0` checked out and bumped, not committed."""
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    work = tmp_path / "work"
    work.mkdir()
    _git(work, "init", "-q", "-b", "main")
    _git(work, "config", "user.email", "test@example.com")
    _git(work, "config", "user.name", "Test")
    _git(work, "config", "commit.gpgsign", "false")
    _git(work, "config", "tag.gpgsign", "false")
    _git(work, "remote", "add", "origin", "../origin.git")
    _bump(work, "1.0.0")
    _write(work, "CHANGELOG.md", "old\n")
    _write(work, "code.py", "x = 1\n")
    _commit(work, "initial")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", "release/1.1.0")
    _bump(work, "1.1.0")
    _write(work, "CHANGELOG.md", "new\n")
    return work


def _release(work: Path) -> str:
    sha = _commit(work, "release: 1.1.0")
    _git(work, "push", "-q", "origin", "HEAD")
    return sha


def _run(work: Path, commit: str, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SCRIPT), "--root", str(work), "--commit", commit, *extra],
        cwd=Path(__file__).parent, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120,
    )


def _remote_tags(work: Path) -> str:
    return _git(work, "ls-remote", "--tags", "origin")


def _assert_refused(work: Path, result: subprocess.CompletedProcess[str], reason: str) -> None:
    assert result.returncode == 1, result.stdout + result.stderr
    assert "REFUSED" in result.stdout and reason in result.stdout, result.stdout
    assert _TAG not in _remote_tags(work)


# requirement: plugin-distribution / The release tag can be published from a cloud session
def test_a_release_commit_gets_an_annotated_tag_on_the_remote(work: Path):
    sha = _release(work)
    result = _run(work, sha, "--push")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"{sha}\trefs/tags/{_TAG}^{{}}" in _remote_tags(work), "no annotated tag on the commit"


def test_without_push_nothing_is_published(work: Path):
    result = _run(work, _release(work))
    assert result.returncode == 0 and "nothing pushed" in result.stdout
    assert _remote_tags(work) == ""


def test_a_second_run_on_the_same_commit_succeeds(work: Path):
    sha = _release(work)
    assert _run(work, sha, "--push").returncode == 0
    before = _remote_tags(work)
    again = _run(work, sha, "--push")
    assert again.returncode == 0 and "already on origin" in again.stdout
    assert _remote_tags(work) == before


# requirement: plugin-distribution / The release tag can be published from a cloud session
def test_a_published_tag_is_not_moved(work: Path):
    sha = _release(work)
    assert _run(work, sha, "--push").returncode == 0
    before = _remote_tags(work)
    _write(work, "CHANGELOG.md", "newer\n")
    result = _run(work, _release(work), "--push")
    assert result.returncode == 1 and "never moved" in result.stdout
    assert _remote_tags(work) == before


@pytest.mark.parametrize("stale", _VERSION_FILES)
def test_a_version_copy_left_behind_is_refused(work: Path, stale: str):
    _write(work, stale, _version_file(stale, "1.0.0"))
    result = _run(work, _release(work), "--push")
    _assert_refused(work, result, "cla--v1.0.0" if stale == "CLAUDE.md" else "1.0.0")


def test_a_change_outside_the_release_files_is_refused(work: Path):
    _write(work, "code.py", "x = 2\n")
    _assert_refused(work, _run(work, _release(work), "--push"), "code.py")


@pytest.mark.parametrize("rel", _VERSION_FILES)
def test_a_version_file_that_changes_more_than_the_version_is_refused(work: Path, rel: str):
    """A manifest can declare hooks, so an extra key would ship to every consumer."""
    text = (work / rel).read_text(encoding="utf-8")
    extra = text + "New rule.\n" if rel == "CLAUDE.md" else text[:-1] + ', "hooks": {}}'
    _write(work, rel, extra)
    result = _run(work, _release(work), "--push")
    _assert_refused(work, result, f"{rel} changes more than the version")


def test_a_manifest_turned_into_a_symlink_is_refused(work: Path):
    """Its text still matches, but it would check out as a dangling link."""
    _git(work, "add", "-A")
    blob = _git(work, "rev-parse", f":{_CLAUDE_MANIFEST}")
    _git(work, "update-index", "--cacheinfo", f"120000,{blob},{_CLAUDE_MANIFEST}")
    _git(work, "commit", "-q", "-m", "release: 1.1.0")
    _git(work, "push", "-q", "origin", "HEAD")
    result = _run(work, _git(work, "rev-parse", "HEAD"), "--push")
    _assert_refused(work, result, "changes its file mode from 100644 to 120000")


@pytest.mark.parametrize("rel", _VERSION_FILES)
def test_a_missing_version_file_is_refused_not_retried(work: Path, rel: str):
    (work / rel).unlink()
    _assert_refused(work, _run(work, _release(work), "--push"), f"{rel} is missing")


def test_on_github_the_reason_is_one_annotation(work: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    sha = _release(work)
    _git(work, "remote", "set-url", "origin", str(work / "gone.git"))
    lines = _run(work, sha, "--push").stdout.splitlines()
    assert [l for l in lines if l.startswith("::error::NOT DONE")] == [lines[-1]], lines


def test_a_renamed_file_names_both_paths(work: Path):
    """A rename reported as one path would hide the deleted one."""
    _git(work, "mv", "code.py", "moved.py")
    result = _run(work, _release(work), "--push")
    _assert_refused(work, result, "code.py, moved.py")


def test_a_commit_that_is_not_the_release_branch_head_is_refused(work: Path):
    sha = _release(work)
    _write(work, "CHANGELOG.md", "newer\n")
    _release(work)
    _assert_refused(work, _run(work, sha, "--push"), "release/1.1.0 on origin is at")


def test_a_release_branch_that_was_never_pushed_is_refused(work: Path):
    sha = _commit(work, "release: 1.1.0")
    _assert_refused(work, _run(work, sha, "--push"), "is at no commit")


@pytest.mark.parametrize("version", ["1.0.0", "0.9.0"])
def test_a_version_that_is_not_higher_is_refused(work: Path, version: str):
    _bump(work, version)
    _git(work, "checkout", "-q", "-b", f"release/{version}")
    sha = _release(work)
    result = _run(work, sha, "--push")
    assert result.returncode == 1 and "not higher than" in result.stdout
    assert _remote_tags(work) == ""


def test_versions_compare_as_numbers(work: Path):
    _git(work, "checkout", "-q", "-f", "main")
    _bump(work, "1.9.0")
    _commit(work, "main at 1.9.0")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", "release/1.10.0")
    _bump(work, "1.10.0")
    assert _run(work, _release(work)).returncode == 0


def test_main_moving_on_does_not_block_the_release(work: Path):
    sha = _release(work)
    _git(work, "checkout", "-q", "main")
    _write(work, "code.py", "x = 3\n")
    _write(work, "CLAUDE.md", _version_file("CLAUDE.md", "1.0.0") + "A rule merged since.\n")
    _commit(work, "other work")
    _git(work, "push", "-q", "origin", "main")
    assert _run(work, sha, "--push").returncode == 0


@pytest.mark.parametrize("commit", ["main", "abc1234", "--force", ""])
def test_anything_but_a_full_sha_is_refused(work: Path, commit: str):
    _release(work)
    result = subprocess.run(
        [sys.executable, str(_SCRIPT), "--root", str(work), f"--commit={commit}", "--push"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    _assert_refused(work, result, "full 40-character")


def test_an_unreachable_remote_is_not_a_pass(work: Path):
    sha = _release(work)
    _git(work, "remote", "set-url", "origin", str(work / "gone.git"))
    result = _run(work, sha, "--push")
    assert result.returncode == 2 and "NOT DONE" in result.stdout


def test_a_push_the_remote_rejects_is_not_reported_as_done(work: Path):
    sha = _release(work)
    _git(work, "remote", "set-url", "--push", "origin", str(work / "gone.git"))
    result = _run(work, sha, "--push")
    assert result.returncode == 2 and "NOT DONE" in result.stdout
    assert _remote_tags(work) == ""


# requirement: plugin-distribution / The release tag can be published from a cloud session
def test_the_workflow_runs_only_the_default_branchs_script():
    """The job can write to the repo. It must run `main`'s copy of the script, start only
    by hand, pin the one action it uses, and pass the input as data, not as shell text."""
    text = _WORKFLOW.read_text(encoding="utf-8")
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    triggers = code.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert re.findall(r"^  (\w+):", triggers, re.M) == ["workflow_dispatch"]
    assert "if: github.ref == 'refs/heads/main'" in code
    assert "\npermissions: {}\n" in code and re.findall(r"\w+: write", code) == ["contents: write"]
    assert all(re.search(r"@[0-9a-f]{40}$", use) for use in re.findall(r"uses: (\S+)", code))
    assert "ref:" not in code.split("steps:", 1)[1], "the job checks out something other than main"
    assert "fetch-depth: 0" in code, "the script needs the release branch, not only main's tip"
    assert "COMMIT: ${{ inputs.commit }}" in code and "\n      commit:\n" in code
    script = _SCRIPT.read_text(encoding="utf-8")
    assert re.findall(r'git\(root, "push", (.+)\)', script) == ['args.remote, f"refs/tags/{tag}"'], (
        "the tag push must stay unforced, or it could move a published tag")
    runs = re.findall(r"run: (.+)", code)
    assert runs == [
        'python3 .claude/skills/release/scripts/cut_release_tag.py --commit "$COMMIT" --push'
    ]


def test_it_is_the_only_workflow():
    """CLAUDE.md, "No CI": the gate is local, and this one workflow runs no tests."""
    names = [p.name for p in _WORKFLOW.parent.iterdir()]
    assert names == ["release-tag.yml"]
