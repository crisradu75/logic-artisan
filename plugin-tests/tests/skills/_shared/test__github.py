"""_github.py tests: what each of GitHub's answers counts as.

Every read goes to `fake_github.FakeGitHub`, whose entries are real answers, redacted, and which
refuses every `gh` command but `gh api` GETs and `gh browse -n`.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

import _github
from fake_github import NAME, OWNER, FakeGitHub, answer, error, pull

SHA = "a" * 40


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def hub(monkeypatch) -> FakeGitHub:
    return FakeGitHub().patch(monkeypatch, _github)


@pytest.fixture
def gh(hub, tmp_repo) -> _github.Reader:
    _git(tmp_repo, "remote", "add", "origin", f"https://github.com/{OWNER}/{NAME}.git")
    _git(tmp_repo, "branch", "feature/a")
    return _github.Reader(tmp_repo)


# requirement: plugin-distribution / The plugin's GitHub checks work where only REST answers
def test_every_read_answers_where_all_but_rest_is_refused(hub, gh):
    hub.pulls(pull(7), pull(8, ref="feature/b", base="feature/a"))
    assert gh.pull(7).state == "OPEN"
    assert gh.pulls_from("feature/a").number == 7
    assert [p.number for p in gh.open_pulls_onto("feature/a")] == [8]
    assert {c[0] for c in hub.calls} == {"browse", "api"}


def test_a_real_merged_answer_reads_as_merged_with_its_commit(hub, gh):
    hub[f"{hub.base}/pulls/7"] = answer("merged_pull")
    hub[f"{hub.base}/pulls"] = [answer("listed_pull")]
    one, listed = gh.pull(7), gh.pulls_from("feature/a")
    assert one == listed  # a listed one says so by `merged_at`, a single one by `merged`
    assert (one.state, one.cross_repo) == ("MERGED", False)
    assert one.merge_commit == answer("merged_pull")["merge_commit_sha"]


def test_a_trial_merge_commit_of_an_unmerged_pull_request_is_not_read(hub, gh):
    hub.pulls(pull(7, merge_commit=SHA), pull(8, "CLOSED", merge_commit=SHA))
    assert gh.pull(7).merge_commit is None
    assert (gh.pull(8).state, gh.pull(8).merge_commit) == ("CLOSED", None)


# ---------------------------------------------------------------- could not check


_BAD = {"code": 0, "out": "<html>", "err": ""}


@pytest.mark.parametrize("bad", [
    error(403), error(404), error(422), error(429), error(500), error(502), {"raw": _BAD},
    {k: v for k, v in pull(7).items() if k != "merged"} | {"merged_at": 5},
    pull(7) | {"merged": "no"}, pull(7) | {"state": "weird"}, pull(7) | {"number": True}, pull(7) | {"head": None},
    {k: v for k, v in pull(7).items() if k != "auto_merge"}, pull(7) | {"auto_merge": True},
    pull(7, sha="abc"), pull(8), ["a list"],
], ids=str)
def test_an_unclear_answer_is_not_checked_and_says_why(hub, gh, bad):
    hub[f"{hub.base}/pulls/7"] = bad
    hub[f"{hub.base}/pulls"] = error(403)
    with pytest.raises(_github.NotChecked) as exc:
        gh.pull(7)
    assert str(exc.value).strip()
    assert not isinstance(exc.value, _github.NotFound)


@pytest.mark.parametrize("raised", [subprocess.TimeoutExpired("gh", 5), FileNotFoundError("gone"), PermissionError("no")])
def test_a_gh_that_cannot_answer_is_not_checked(monkeypatch, gh, raised):
    def run(*_a, **_kw):
        raise raised

    monkeypatch.setattr(_github._proc, "run", run)
    with pytest.raises(_github.NotChecked):
        gh.pull(7)


def test_a_404_is_none_only_when_the_pull_requests_can_be_read(hub, gh):
    with pytest.raises(_github.NotFound, match="no pull request #9"):
        gh.pull(9)
    hub[f"{hub.base}/pulls"] = error(404)
    with pytest.raises(_github.NotChecked):
        gh.pull(9)


def test_a_deleted_fork_is_neither_a_fork_nor_this_repository(hub, gh):
    hub.pulls(pull(7, repo=None))
    with pytest.raises(_github.NotChecked, match="no longer names"):
        gh.pull(7).cross_repo


def test_the_deadline_bounds_every_call_together(monkeypatch, tmp_repo):
    now, given = [0.0], []

    def run(tool, args, *, timeout, **_kw):
        given.append(timeout)
        now[0] += 5
        return subprocess.CompletedProcess(args, 0, f"https://github.com/{OWNER}/{NAME}\n", "")

    monkeypatch.setattr(_github._proc, "run", run)
    monkeypatch.setattr(_github._proc, "find_program", lambda name: name)
    gh = _github.Reader(tmp_repo, call_timeout=60, deadline=8, clock=lambda: now[0])
    with pytest.raises(_github.NotChecked, match="JSON"):
        gh.pull(7)
    with pytest.raises(_github.NotChecked, match="time limit"):
        gh.pull(7)
    assert given == [8, 3]


# ---------------------------------------------------------------- which repository


# requirement: plugin-distribution / GitHub is read on the repository and host gh resolves
def test_an_enterprise_repository_is_read_on_its_own_host(monkeypatch, tmp_repo):
    hub = FakeGitHub(host="ghe.example.com").patch(monkeypatch, _github)
    hub.pulls(pull(7))
    assert _github.Reader(tmp_repo).pull(7).number == 7
    assert ["--hostname", "ghe.example.com"] == hub.calls[-1][1:3]


# requirement: plugin-distribution / GitHub is read on the repository and host gh resolves
@pytest.mark.parametrize("said", [
    {"code": 1, "out": "", "err": "none of the git remotes point to a known GitHub host\n"},
    {"code": 0, "out": "", "err": ""}, {"code": 0, "out": "https://github.com/only-one-part\n", "err": ""},
])
def test_an_unresolved_repository_is_not_checked_and_nothing_else_is_asked(hub, gh, said):
    hub.set(browse=said)
    with pytest.raises(_github.NotChecked):
        gh.pull(7)
    assert hub.calls == [["browse", "-n"]]


# requirement: plugin-distribution / GitHub is read on the repository and host gh resolves
def test_a_transferred_repository_is_looked_up_under_its_new_owner(hub, gh, tmp_repo):
    _git(tmp_repo, "remote", "set-url", "origin", "git@github.com:old-owner/demo.git")
    _git(tmp_repo, "update-ref", "refs/remotes/origin/feature/a", "HEAD")
    hub["repos/old-owner/demo"] = answer("repository")  # GitHub redirects, and names the new owner
    hub.pulls(pull(7))
    assert gh.pulls_from("feature/a").number == 7


@pytest.mark.parametrize("url", [
    "https://github.com/me/demo.git", "https://token@github.com/me/demo", "git@github.com:me/demo.git",
    "ssh://git@ssh.github.com:443/me/demo.git", "work-alias:me/demo", "http://127.0.0.1:9000/git/me/demo",
])
def test_a_forks_pull_request_is_found_through_the_remote_it_was_pushed_to(hub, gh, tmp_repo, url):
    """The branch was cut from the upstream's main, so git's own push remote names the wrong one."""
    _git(tmp_repo, "remote", "add", "fork", url)
    _git(tmp_repo, "config", "branch.feature/a.remote", "origin")
    _git(tmp_repo, "update-ref", "refs/remotes/fork/feature/a", "HEAD")
    hub["repos/me/demo"] = {**answer("repository"), "owner": {"login": "me"}, "fork": True}
    hub.pulls(pull(7, repo="me/demo"))
    found = gh.pulls_from("feature/a")
    assert (found.number, found.cross_repo) == (7, True)


@pytest.mark.parametrize("push_remote", [None, "origin"])
@pytest.mark.parametrize("fork", [{**answer("repository"), "owner": {"login": "me"}, "fork": True}, error(404)])
def test_a_forks_pull_request_git_does_not_prove_a_push_for_is_not_checked(hub, gh, tmp_repo, push_remote, fork):
    """Pushed by name from a single-branch clone: no tracking ref, and a push remote that only says
    where a push would go. A fork this account cannot see (a 404) still has its pull requests listed."""
    _git(tmp_repo, "remote", "add", "fork", "https://github.com/me/demo.git")
    if push_remote:
        _git(tmp_repo, "config", "branch.feature/a.remote", push_remote)
    hub["repos/me/demo"] = fork
    hub.pulls(pull(7, repo="me/demo"))
    with pytest.raises(_github.NotChecked, match="#7 is open from 'feature/a' in me/demo"):
        gh.pulls_from("feature/a")
    # The step the message names settles it.
    if "error" not in fork:
        _git(tmp_repo, "update-ref", "refs/remotes/fork/feature/a", "HEAD")
        assert gh.pulls_from("feature/a").number == 7


def test_other_remotes_with_no_open_pull_request_change_nothing(hub, gh, tmp_repo):
    _git(tmp_repo, "remote", "add", "fork", "https://github.com/gone/demo.git")
    _git(tmp_repo, "remote", "add", "backup", "/srv/me/demo.git")
    hub.pulls(pull(6, "CLOSED"), pull(7, "CLOSED", repo="gone/demo"))
    assert gh.pulls_from("feature/a").number == 6


@pytest.mark.parametrize("url", ["../elsewhere.git", "C:\\repos\\demo", "file:///srv/me/demo.git", "/srv/me/demo.git"])
def test_a_push_remote_that_is_not_on_github_is_not_checked(hub, gh, tmp_repo, url):
    _git(tmp_repo, "remote", "add", "backup", url)
    _git(tmp_repo, "update-ref", "refs/remotes/backup/feature/a", "HEAD")
    with pytest.raises(_github.NotChecked, match="not a GitHub address"):
        gh.pulls_from("feature/a")


# ---------------------------------------------------------------- lists


def test_the_branch_lookup_names_the_owner_and_prefers_the_open_one(hub, gh):
    hub.pulls(pull(9, "CLOSED"), pull(7), pull(5, "CLOSED"), pull(8, repo="someone/demo"))
    assert gh.pulls_from("feature/a").number == 7
    assert f"head={OWNER}:feature/a" in hub.calls[-1]
    hub.pulls(pull(5, "CLOSED"), pull(9, "MERGED"))
    assert gh.pulls_from("feature/a").number == 9
    hub.pulls(pull(3, ref="feature/b"))
    assert gh.pulls_from("feature/a") is None


def test_an_answer_for_another_branch_or_base_is_not_checked(hub, gh, monkeypatch):
    monkeypatch.setattr(gh, "_in_repo", lambda *_a: [pull(3, ref="feature/b", base="other")])
    for look in (gh.pulls_from, gh.open_pulls_onto):
        with pytest.raises(_github.NotChecked, match="#3"):
            look("feature/a")


def test_an_open_pull_request_from_a_deleted_repository_is_not_checked_but_a_closed_one_is_passed_over(hub, gh):
    hub[f"{hub.base}/pulls"] = [pull(7, "CLOSED", repo=None)]
    assert gh.pulls_from("feature/a") is None
    hub[f"{hub.base}/pulls"] = [pull(7, repo=None)]
    with pytest.raises(_github.NotChecked, match="no longer names"):
        gh.pulls_from("feature/a")


def test_the_same_branch_name_in_the_owners_other_repository_is_passed_over(hub, gh):
    """GitHub's `head` filter names an owner, not a repository."""
    hub.pulls(pull(7, repo=f"{OWNER}/other"))
    assert gh.pulls_from("feature/a") is None


def test_a_list_that_is_none_or_has_no_end_is_not_checked(hub, gh):
    hub[f"{hub.base}/pulls"] = {"message": "not a list"}
    with pytest.raises(_github.NotChecked, match="not a list"):
        gh.open_pulls_onto("feature/a")
    hub[f"{hub.base}/pulls"] = {"sequence": [[pull(n, base="feature/a") for n in range(1, 101)] * 11]}
    with pytest.raises(_github.NotChecked, match="more than 1000"):
        gh.open_pulls_onto("feature/a")


def test_every_page_of_a_list_is_read(hub, gh):
    hub.pulls(*[pull(n, ref=f"b{n}", base="feature/a") for n in range(1, 251)])
    assert len(gh.open_pulls_onto("feature/a")) == 250


# requirement: plugin-distribution / GitHub checks work through a gh.cmd shim on Windows
def test_every_call_passes_the_cmd_shim_check_and_an_ampersand_branch_is_not_checked(monkeypatch, gh, hub):
    """`gh` is `gh.cmd`: the refusal runs as `_proc.run` runs it, before anything starts."""
    answer_for = _github._proc.run

    def run(tool, args, **kw):
        refused = _github._proc.cmd_shim_refusal("gh.cmd", args) if tool == "gh" else None
        if refused:
            raise OSError(refused)
        return answer_for(tool, args, **kw)

    monkeypatch.setattr(_github._proc, "run", run)
    hub.pulls(pull(7), pull(8, ref="feature/b", base="feature/a"))
    hub[f"{hub.base}/commits/{SHA}/check-runs"] = answer("check_runs")
    hub[f"{hub.base}/pulls/7/merge-async/u-1"] = {"status": "failed"}
    assert gh.pull(7).number == 7
    assert gh.pulls_from("feature/a").number == 7
    assert len(gh.open_pulls_onto("feature/a")) == 1
    assert gh.commit_list(SHA, "check-runs", "check_runs")[1] is None
    assert gh.merge_result(7, "u-1") == {"status": "failed"}
    before = len(hub.calls)
    with pytest.raises(_github.NotChecked, match="cmd.exe"):
        gh.open_pulls_onto("x&calc")
    assert len(hub.calls) == before
