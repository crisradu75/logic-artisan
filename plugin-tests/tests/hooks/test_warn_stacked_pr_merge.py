"""Tests for the warn-stacked-pr-merge PreToolUse hook.

Unit-tests the pure decision logic — does a command warrant the stacked-child
check (`_wants_stacked_check`), and which PR number does it target
(`_merge_target`): `feature/foo-2` must not read as PR "2", a bare number in a
chained `&& …` command is not the merge target, and `--delete-branch=false` is not a
hazard. Then runs `main()` against `fake_github.FakeGitHub`: a merge or an API deletion
of a branch with open PRs on it warns, and a check that could not run says so.
"""

import importlib.util
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from time_budget import budget
from test_ask_destructive_git_api_merges import _PR, _SPELLINGS as MERGE_SPELLINGS
from fake_github import NAME, OWNER, FakeGitHub, error, pull

_HOOK = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks" / "warn-stacked-pr-merge.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("warn_stacked_pr_merge", _HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hook = _load_module()


# --------------------------------------------------------------------------- #
# _wants_stacked_check
# --------------------------------------------------------------------------- #

# requirement: guard-warnings / Deleting the base of a stacked pull request warns
def test_wants_check_explicit_number_and_delete_branch():
    assert hook._wants_stacked_check("gh pr merge 305 --squash --delete-branch")


def test_wants_check_short_delete_flag():
    assert hook._wants_stacked_check("gh pr merge --squash -d")


def test_wants_check_requires_delete_branch():
    assert not hook._wants_stacked_check("gh pr merge 42 --squash")


def test_wants_check_requires_gh_pr_merge():
    assert not hook._wants_stacked_check("git merge 305 --delete-branch")
    assert not hook._wants_stacked_check("gh pr view 305")
    assert not hook._wants_stacked_check("echo gh pr merge is a string")  # not the command


@pytest.mark.parametrize("exe", ["gh", "gh.exe", "gh.cmd", "GH", "GH.EXE", "Gh.Cmd"])
def test_wants_check_covers_every_runnable_gh_spelling(exe):
    """`_GH_MERGE` was the last bare command-token regex in the tree.

    `ask-destructive-git._GH_PR_MERGE` already carried the extension forms for
    the Windows reason `GIT_CMD` was introduced, so `gh.exe pr merge
    --delete-branch` prompted there and was invisible here — in the tool this
    plugin uses for every PR operation.
    """
    assert hook._wants_stacked_check(f"{exe} pr merge 305 --squash --delete-branch")


def test_wants_check_gh_spelling_does_not_over_match():
    """The allow half: a longer name must not satisfy the widened token."""
    assert not hook._wants_stacked_check("mygh pr merge 305 --delete-branch")
    assert not hook._wants_stacked_check("gh.py pr merge 305 --delete-branch")


def test_wants_check_delete_branch_false_is_not_a_hazard():
    assert not hook._wants_stacked_check("gh pr merge 305 --delete-branch=false")
    assert not hook._wants_stacked_check("gh pr merge 305 --delete-branch=0")
    assert not hook._wants_stacked_check("gh pr merge 305 --delete-branch=no")


def test_wants_check_delete_branch_true_is_a_hazard():
    assert hook._wants_stacked_check("gh pr merge 305 --delete-branch=true")


# --------------------------------------------------------------------------- #
# _merge_target
# --------------------------------------------------------------------------- #

def _target(command: str) -> "str | None":
    return hook._merge_target(command)[0]


def test_target_leading_number():
    assert _target("gh pr merge 305 --squash --delete-branch") == "305"


def test_target_trailing_number():
    assert _target("gh pr merge --delete-branch 42") == "42"


def test_target_no_positional_is_none():
    assert _target("gh pr merge --squash -d") is None


def test_target_branch_name_digit_is_not_a_pr_number():
    # feature/foo-2 must NOT be read as PR "2" (the documented footgun).
    assert _target("gh pr merge feature/foo-2 --delete-branch") == "feature/foo-2"


def test_target_ignores_number_in_chained_command():
    # A bare number after && / ; belongs to a different command, not the merge.
    assert _target("gh pr merge --squash -d && echo 99") is None
    assert _target("gh pr merge 305 --delete-branch && echo 99") == "305"
    assert _target("gh pr merge --squash -d ; sleep 99") is None


# --------------------------------------------------------------------------- #
# main() — fail-safe on odd payloads (no crash, no output, exit 0)
# --------------------------------------------------------------------------- #

def test_main_exits_zero_on_non_object_json(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("42"))  # valid JSON, not an object
    assert hook.main() == 0
    assert capsys.readouterr().err == ""


def test_main_exits_zero_on_malformed_json(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("{not json"))
    assert hook.main() == 0
    assert capsys.readouterr().err == ""


def test_main_no_op_on_unrelated_command(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO('{"tool_input": {"command": "git status"}}'))
    assert hook.main() == 0
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize(
    "payload",
    [
        '{"tool_input": "git status"}',   # a string
        '{"tool_input": ["git status"]}',  # a list
        '{"tool_input": 7}',
        '{"tool_input": null}',
        "{}",                              # absent entirely
    ],
)
def test_main_exits_zero_on_a_non_dict_tool_input(payload, monkeypatch, capsys):
    # `(payload.get("tool_input") or {}).get(...)` passed the truthiness test on
    # a non-dict and then raised AttributeError. The blast radius was far wider
    # than this hook: `run_hook` catches it, the dispatcher exits 1, and EVERY
    # Bash call in the session gets a hook-error traceback — from a hook that
    # only ever warns.
    monkeypatch.setattr("sys.stdin", io.StringIO(payload))
    assert hook.main() == 0
    assert capsys.readouterr().err == ""


def test_main_exits_zero_on_a_non_string_command(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO('{"tool_input": {"command": 42}}'))
    assert hook.main() == 0
    assert capsys.readouterr().err == ""


# --------------------------------------------------------------------------- #
# The command parsing, edge by edge
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize(
    "cmd",
    [
        "gh pr merge 3 --foo-d",              # `-d` inside another flag
        "gh pr merge 3 -bd",                  # `-b` takes a value: a body of "d", not a delete
        "gh pr merge 3 -td",                  # `-t` takes a value: a subject of "d"
        "gh pr merge 3 --delete-branches",
        "gh pr merge 3 --delete-branchx",
    ],
)
def test_wants_check_does_not_match_lookalike_flags(cmd):
    assert not hook._wants_stacked_check(cmd)


# gh's flag parser clusters short boolean flags, so these all delete the branch (review of #554).
@pytest.mark.parametrize("flags", ["-sd", "-ds", "-md", "-rd", "-dd", "-d -s"])
def test_wants_check_clustered_short_delete_flags(flags):
    assert hook._wants_stacked_check(f"gh pr merge 3 {flags}")


def test_wants_check_delete_branch_flag_at_the_very_start_or_end():
    assert hook._wants_stacked_check("gh pr merge 3 -d")
    assert hook._wants_stacked_check("gh pr merge -d 3")
    assert hook._wants_stacked_check("gh pr merge 3 --delete-branch")
    for end in (";", "&& x", "|| x", ")"):
        assert hook._wants_stacked_check(f"gh pr merge 3 --delete-branch{end}")
        assert hook._wants_stacked_check(f"gh pr merge 3 -sd{end}")


def test_wants_check_gh_must_start_a_word_and_pr_merge_must_end_one():
    assert not hook._wants_stacked_check("xgh pr merge 3 -d")
    assert not hook._wants_stacked_check("gh pr mergeall 3 -d")
    assert not hook._wants_stacked_check("gh pr  3 merge -d")


def test_wants_check_needs_both_halves_not_either():
    assert not hook._wants_stacked_check("gh pr merge 3 --squash")        # no delete flag
    assert not hook._wants_stacked_check("gh pr view 3 --delete-branch")  # not a merge


def test_wants_check_only_the_exact_false_values_cancel_the_flag():
    assert hook._wants_stacked_check("gh pr merge 3 --delete-branch=falsey")


def test_target_number_must_stand_alone_between_spaces():
    assert _target("gh pr merge 42abc -d") == "42abc"
    assert _target("gh pr merge abc42 -d") == "abc42"
    assert _target("gh pr merge -d 42") == "42"
    assert _target("gh pr merge 42") == "42"


@pytest.mark.parametrize("op", ["&&", "||", ";", "|"])
def test_target_stops_at_every_shell_operator(op):
    assert _target(f"gh pr merge -d {op} echo 99") is None
    assert _target(f"gh pr merge 7 -d {op} echo 99") == "7"


@pytest.mark.parametrize("command,target,repo", [
    ('gh pr merge "42" -d', "42", None),
    ("gh pr merge -b 'fixes 9' -t 8 --body-file 7 --subject=6 42 -d", "42", None),
    ("gh pr merge -sdR o/r 42", "42", "o/r"),
    ("gh pr merge 42 -d --repo=ghe.example.com/o/r", "42", "ghe.example.com/o/r"),
    ("GH_REPO=o/r gh pr merge 42 -d", "42", "o/r"),
    ("export GH_REPO='o/r'; gh pr merge 42 -d", "42", "o/r"),
    ("GH_REPO=o/r \\\n gh pr merge 42 -d", "42", "o/r"),
    ("GH_REPO=a/b gh pr view 1; gh pr merge 42 -d", "42", None),
    ("GH_REPO=a/b gh pr merge 42 -d -R o/r", "42", "o/r"),
    ("gh pr merge -d > 7 2>&1", None, None),
    ("gh pr merge -d -- 42", "42", None),
    ("gh pr merge -d # land 42 -R o/r", None, None),
])
def test_target_and_repository_are_read_as_gh_reads_them(command, target, repo):
    assert hook._merge_target(command) == (target, repo)


def test_target_of_a_command_that_is_not_a_merge_is_none():
    assert _target("git status 42") is None
    assert _target("gh pr view 42") is None


# --------------------------------------------------------------------------- #
# main() against GitHub's answers
# --------------------------------------------------------------------------- #

MERGE = "gh pr merge 305 --squash --delete-branch"
MERGE_HERE = "gh pr merge --squash --delete-branch"
BASE = f"repos/{OWNER}/{NAME}"
REF = f"{BASE}/git/refs/heads/feature/base"
UNSURE = "[warn-stacked-pr-merge] could not check whether open PRs are based on the branch this command deletes: "


@pytest.fixture
def hub(monkeypatch) -> FakeGitHub:
    """PR 305's branch is `feature/base`, and open PRs 42 and 43 are based on it."""
    github, _ = hook._reader(None, time.monotonic() + 5)
    hub = FakeGitHub().patch(monkeypatch, github)
    hub.pulls(pull(305, ref="feature/base"), pull(42, ref="feature/x", base="feature/base"),
              pull(43, ref="feature/y", base="feature/base"), pull(7, ref="feature/z", base="feature/here"),
              pull(44, "CLOSED", ref="feature/w", base="feature/base"))
    monkeypatch.setattr(hook, "_current_branch", lambda cwd, deadline: "feature/here")
    return hub


@pytest.fixture
def warned(monkeypatch, capsys):
    """Run main() on a command: it always exits 0 and prints nothing on stdout. Returns stderr."""
    def run(command: str, **payload) -> str:
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"tool_input": {"command": command}, **payload})))
        assert hook.main() == 0
        said = capsys.readouterr()
        assert said.out == ""
        return said.err
    return run


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
def test_a_numbered_merge_names_every_open_pr_on_that_prs_branch(hub, warned):
    err = warned(MERGE)
    assert err.startswith("[warn-stacked-pr-merge] 'feature/base' is the base of open PR(s) #42, #43. ")
    assert "Retarget FIRST: gh api -X PATCH repos/<owner>/<repo>/pulls/<child> -f base=<base>" in err
    assert "gh pr edit" not in err


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
def test_a_merge_with_no_number_uses_the_session_branch_and_directory(hub, warned, monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr(hook, "_current_branch", lambda cwd, deadline: asked.append(cwd) or "feature/here")
    assert "'feature/here' is the base of open PR(s) #7." in warned(MERGE_HERE, cwd=str(tmp_path))
    for odd in ("", 5, ["x"], None):
        assert "#7" in warned(MERGE_HERE, cwd=odd)
    assert asked == [str(tmp_path), None, None, None, None]


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_nothing_stacked_says_nothing(hub, warned):
    hub.pulls(pull(305, ref="feature/base"))
    assert warned(MERGE) == "" and warned(f"gh api -X DELETE {REF}") == ""
    assert hub.calls


API_DELETIONS = [
    f"gh api -X DELETE {REF}",
    f"gh api {REF} -X DELETE",
    f"gh api -XDELETE {REF}",
    f"gh api -X=DELETE {REF}",
    f"gh api --method DELETE {REF}",
    f"gh api --method=delete {REF}",
    f"gh api -iX DELETE {REF}",
    f"gh api -X 'DELETE' \"{REF}\"",
    f"gh.exe api -X DELETE {REF}",
    f"gh.cmd api -X DELETE {REF}",
    f"/usr/bin/gh api -X DELETE {REF}",
    f"gh api -X DELETE /{REF}",
    f"gh api -X DELETE https://api.github.com/{REF}",
    f"gh api --hostname github.com -X DELETE {REF}",
    f"gh api --hostname=github.com -X DELETE {REF}",
    "gh api -X DELETE 'repos/{owner}/{repo}/git/refs/heads/feature/base'",
    "gh api -X DELETE repos/:owner/:repo/git/refs/heads/feature/base",
    f"gh api -X DELETE {BASE}/git/refs/heads/feature%2Fbase",
    f"gh api -H 'Accept: application/json' -X DELETE {REF} --silent",
    f"gh api -X DELETE {REF} > out.txt 2>&1",
    f"gh api -X DELETE \\\n  {REF}",
    f"git push && gh api -X DELETE {REF}; echo done",
    f"echo $(gh api -X DELETE {REF})",
    f"echo `gh api -X DELETE {REF}`",
    f"M=DELETE; gh api -X $M {REF}",
    f"gh api -X DELETE `\n  {REF}",
]


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
@pytest.mark.parametrize("command", API_DELETIONS)
def test_an_api_deletion_warns_in_every_spelling(hub, warned, command: str):
    err = warned(command)
    assert "'feature/base' is the base of open PR(s) #42, #43. Deleting that branch CLOSES them" in err, err
    assert err.count("[warn-stacked-pr-merge]") == 1


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
@pytest.mark.parametrize("command", [spelling for spelling in MERGE_SPELLINGS if f"{_PR}merge" in spelling])
def test_a_deletion_is_never_missed_in_a_spelling_the_merge_guard_reads(command: str, monkeypatch):
    """Each spelling the merge guard is tested on, made a branch deletion. A wrapped one reaches the
    hook unwrapped, through the dispatcher."""
    command = command.replace(f"{_PR}merge-async", f"{_PR}merge").replace(f"{_PR}merge", REF)
    command = command.replace("PUT", "DELETE").replace("put", "delete")
    if command.startswith(("bash -c", "eval", "pwsh")):
        command = "gh" + command.partition("gh")[2].rstrip("\"'")
    assert hook._api_deletions(command), command


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
@pytest.mark.parametrize("wrap", ['bash -c "{}"', "eval '{}'", 'pwsh -Command "{}"'])
def test_a_wrapped_deletion_warns_through_the_dispatcher(tmp_path, wrap: str):
    hub = FakeGitHub()
    hub.on_path(tmp_path / "bin")
    hub.pulls(pull(42, ref="feature/x", base="feature/base"))
    payload = {"tool_name": "Bash", "tool_input": {"command": wrap.format(f"gh api -X DELETE {REF}")}}
    done = subprocess.run([sys.executable, str(_HOOK.with_name("dispatch-bash-pretooluse.py"))],
                          input=json.dumps(payload), env={**os.environ, "PATH": hub.path()},
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert "is the base of open PR(s) #42" in done.stdout + done.stderr


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_a_deletion_whose_quoting_hides_its_route_could_not_be_checked(hub, warned):
    err = warned(f'gh api -X DELETE -f ("a=" + $b) {REF}')
    assert err.startswith(UNSURE) and "quoting" in err


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
@pytest.mark.parametrize("branch", ["{branch}", ":branch"])
def test_the_branch_gh_fills_in_is_the_current_one(hub, warned, branch: str):
    assert "'feature/here' is the base of open PR(s) #7." in warned(
        f"gh api -X DELETE 'repos/{{owner}}/{{repo}}/git/refs/heads/{branch}'")


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
def test_an_api_deletion_is_looked_up_in_the_repository_and_host_it_names(monkeypatch, warned):
    github, _ = hook._reader(None, time.monotonic() + 5)
    hub = FakeGitHub(host="ghe.example.com", owner="team", name="app").patch(monkeypatch, github)
    hub.pulls(pull(42, base="feature/base", repo="team/app"))
    hub.set(browse={"code": 1, "out": "", "err": "the checkout is not asked"})
    for command in ("gh api --hostname ghe.example.com -X DELETE repos/team/app/git/refs/heads/feature/base",
                    "gh api -X DELETE https://ghe.example.com/api/v3/repos/team/app/git/refs/heads/feature/base"):
        assert "#42" in warned(command)


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
@pytest.mark.parametrize("command", [
    "git status",
    "gh pr merge 305 --squash",
    "gh pr merge 305 --delete-branch=false",
    f"gh api {REF}",
    f"gh api -X GET {REF}",
    f"gh api -X PATCH {REF} -f sha=abc",
    f"gh api {BASE}/git/refs -f ref=refs/heads/feature/base -f sha=abc",
    f"gh api {BASE}/git/ref/heads/feature/base",
    f"gh api -X DELETE {BASE}/git/refs/tags/v1",
    f"gh api -X DELETE {BASE}/issues/comments/5",
    f"gh api {REF} > $OUT",
    f"echo 'gh api' && curl -X DELETE https://example.com/{REF}",
])
def test_another_command_says_nothing_and_asks_github_nothing(hub, warned, command: str):
    assert warned(command) == ""
    assert hub.calls == []


# requirement: guard-warnings / A stacked pull request check that could not run says so
@pytest.mark.parametrize("command", [
    f'gh api -X DELETE "{BASE}/git/refs/heads/$BRANCH"',
    f"gh api -X DELETE {BASE}/git/refs/heads/$(git branch --show-current)",
    "gh api -X DELETE repos/$REPO/git/refs/heads/feature/base",
    "gh api -X DELETE repos/$O/$R/git/refs/heads/feature/base",
    f"gh api -X DELETE {BASE}/git/refs/$REF",
    f"cat gone | xargs -I{{}} gh api -X DELETE {BASE}/git/refs/heads/{{}}",
    f"cat gone | xargs -I{{}} gh api -X DELETE {BASE}/git/refs/{{}}",
    "gh pr merge $PR --merge --delete-branch",
    'gh pr merge "$PR" -d',
    "gh pr merge $(gh pr view --json number -q .number) -d",
    "gh pr merge 305 -d --repo $REPO",
    "xargs -I{} sh -c 'echo $x; gh pr merge {} -d'",
    "GH_REPO=$REPO gh pr merge 305 -d",
    "gh pr merge 305 -d --repo $O/$R",
])
def test_a_branch_or_repository_only_the_shell_knows_could_not_be_checked(hub, warned, command: str):
    err = warned(command)
    assert err.startswith(UNSURE) and err.count(UNSURE) == 1 and ("$" in err or "{}" in err)
    assert "is written as" in err and hub.calls == []


# requirement: guard-warnings / A stacked pull request check that could not run says so
@pytest.mark.parametrize("command", ["echo 5 | xargs gh pr merge -d", "xargs -I{} gh pr merge {} -d < prs",
                                     "echo 5 | xargs \\\n  gh pr merge -d"])
def test_a_pull_request_xargs_fills_in_could_not_be_checked(hub, warned, command: str):
    assert "xargs fills in the pull request" in warned(command) and hub.calls == []


def test_a_long_command_is_read_in_time():
    for text in ("GH_REPO=", "export GH_REPO=", "gh pr merge 5 ", "gh pr merge -d;", "# "):
        command = text * (100_000 // len(text)) + "; gh pr merge 5 -d"
        began = time.monotonic()
        merges = list(hook._merges(command))
        for merge in merges:
            hook._merge_target(*merge)
        assert time.monotonic() - began < budget(2), text


# requirement: guard-warnings / Deleting the base of a stacked pull request warns
@pytest.mark.parametrize("command", [
    'gh pr merge "305" -d',
    "gh pr merge '#305' -d",
    "gh pr merge feature/base --delete-branch",
    f"gh pr merge https://github.com/{OWNER}/{NAME}/pull/305 -d",
    f"gh pr merge 305 -d -R {OWNER}/{NAME}",
    "gh pr merge 7 --merge && gh pr merge 305 -d",
    "gh pr merge 305 --delete-branch; echo done",
    "gh pr merge 305 --delete-branch>log",
])
def test_a_merge_is_looked_up_however_its_pull_request_is_named(hub, warned, command: str):
    err = warned(command)
    assert "'feature/base' is the base of open PR(s) #42, #43." in err and err.count("[warn") == 1


# requirement: plugin-distribution / GitHub is read on the repository and host gh resolves
@pytest.mark.parametrize("command", [
    "gh pr merge 12 --repo ghe.example.com/team/app --delete-branch",
    "GH_REPO=ghe.example.com/team/app gh pr merge 12 -d",
    "gh pr merge https://ghe.example.com/team/app/pull/12 -d",
    "export GH_REPO=ghe.example.com/team/app; gh pr merge 1 --merge && gh pr merge 12 -d",
])
def test_a_merge_in_a_named_repository_is_looked_up_there(monkeypatch, warned, command: str):
    github, _ = hook._reader(None, time.monotonic() + 5)
    hub = FakeGitHub(host="ghe.example.com", owner="team", name="app").patch(monkeypatch, github)
    hub.pulls(pull(12, ref="feature/x", repo="team/app"), pull(99, base="feature/x", repo="team/app"))
    hub.set(browse={"code": 1, "out": "", "err": "the checkout is not asked"})
    assert "'feature/x' is the base of open PR(s) #99." in warned(command)


# requirement: guard-warnings / A stacked pull request check that could not run says so
@pytest.mark.parametrize("command", [MERGE, f"gh api -X DELETE {REF}"])
@pytest.mark.parametrize("said,reason", [
    (error(403, "Refused"), "Refused (HTTP 403)"),
    (error(404, "Not Found"), "(HTTP 404)"),
    (error(502, "Bad"), "(HTTP 502)"),
    ({"raw": {"code": 0, "out": "{not json", "err": ""}}, ""),
    ({"number": 42}, ""),
    ([1, "not a record"], ""),
    ([{**pull(42, base="feature/base", listed=True), "number": "42"}], "number"),
])
def test_an_answer_that_is_refused_or_unreadable_could_not_be_checked(hub, warned, command: str, said, reason: str):
    hub[f"{BASE}/pulls"] = said
    err = warned(command)
    assert err.startswith(UNSURE) and reason in err and err.count("\n") == 1, err


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_a_pull_request_that_is_not_there_could_not_be_checked(hub, warned):
    err = warned("gh pr merge 999 --delete-branch")
    assert err.startswith(UNSURE) and "999" in err


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_without_gh_installed_the_check_says_so(hub, warned, monkeypatch):
    monkeypatch.setattr(sys.modules["_github"]._proc, "find_program", lambda name: None)
    err = warned(MERGE)
    assert err.startswith(UNSURE) and "not found on PATH" in err


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_a_reader_that_does_not_load_could_not_be_checked(warned, monkeypatch):
    monkeypatch.setitem(sys.modules, "_github", None)
    err = warned(MERGE)
    assert err.startswith(UNSURE) and "_github" in err


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_a_command_too_long_to_read_to_its_end_says_so(hub, warned, monkeypatch):
    monkeypatch.setattr(hook, "_API_READ_LIMIT", 0)
    monkeypatch.setattr(hook, "_API_READ_FLOOR", 10)
    assert "too long to read to its end" in warned(f"gh api -X DELETE {REF}")


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_one_check_that_fails_does_not_hide_the_other(hub, warned):
    err = warned(f"gh pr merge 999 --delete-branch && gh api -X DELETE {REF}")
    assert UNSURE in err and "#42, #43" in err


# requirement: guard-warnings / A stacked pull request check that could not run says so
def test_no_check_starts_once_the_time_is_up(hub, warned, monkeypatch):
    asked = []

    def slow(cwd, deadline, **check):
        asked.append(check)
        time.sleep(0.3)

    monkeypatch.setattr(hook, "_warn_if_stacked", slow)
    monkeypatch.setattr(hook, "_TIME_LIMIT_SECONDS", 0.5)
    err = warned("".join(f"gh pr merge {n} -d;" for n in range(50)))
    assert len(asked) <= 2 and err.count(UNSURE) == 1 and "time limit" in err


# requirement: guard-warnings / A stacked pull request check that could not run says so
@pytest.mark.skipif(os.name == "nt", reason="the stub is a POSIX script")
def test_a_gh_that_never_answers_ends_within_the_declared_time(tmp_path):
    stub = tmp_path / "gh"
    stub.write_text("#!/bin/sh\nexec sleep 60\n", encoding="utf-8")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    # Two checks, so a limit that each call or each check had to itself would run past it.
    payload = {"tool_input": {"command": f"{MERGE}; gh api -X DELETE {REF}"}}
    began = time.monotonic()
    done = subprocess.run([sys.executable, str(_HOOK)], input=json.dumps(payload), env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    assert time.monotonic() - began < hook.HOOK_WORST_CASE_SECONDS
    assert done.returncode == 0 and done.stdout == "" and done.stderr.count(UNSURE) == 2


# requirement: guard-warnings / A stacked pull request check that could not run says so
@pytest.mark.skipif(os.name != "nt", reason="cmd.exe runs a .cmd file on Windows only")
def test_a_gh_cmd_shim_never_runs_a_branch_name_as_a_command(monkeypatch, tmp_path, warned):
    """A branch name can be another person's, and may hold `&`. Through a `gh.cmd` shim it would run
    as a command (here the payload only writes a marker). The call is refused, and said not to have run."""
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh.cmd").write_text("@echo off\r\necho []\r\n", encoding="ascii")
    monkeypatch.setenv("PATH", str(tools))
    monkeypatch.setenv("PATHEXT", ".EXE;.CMD")
    monkeypatch.chdir(tmp_path)
    err = warned(f'gh api -X DELETE "{BASE}/git/refs/heads/x&echo.>marker.txt"')
    assert not (tmp_path / "marker.txt").exists(), "the branch name ran as a command"
    assert err.startswith(UNSURE)


# --------------------------------------------------------------------------- #
# The session's branch
# --------------------------------------------------------------------------- #


def _fake_git(monkeypatch, code=0, stdout="", raises=None):
    seen = {}

    def run(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        if raises is not None:
            raise raises
        return subprocess.CompletedProcess(argv, code, stdout, "")

    monkeypatch.setattr(hook.subprocess, "run", run)
    return seen


def test_current_branch_asks_git_in_the_given_directory(monkeypatch):
    seen = _fake_git(monkeypatch, 0, "feature/x\n")
    assert hook._current_branch("/work/tree", time.monotonic() + 1) == "feature/x"
    assert seen["argv"] == ["git", "-C", "/work/tree", "rev-parse", "--abbrev-ref", "HEAD"]
    assert 0 < seen["kw"]["timeout"] <= 1
    assert hook._current_branch(None, time.monotonic() + 100) == "feature/x"
    assert seen["argv"] == ["git", "rev-parse", "--abbrev-ref", "HEAD"]
    assert seen["kw"]["timeout"] == 3


# requirement: guard-warnings / A stacked pull request check that could not run says so
@pytest.mark.parametrize("git", [
    {"code": 128, "stdout": "partial"},
    {"stdout": ""},
    {"stdout": "HEAD\n"},                      # detached
    {"raises": OSError("no git")},
    {"raises": subprocess.TimeoutExpired("git", 3)},
])
def test_a_session_branch_git_cannot_name_could_not_be_checked(monkeypatch, git: dict):
    _fake_git(monkeypatch, **git)
    with pytest.raises(hook._Unsure):
        hook._current_branch(None, time.monotonic() + 1)
