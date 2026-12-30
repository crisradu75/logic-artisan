"""Tests for `ask-destructive-git.py`: a flag kept from the reader by where the line
breaks or by a redirection in front of it.

PowerShell continues a line with a backtick, and the `&` of `2>&1`, `<&-` or `&>log` is
part of a redirection, not the end of the command. Both used to cut the command short,
so the flag after them was never read. The backtick is joined only for a command the
PowerShell tool runs: in bash a backtick at a line end closes a command substitution.
Helpers are in `ask_destructive_git_harness.py`.
"""

from __future__ import annotations

import io
import json
import subprocess
import time
import sys

import pytest
from time_budget import budget

from ask_destructive_git_harness import _reason, _run, hook  # noqa: F401

import _destructive_git_reasons as reasons  # noqa: E402
import _shell_text as shell_text  # noqa: E402


def _run_tool(tool: str, command: str, monkeypatch, capsys, cwd: str | None = None) -> dict | None:
    payload: dict = {"tool_name": tool, "tool_input": {"command": command}}
    if cwd is not None:
        payload["cwd"] = cwd
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert hook.main() == 0
    out = capsys.readouterr().out.strip()
    return json.loads(out) if out else None


def _untracked(path) -> str:
    subprocess.run(["git", "init", "-q", str(path)], check=True, capture_output=True)
    (path / "new.txt").write_text("untracked\n", encoding="utf-8")
    return str(path)


_POWERSHELL_BREAKS = [
    "git push origin feat `\n --force",
    "git push `\n origin feat `\n --force",
    "git push origin feat `\r\n --force",
    "git `\n push --force origin feat",
    "git -C . `\n push --force origin feat",
    "git reset `\n --hard HEAD~1",
    "git branch `\n -D old",
]


# requirement: git-guards / A force-push, hard reset or forced branch delete asks first
@pytest.mark.parametrize("command", _POWERSHELL_BREAKS)
def test_a_flag_after_a_powershell_line_break_asks(command, monkeypatch, capsys):
    assert _run_tool("PowerShell", command, monkeypatch, capsys) is not None, command


@pytest.mark.parametrize("command", [
    "git push origin feat\n echo --force",      # a bare newline still ends the command
    "git push origin feat\necho `\n --force",   # the continued line belongs to `echo`
    "git status `\n; echo --hard",
])
def test_a_powershell_flag_of_a_later_command_raises_no_prompt(command, monkeypatch, capsys):
    assert _run_tool("PowerShell", command, monkeypatch, capsys) is None, command


@pytest.mark.parametrize("command", [
    # A CLOSING backtick at a line end: the next line is another command.
    "out=`git push origin feat`\nrm --force out.log",
    "b=`git branch --show-current`\ngrep -D skip x f",
    "x=`git reset HEAD f`\nfoo --hard",
])
def test_in_bash_a_backtick_at_a_line_end_joins_nothing(command, monkeypatch, capsys):
    """Joined, each would ask about a flag that belongs to the next command."""
    for tool in ("Bash", None):
        payload = _run(command, monkeypatch, capsys) if tool is None else _run_tool(tool, command, monkeypatch, capsys)
        assert payload is None, (tool, command)


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("command", [
    "out=`git clean -fd`\necho -n done",
    "out=`git clean -n`\ngit clean -fd",
])
def test_in_bash_the_next_line_cannot_turn_a_clean_into_a_dry_run(command, tmp_path, monkeypatch, capsys):
    """Joined, the next line's `-n` read as this clean's dry run and the prompt was lost."""
    payload = _run_tool("Bash", command, monkeypatch, capsys, cwd=_untracked(tmp_path))
    assert payload is not None, command
    assert reasons.CLEAN_REASON in _reason(payload)


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("command", [
    # A backtick that ends a comment, or that another backtick escapes, continues nothing.
    "git clean -n # preview, then `git clean`\ngit clean -fd",
    "# dry run first: `git clean -n`\ngit clean -fd",
    "git clean -n # preview `\ngit clean -fd",
    "git clean -fd ``\nWrite-Host -n",
])
def test_in_powershell_a_backtick_that_continues_nothing_loses_no_prompt(command, tmp_path, monkeypatch, capsys):
    """Joined blindly, the other line's `-n` read as this clean's dry run."""
    payload = _run_tool("PowerShell", command, monkeypatch, capsys, cwd=_untracked(tmp_path))
    assert payload is not None, command
    assert reasons.CLEAN_REASON in _reason(payload)


@pytest.mark.parametrize("command", [
    'git commit -m "fix #12"; git push `\n --force origin feat',
    'Write-Host "#"; git reset `\n --hard HEAD~1',
])
def test_a_quoted_hash_does_not_hide_a_continued_flag(command, monkeypatch, capsys):
    assert _run_tool("PowerShell", command, monkeypatch, capsys) is not None, command


def test_many_backticks_cost_no_more_than_a_plain_command(monkeypatch, capsys):
    """A pattern that backtracked over a run of backticks took seconds here."""
    started = time.monotonic()
    assert _run_tool("PowerShell", "echo " + "`" * 40000, monkeypatch, capsys) is None
    assert time.monotonic() - started < budget(5)


def test_both_readings_share_one_deadline(tmp_path, monkeypatch, capsys):
    seen: list[float] = []
    real = hook._reasons

    def spy(command, cwd, notes=None, shared_start=None):
        seen.append(shared_start)
        return real(command, cwd, notes, shared_start)

    monkeypatch.setattr(hook, "_reasons", spy)
    _run_tool("PowerShell", "git status `\n -s", monkeypatch, capsys)
    assert len(seen) == 2 and seen[0] is not None and seen[0] == seen[1]


def test_a_powershell_command_is_read_joined_and_as_written(tmp_path, monkeypatch, capsys):
    """Each cause once, whichever reading found it."""
    command = "git clean -fd `\n --force; git push `\n --force origin feat"
    payload = _run_tool("PowerShell", command, monkeypatch, capsys, cwd=_untracked(tmp_path))
    reason = _reason(payload)
    assert reason.count(reasons.CLEAN_REASON) == 1 and "force" in reason


def test_joining_keeps_every_offset():
    command = "git push `\r\n origin `\n --force"
    joined = shell_text.join_powershell_lines(command)
    assert len(joined) == len(command) and "`" not in joined and "\n" not in joined
    assert shell_text.join_powershell_lines("out=`git status`; echo ok") == "out=`git status`; echo ok"


# requirement: git-guards / A force-push, hard reset or forced branch delete asks first
@pytest.mark.parametrize("command", [
    "git push origin feat 2>&1 --force",
    "git push &>push.log --force origin feat",
    "git push &>>push.log --force origin feat",
    "git push <&- --force origin feat",
    "git reset 2>&1 --hard HEAD~1",
    "git reset <&- --hard HEAD~1",
    "git branch 2>&1 -D old",
])
def test_a_flag_after_a_redirection_asks(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is not None, command


@pytest.mark.parametrize("command", [
    # `&` alone, `&&` and `|` still end the command.
    "git fetch & echo --force",
    "git push origin feat && echo --force",
    "git push origin feat 2>&1 && echo --force",
    "git push origin feat 2>&1 | grep --force",
    "git push origin feat &>push.log; echo --hard",
    "git push origin a >&2 & git status --force",
    "git push origin a & >f echo --force",
    # The redirection itself is not a flag.
    "git push origin feat 2>&1",
    "git push origin feat &>push.log",
    "git reset HEAD~1 2>&1",
])
def test_a_flag_of_a_later_command_still_raises_no_prompt(command, monkeypatch, capsys):
    """Non-vacuity partner: the wider tail must not reach into the next command."""
    assert _run(command, monkeypatch, capsys) is None, command


# requirement: git-guards / Discarding uncommitted work asks first
def test_a_discard_whose_paths_follow_a_redirection_asks(tmp_path, monkeypatch, capsys):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "f.txt").write_text("one\n", encoding="utf-8")
    git("add", "f.txt")
    git("commit", "-qm", "f")
    (tmp_path / "f.txt").write_text("two\n", encoding="utf-8")
    for command in ("git checkout &>log -- f.txt", "git checkout >& log -- f.txt"):
        payload = _run(command, monkeypatch, capsys, cwd=str(tmp_path))
        assert payload is not None, command
        assert reasons.DISCARD_REASON in _reason(payload)


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize("tool, command", [
    ("Bash", "git clean 2>&1 -fd"),
    ("Bash", "git clean &>clean.log -fd"),
    ("Bash", "git clean <&- -fd"),
    ("PowerShell", "git clean `\n -fd"),
])
def test_a_clean_whose_flags_follow_a_redirection_or_line_break_asks(tool, command, tmp_path, monkeypatch, capsys):
    payload = _run_tool(tool, command, monkeypatch, capsys, cwd=_untracked(tmp_path))
    assert payload is not None, command
    assert reasons.CLEAN_REASON in _reason(payload)
