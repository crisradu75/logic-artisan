"""Tests for `ask-destructive-git.py`: a flag kept from the reader by where the line
breaks or by a redirection in front of it.

PowerShell continues a line with a backtick, and the `&` of `2>&1` or `&>log` is part
of a redirection, not the end of the command. Both used to cut the command short, so
the flag after them was never read. Helpers are in `ask_destructive_git_harness.py`.
"""

from __future__ import annotations

from ask_destructive_git_harness import _reason, _run  # noqa: F401

import pytest

import _destructive_git_rules as rules  # noqa: E402


# requirement: git-guards / A force-push, hard reset or forced branch delete asks first
@pytest.mark.parametrize(
    "command",
    [
        "git push origin feat `\n --force",
        "git push `\n origin feat `\n --force",
        "git push origin feat `\r\n --force",
        "git `\n push --force origin feat",
        "git -C . `\n push --force origin feat",
        "git reset `\n --hard HEAD~1",
        "git branch `\n -D old",
        "git push origin feat 2>&1 --force",
        "git push &>push.log --force origin feat",
        "git push &>>push.log --force origin feat",
        "git reset 2>&1 --hard HEAD~1",
        "git branch 2>&1 -D old",
    ],
)
def test_a_flag_after_a_powershell_line_break_or_a_redirection_asks(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is not None, command


@pytest.mark.parametrize(
    "command",
    [
        # A bare newline still ends the command.
        "git push origin feat\n echo --force",
        "git push origin feat\necho `\n --force",
        # `&` alone, `&&` and `|` still end it.
        "git fetch & echo --force",
        "git push origin feat && echo --force",
        "git push origin feat 2>&1 && echo --force",
        "git push origin feat 2>&1 | grep --force",
        "git push origin feat &>push.log; echo --hard",
        # The redirection itself is not a flag.
        "git push origin feat 2>&1",
        "git push origin feat &>push.log",
        "git reset HEAD~1 2>&1",
    ],
)
def test_a_flag_of_a_later_command_still_raises_no_prompt(command, monkeypatch, capsys):
    """Non-vacuity partner: the wider tail must not reach into the next command."""
    assert _run(command, monkeypatch, capsys) is None, command


# requirement: git-guards / Discarding uncommitted work asks first
def test_a_discard_whose_paths_follow_a_redirection_asks(tmp_path, monkeypatch, capsys):
    import subprocess

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "f.txt").write_text("one\n", encoding="utf-8")
    git("add", "f.txt")
    git("commit", "-qm", "f")
    (tmp_path / "f.txt").write_text("two\n", encoding="utf-8")
    payload = _run("git checkout &>log -- f.txt", monkeypatch, capsys, cwd=str(tmp_path))
    assert payload is not None
    assert rules.DISCARD_REASON in _reason(payload)


# requirement: git-guards / Discarding uncommitted work asks first
@pytest.mark.parametrize(
    "command",
    [
        "git clean 2>&1 -fd",
        "git clean &>clean.log -fd",
        "git clean `\n -fd",
    ],
)
def test_a_clean_whose_flags_follow_a_redirection_or_line_break_asks(
    command, tmp_path, monkeypatch, capsys
):
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "new.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(command, monkeypatch, capsys, cwd=str(tmp_path))
    assert payload is not None, command
    assert rules.CLEAN_REASON in _reason(payload)
