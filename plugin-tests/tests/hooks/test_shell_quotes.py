"""Tests for `_shell_quotes.py`: a quote that is plain text to the shell must not hide
the command after it from the guards.
"""

from __future__ import annotations

import io
import json
import sys
import time

import pytest

from ask_destructive_git_harness import _HOOKS_DIR, _run, hook
import _shell_quotes as quotes
import _shell_read as shell

_MERGE = "gh pr merge 5 -t 'x'"
_FORCE = "git push --force origin 'x'"

_BEFORE = [
    'gh pr comment 5 --body "It\'s ready" && ',
    'echo "say \\"it\'s\\"" ; ',
    'echo "5\\" pipe" "a" ; ',
    "echo $'it\\'s' && ",
    "echo it\\'s && ",
    'echo 5\\" && echo "a" && ',
    "# don't delete the branch\n",
    '# a 5" pipe\n',
    "git status # it's fine\n",
    "cat > f <<EOF\nIt's ready\nEOF\n",
    "cat > f <<'E-1' 2>&1\nIt's ready\nE-1\n",
    "cat <<A <<-B\nit's\nA\nfine\n\tB\n",
    "bash <<'EOF'\necho \"it's\" # don't\nEOF\n",
    "BODY=\"$(cat <<'EOF'\nIt's ready (x\nEOF\n)\"; ",
    'echo "$(gh x --jq ".a | \\"it\'s\\"")" ; ',
    "gh pr comment 5 --body @'\nIt's ready\n'@\n",
    'gh pr comment 5 --body @"\nA 5" pipe, it\'s ready\n"@\n',
]


# requirement: git-guards / A quote inside text does not hide the command after it
@pytest.mark.parametrize("after", [_MERGE, _FORCE, _MERGE.replace("'", '"')])
@pytest.mark.parametrize("before", _BEFORE)
def test_a_quote_that_is_text_does_not_hide_the_next_command(before, after, monkeypatch, capsys):
    payload = _run(before + after, monkeypatch, capsys)
    assert payload is not None, before
    assert payload["hookSpecificOutput"]["permissionDecision"] == "ask"


@pytest.mark.parametrize(
    "command",
    [
        "bash <<'EOF'\ngit commit -m \"it's\" && " + _FORCE + "\nEOF",
        'bash -c "echo \\"it\'s\\" && ' + _FORCE + '"',
        "echo \"it's\" && bash -c 'git push --force' && echo 'x'",
        "X=push; echo \"it's\"; git $X --force; echo 'x'",
        "echo \"it's\" && gh api -X PUT repos/o/r/pulls/27/merge -f a='x'",
        # one override covers one merge, not the hidden second
        "ALLOW_PR_MERGE=1 gh pr merge 1 -b \"it's\" && " + _MERGE,
    ],
)
def test_a_hidden_command_is_read_wherever_it_runs(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is not None


# requirement: git-guards / A quote inside text does not hide the command after it
@pytest.mark.parametrize(
    "command",
    [
        "git commit -m \"don't git push --force\" && echo 'x'",
        "git commit -m \"it's\"",
        "# don't git push --force\necho 'x'",
        "cat > n.md <<'EOF'\nDon't run git push --force\nEOF\necho 'x'",
        # one single-quoted word to the shell, which never runs the push
        "echo don't && git push --force origin main && echo won't",
        "ALLOW_PR_MERGE=1 gh pr merge 1 -b \"it's\" -t 'x'",
        "bash -c \"git commit -m 'it is git push --force later'\"",
    ],
)
def test_text_that_stays_quoted_raises_no_prompt(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None


def test_a_command_the_plain_reading_gets_right_is_read_once():
    for command in ("git commit -m \"it's\"", "echo 'a \"b' && ls", "git push origin main", "# don't\nls"):
        assert quotes.reread(command) is None, command
        assert shell.expand(command) == ((command,), None)


def test_the_second_reading_keeps_offsets_and_line_breaks():
    command = "echo \"it's\"\r\ncat <<E\r\nDon't $(git push -f)\r\nE\r\n" + _MERGE
    level, scanned = quotes.reread(command)
    assert len(level) == len(scanned) == len(command)
    assert [i for i, c in enumerate(level) if c in "\r\n"] == [i for i, c in enumerate(command) if c in "\r\n"]
    assert "$(git push -f)" in level and "Don" not in level


def test_the_plain_reading_is_kept_beside_the_second():
    """PowerShell ends the first string at `\\"`, so the push runs there. The
    plain reading sees it and the second does not."""
    command = 'echo "C:\\x\\" ; git push --force ; echo "it\'s"; ls \'x\''
    assert shell.expand(command)[0][0] == command
    assert hook._reasons(command, ".")


def _dispatch(command, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(_HOOKS_DIR))
    import importlib.util

    spec = importlib.util.spec_from_file_location("bash_dispatch", _HOOKS_DIR / "dispatch-bash-pretooluse.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    stdin = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "."})
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    code = mod.main()
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# requirement: git-guards / A quote inside text does not hide the command after it
def test_the_other_guards_read_past_the_apostrophe(monkeypatch, capsys):
    hidden = "git commit --allow-empty -m 'fix: review round 2'"
    assert _dispatch(hidden, monkeypatch, capsys)[0] == 2
    assert _dispatch('echo "it\'s" && ' + hidden, monkeypatch, capsys)[0] == 2


def test_a_command_too_long_to_read_twice_asks(monkeypatch, capsys):
    command = "echo \"it's\"; " + "ls; " * (shell._REREAD_MAX // 4) + "git push --force origin 'x'"
    _code, out, _err = _dispatch(command, monkeypatch, capsys)
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_many_bodies_with_an_apostrophe_stay_within_the_caps():
    """A second reading brings its own room: it must not use up the plain one's."""
    script = "echo 'it'\\''s'; git status; " * 300
    command = 'echo "it\'s"; bash -c "' + script + "\"; echo 'x'"
    assert shell.expand(command)[1] is None
    assert shell.guard_parts(command)[1] is True


@pytest.mark.parametrize("unit", ['"$(', "<<E ", "@'\n", "\\'", "$'", "#'\n", "cat <<E\nit's\nE\n", '"\\"', "'\"", "`'"])
def test_the_second_reading_is_linear(unit):
    command = "echo \"it's\"; " + unit * (200_000 // len(unit)) + " git 'x'"
    started = time.process_time()
    quotes.reread(command)
    assert time.process_time() - started < 5
