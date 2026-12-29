"""Tests for `_shell_quotes.py`: a quote that is plain text to the shell must not hide
the command after it from the guards.
"""

from __future__ import annotations

import io
import json
import sys
import time

import pytest
from time_budget import budget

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
    "echo $'it\\'s \"a' && ",
    'echo \\"$(echo "a b") && ',
    "echo a\\ #it\\'s ; ",
    "echo a \\\n# it's\n",
    "(true)# it's\n",
    "case a in a)# it's\n:;; esac\n",
    'echo $(true)#files "it\'s" && ',
    'echo $((1+2))#a "it\'s" && ',
    'echo <(true)#a "it\'s" && ',
    'echo a\\\n#b "it\'s" && ',
    "cat > f <<'EOF'\n\tcat <<EOF\n\tEOF\nEOF \nEOF)\nDon't skip this.\nEOF\n",
    "B=$(cat <<EOF\nit's\nEOF); ",
    'a="$(cat <<EOF\nit\'s\nEOF )"; ',
    "(cat <<EOF\nfine\nEOF)\nDon't\nEOF\n); ",
    "cat <<-EOF\nit's\n\t\tEOF\n",
    "(true)\\\n# it's\n",
    'echo a\\\n\\\n#b "it\'s" && ',
    "echo a\\\r\n# it's\n",
    "cat <<EOF \\\r\nit's\nEOF\n",
    "cat <<EOF\r\nit's\r\nEOF\r\n",
    'echo 5\\" && echo "a" && ',
    "# don't delete the branch\n",
    '# a 5" pipe\n',
    "git status # it's fine\n",
    "cat > f <<EOF\nIt's ready\nEOF\n",
    "cat > f <<'E-1' 2>&1\nIt's ready\nE-1\n",
    "cat <<A <<-B\nit's\nA\nfine\n\tB\n",
    "cat <<1\nit's\n1\n",
    "cat <<''\nit's\n\n",
    "cat <<E\"O\"F\nit's\nEOF\n",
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
        'out="$(cd "$HOME" && gh pr merge 5 --squash)"',
        'echo "$(cd "$HOME" && git push --force origin x 2>&1)"',
        'echo "a $(echo "b $(cd "$D" && git push -f origin x)")"',
        'out="$(cat <<E\nsay "hi"\nE\ngh pr merge 5)"',
        'out="$(cd "$D" # a "b"\ngh pr merge 5)"',
        'gh pr comment 5 --body "it\'s merged: $(gh pr merge 5) and it\'s done"',
        'x="$(cat <<E\n$(date "+%F")\nE\ngh pr merge 5)"',
        'out="$(cat <<"EOF"\nfine\nEOF\ngh pr merge 5)"',
        'out="$(cat <<\'EOF\'\n1) first\nEOF\ngh pr merge 5)"',
        'out="$(cd "$D" # 1) merge it\ngh pr merge 5)"',
        'out="$(cd "$D"; echo \\) ; gh pr merge 5)"',
        "python3 - <<E\nprint('$(gh pr merge 5)')\nE",
        "bash <<E\necho '$(gh pr merge 5)' `gh api x`\nE",
        "bash -s \"$(true)\" <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        "bash \\\n<<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        "bash <<E\nX=\"\\$(gh pr merge 5)\"\nE",
        *(
            opener + " <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE"
            for opener in (
                "wsl bash", "sudo -iu bob", "C:/Git/bin/bash.exe", "chroot /mnt /bin/bash", "$BASH",
                "sshpass -p x ssh h", "A=$(date +%s) bash", "case $x in a) bash", "docker-compose exec -T app sh",
            )
        ),
        "eval \"set -e; $(cat <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE\n)\"",
        "bash -c \"cd x && $(cat <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE\n)\"",
        "/usr/bin/env bash <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        "sudo -s <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        "docker exec -i c /bin/bash <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        ". /dev/stdin <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        "cat <<'E' | bash\n# don't\ngh pr merge 5\necho 'x'\nE",
        "if true; then bash; fi <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE",
        "eval \"$(cat <<'E'\n# don't\ngh pr merge 5\necho 'x'\nE\n)\"",
        'cat <<EOF\nBuilt "$(cd "$D" && gh pr merge 5)"\nEOF',
        'echo "`echo "it\'s"`"; gh pr merge 5 -t \'x\'',
        'echo "`cd "$D" && gh pr merge 5`"',
        "echo `# it's` ; gh pr merge 5 -t 'x'",
        "gh pr comment 5 `\n --body \"It's ready\" ; gh pr merge 5 `\n -t 'x'",
        'out="$(cd "$D" && git "push" --force origin x)"',
        'out="$(cd "$D" && bash -c "gh pr merge 5")"',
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
        "cat > n.md <<'EOF'\nDon't run $(git push --force)\nEOF\necho 'x'",
        "python3 - <<'EOF'\nprint('it\\'s')\ns = \"gh pr merge 5\"\nEOF",
        # one single-quoted word to the shell, which never runs the push
        "echo don't && git push --force origin main && echo won't",
        "ALLOW_PR_MERGE=1 gh pr merge 1 -b \"it's\" -t 'x'",
        'out="$(cd "$D" && ALLOW_PR_MERGE=1 gh pr merge 5)"',
        'echo "$(echo "now git push --force" | tr a "b c")"',
        'git commit -m "$(printf "%s\\n" "fix: x" "it was git push --force")"',
        "bash -c \"git commit -m 'it is git push --force later'\"",
    ],
)
def test_text_that_stays_quoted_raises_no_prompt(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None


# requirement: git-guards / A quote inside text does not hide the command after it
@pytest.mark.parametrize(
    "opener",
    [
        'gh pr create --title "Read bash quotes" --body "$(cat <<\'EOF\'',
        "cat > docs/bash/notes.md <<'EOF'",
        "git add scripts/bash . && git commit -F - <<'EOF'",
        "bash scripts/check.sh && git commit -F - <<'EOF'",
        "git commit -q -F - <<'EOF' && bash scripts/check.sh",
        "sudo tee docs/bash.md <<'EOF'",
        "python3 bash.py <<'EOF'",
        "docker exec -i web tee /app/README.md <<'EOF'",
        "docker exec -i app python - <<'EOF'",
        "time git commit -s -F - <<'EOF'",
        "bash x.sh & cat > b.md <<'EOF'",
        "git commit -F - <<'EOF' -m \"bash\"",
    ],
)
def test_a_document_is_not_a_script_because_its_command_names_a_shell(opener, monkeypatch, capsys):
    body = "\n## What's changed\n\n- `gh pr merge 5` now asks\n- it doesn't ask twice\nEOF\n"
    assert _run(opener + body + (')"' if "$(" in opener else ""), monkeypatch, capsys) is None


def test_a_command_the_plain_reading_gets_right_is_read_once():
    for command in ("git commit -m \"it's\"", "echo 'a \"b' && ls", "git push origin main", "# don't\nls"):
        assert quotes.reread(command) is None, command
        assert shell.expand(command) == ((command,), None)


def test_the_second_reading_keeps_offsets_and_line_breaks():
    command = "echo \"it's\"\r\ncat <<E\r\nDon't $(git push -f)\r\nE\r\n" + _MERGE
    scanned, level, _inner = quotes.reread(command)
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


_TOO_DEEP = 'echo "' + '$(echo "' * 25 + "it's" + '")' * 25 + '"; '


def test_a_command_nested_too_deep_for_the_second_reading_asks(monkeypatch, capsys):
    assert _run(_TOO_DEEP + _MERGE, monkeypatch, capsys) is not None
    assert shell.guard_parts(_TOO_DEEP + _MERGE)[1] is False


def test_nesting_too_deep_keeps_what_the_plain_reading_finds(monkeypatch, capsys):
    refused = "git commit --allow-empty -m \\\"fix: review round 2\\\""
    deep = _TOO_DEEP.replace("it's", "x")
    for command in (deep + 'bash -c "' + refused + '"', 'bash -c "' + refused + "\"; bash -c '" + deep + "'"):
        assert _dispatch(command, monkeypatch, capsys)[0] == 2, command


def test_a_script_full_of_shift_operators_raises_no_prompt(monkeypatch, capsys):
    lines = "".join(f'std::cout << "a{n}" << x; // don\'t\n' for n in range(301))
    for before in ("cat > t.cpp <<'EOF' && bash build.sh\n", "sudo tee t.cpp <<'EOF'\n", "python3 - <<'EOF'\n"):
        assert _dispatch(before + lines + "EOF\n", monkeypatch, capsys) == (0, "", "")


def test_a_heredoc_is_read_however_many_come_before_it(monkeypatch, capsys):
    command = "cat <<A\nx\nA\n" * 300 + "cat <<A\nit's\nA\n" + _MERGE
    assert _run(command, monkeypatch, capsys) is not None


@pytest.mark.parametrize(
    "command",
    [
        "cd /tmp && echo 'x'",
        "git commit -m 'done' && cd sub && echo 'x'",
        "cd() { :; }; echo 'x'",
    ],
)
def test_a_cd_after_an_apostrophe_is_blocked(command, monkeypatch, capsys):
    for before in ("", 'echo "it\'s"; ', "# it's\n"):
        code, _out, err = _dispatch(before + command, monkeypatch, capsys)
        assert code == 2 and "block-cd-in-bash" in err, before
    assert _dispatch("git commit -m \"don't cd /tmp\" && echo 'x'", monkeypatch, capsys)[0] == 0


def test_a_wrapper_body_gets_its_own_second_reading():
    command = "bash -c \"echo \\\"it's\\\" && git status 'x'\""
    assert shell.guard_parts(command)[0][1:] == (  # after the second reading of the command itself
        "echo \"it's\" && git status 'x'",
        "echo \"it_s\" && git status 'x'",
    )


def test_the_other_guards_read_the_command_after_each_kind_of_quote(monkeypatch, capsys):
    refused = "git commit --allow-empty -m 'fix: review round 2'"
    for before in ("echo $'it\\'s' && ", "echo it\\'s && ", 'echo 5\\" && echo "a" && '):
        assert _dispatch(before + refused, monkeypatch, capsys)[0] == 2, before


def test_a_second_reading_does_not_use_up_the_caps():
    """It brings its own room, and a body both readings find counts once."""
    plain = 'bash -c "' + "git status; " * 700 + "\"; echo \"it's\"; echo 'x'"
    own = 'bash -c "' + "echo \\\"it's\\\"; git log 'x'; " * 301 + "\"; echo \"it's\"; echo 'x'"
    for command in (plain, own):
        assert quotes.reread(command) is not None
        assert shell.expand(command)[1] is None
        assert shell.guard_parts(command)[1] is True


def test_a_long_chain_of_checkouts_with_an_apostrophe_is_read_in_time():
    command = "git checkout -- f ; " * 4000 + "echo \"it's\" ; echo 'a'"
    started = time.process_time()
    hook._reasons(command, ".")
    assert time.process_time() - started < budget(8)


def test_heredocs_chained_on_one_continued_line_ask_instead_of_running_out_of_time():
    """Each looks back over the whole line, so past a limit the text is not read."""
    chain = "E) $(cat <<'E' #\\\n"
    command = "gh pr merge 5\necho \"don't\" $(cat <<'E' #\\\n" + chain * 5000 + "E)\necho 'x'"
    started = time.process_time()
    with pytest.raises(quotes.NotRead):
        quotes.reread(command)
    assert time.process_time() - started < budget(3)


@pytest.mark.parametrize("unit", ['"$(', "<<E ", "@'\n", "\\'", "$'", "#'\n", "cat <<E\nit's\nE\n", '"\\"', "'\"", "`'"])
def test_the_second_reading_is_linear(unit):
    command = "echo \"it's\"; " + unit * (200_000 // len(unit)) + " git 'x'"
    started = time.process_time()
    try:
        quotes.reread(command)
    except quotes.NotRead:
        pass  # nested too deep, which asks
    assert time.process_time() - started < budget(5)


def test_the_code_of_a_misread_substitution_is_a_text_of_its_own():
    code = 'cd "$D" && git commit -m "x git push -f"'
    scanned, _level, inner = quotes.reread(f'out="$({code})"')
    assert inner == code and shell.guard_parts(f'out="$({code})"')[0] == (code,)
    assert "git push" not in scanned and "git commit -m" in scanned


def test_the_other_guards_read_a_command_inside_a_quoted_substitution(monkeypatch, capsys):
    for command in (
        'echo "it\'s $(git commit -m "Measured-by: none")" && echo \'x\'',
        'out="$(ls "$HOME" && git commit --allow-empty -m "fix: review round 2")"',
    ):
        assert _dispatch(command, monkeypatch, capsys)[0] == 2, command
    # its `cd` does not reach the next call
    assert _dispatch('out="$(cd "$D" && ls)"; echo "it\'s"; ls \'x\'', monkeypatch, capsys)[0] == 0
