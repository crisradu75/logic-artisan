"""Tests for `ask-destructive-git.py`: commands read through wrappers, expansions and substitutions, and the scan and work caps. One of the files split from `test_ask_destructive_git.py`; helpers are in `ask_destructive_git_harness.py`."""

from __future__ import annotations
from ask_destructive_git_harness import _HOOKS_DIR, _git, _history_probe, _reason, _run, dirty, history, hook, repo  # noqa: F401
import base64
import json
import re
import subprocess
import sys
import time
from pathlib import Path
import pytest
from time_budget import budget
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
import _shell_read as shell  # noqa: E402
import _shell_text as shell_text  # noqa: E402


# --- shell wrappers and expansions ----------------------------------------------
# `bash -c "git push -f origin x"` and `X=push; git $X -f origin x` were measured
# allowed before `_expand` existed: the quoted body was blanked, and `$X` matched
# no subcommand. Each wrapped form must reach the decision its bare form reaches.

_FORCE = "a force-push,"  # the unread reasons say "force-pushes" too


_HARD = "reset --hard"


_DELETE = "force-delete of a branch"


def _wrapped_ps(command: str) -> str:
    return base64.b64encode(command.encode("utf-16-le")).decode("ascii")


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ('bash -c "git push -f origin x"', _FORCE),
        ("sh -c 'git reset --hard'", _HARD),
        ("zsh -c 'git branch -D topic'", _DELETE),
        ('eval "git push --force"', _FORCE),
        ("eval git push --force origin x", _FORCE),
        ("bash -lc 'git push --force origin x'", _FORCE),
        ("bash -e -o pipefail -c 'git reset --hard HEAD~1'", _HARD),
        ('sudo bash -c "git reset --hard HEAD~1"', _HARD),
        ("/bin/bash -c 'git push -f origin x'", _FORCE),
        ("bash.exe -c 'git push -f origin x'", _FORCE),
        ("bash \\\n  -c 'git push -f origin x'", _FORCE),
        # an odd quote after the wrapper must not pair with one in its body
        ("bash -c \"git push -f origin 'x'\" ; echo '", _FORCE),
        ("bash -c git\\ push\\ -f\\ origin\\ x", _FORCE),
        ("bash -c \"sh -c 'git push -f origin x'\"", _FORCE),
        ("bash -c \"eval 'git push -f origin x'\"", _FORCE),
        # three levels are read in full, with no depth ask
        ("bash -c \"sh -c \\\"eval 'git push -f origin x'\\\"\"", _FORCE),
        # a line continuation right after the wrapper word
        ("bash\\\n  -c 'git push -f origin x'", _FORCE),
        ("bash -c 'cd sub && git reset --hard'", _HARD),
        ("echo ok && bash -c 'git push -f origin x' && echo done", _FORCE),
        ('xargs -I{} sh -c "git branch -D {}"', _DELETE),
        ('echo "$(bash -c \'git push -f origin x\')"', _FORCE),
        # PowerShell runs through the same dispatcher
        ("pwsh -Command 'git push -f origin x'", _FORCE),
        ('powershell -c "git reset --hard"', _HARD),
        ("pwsh -NoProfile -ExecutionPolicy Bypass -Command \"git push -f origin x\"", _FORCE),
        ("Invoke-Expression 'git push --force origin x'", _FORCE),
        ('iex "git branch -D topic"', _DELETE),
        ('cmd /c "git push -f origin x"', _FORCE),
        ("pwsh -EncodedCommand " + _wrapped_ps("git push -f origin x"), _FORCE),
        ("powershell.exe -ec " + _wrapped_ps("git reset --hard"), _HARD),
        ('bash -c "gh pr merge 27 --squash"', "PR merge"),
        ('bash -c "git push --no-verify origin main"', "pre-push"),
        # the outer shell takes a redirection, wherever it stands; a here-string is the command
        ('bash &>log -c "git push -f origin x"', _FORCE),
        ('bash 2>/dev/null -c "git push -f origin x"', _FORCE),
        ("bash <<< 'git push -f origin x'", _FORCE),
        # a wrapper the outer shell runs to name a redirection's target
        ("bash -c 'echo hi' > $(bash -c 'git push -f origin x')", _FORCE),
        ("bash -c 'echo hi' 2> \"$(eval 'git reset --hard')\"", _HARD),
        ("bash x.sh < `bash -c 'git branch -D topic'`", _DELETE),
        ("bash -c 'echo hi' > \"$(bash -c \"git push -f\")\"", _FORCE),
        ('bash x.sh > "$(eval "git reset --hard")"', _HARD),
        # a wrapper in a backtick span ends with the span, so the next one is read
        ('x="`bash a.sh 2>/dev/null`" && bash -c "git reset --hard"', _HARD),
        ('x="`bash a.sh`" && bash -c "git push -f origin x"', _FORCE),
        ('bash x.sh > "$(echo a; bash -c "git branch -D topic")"', _DELETE),
    ],
)
def test_a_wrapped_destructive_command_asks_like_the_bare_one(command, expected, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, f"expected an ask for: {command!r}"
    reason = _reason(payload)
    assert expected in reason, reason
    # Both of these name a force-push in their own text, so `expected` alone
    # would pass on either: the body must have been read, not given up on.
    assert "cannot resolve" not in reason, reason
    assert shell.WRAP_DEPTH_REASON not in reason, reason


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
@pytest.mark.parametrize("tail", [
    " > out.log", ">out.log", " 2>out.log", " 2>&1", " 2>&1 | tail", " > out.log 2>&1", " < out.log",
    " &> out.log", " >| out.log", " {fd}> out.log", ' > "out.log"', " 2> >(tee log)", " <<EOF\ny\nEOF",
])
@pytest.mark.parametrize("wrapped", ['bash -c "git clean -fd"', "eval 'git clean -fd'", 'cmd /c "git clean -fd"'])
def test_a_redirection_after_a_wrapper_is_not_an_operand_inside(wrapped, tail, repo, monkeypatch, capsys):
    """The log is there and clean: read as a path of the clean, it was all git was asked about."""
    (repo / "out.log").write_text("log\n", encoding="utf-8")
    _git(repo, "add", "out.log")
    _git(repo, "commit", "-qm", "log")
    assert _run(wrapped + tail, monkeypatch, capsys, cwd=str(repo)) is None, "nothing to lose yet"
    (repo / "new.txt").write_text("untracked\n", encoding="utf-8")
    payload = _run(wrapped + tail, monkeypatch, capsys, cwd=str(repo))
    assert payload is not None and reasons.CLEAN_REASON in _reason(payload), wrapped + tail


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
@pytest.mark.parametrize(
    "command",
    [
        'bash -c "git status"',
        'bash -c "git status" > -f',
        "git push > $LOG", "git push 2>&1 >> $LOG", "git push &> $LOG", "git branch -a &> $LOG",
        "bash -c 'git log --oneline -3'",
        "sh -c 'git push origin feature/x'",
        'eval "$(ssh-agent)"',
        'eval "$(ssh-agent -s)" && git push origin feat',
        "pwsh -Command 'git status'",
        "Invoke-Expression 'git fetch origin'",
        "pwsh -EncodedCommand " + _wrapped_ps("git status"),
        "pwsh -EncodedCommand not-base64!",
        'cmd /c "git diff"',
        'sh -c "$CMD"',
        "bash script.sh",
        "cd /opt/cmd && git status",
        # a word that only ends in `sh` is not a shell
        "refresh -c 'git reset --hard'",
        # the wrapper's words end with its own command
        "bash -c 'git status' ; echo 'git push -f origin x'",
        "eval 'git status' && echo 'git reset --hard'",
        # the wrapper is inside quoted text, which the shell never runs
        'echo "bash -c \'git push -f\'"',
        "git commit -m \"fix: bash -c 'git push -f' was allowed\"",
        "git commit -m 'eval \"git reset --hard\" was allowed'",
        "git commit -m \"$(cat <<'EOF'\nfix: sh -c 'git reset --hard' was allowed\nEOF\n)\"",
    ],
)
def test_a_wrapped_harmless_command_stays_silent(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None, command


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
def test_a_wrapped_discard_probes_the_tree_like_the_bare_one(dirty, monkeypatch, capsys):
    """The working-tree probes read the wrapper's body too: a wrapped checkout
    over uncommitted work asks, and the same wrapper on a clean path does not."""
    payload = _run("bash -c 'git checkout tracked.txt'", monkeypatch, capsys, cwd=str(dirty))
    assert payload is not None
    assert "uncommitted" in _reason(payload)
    (dirty / "other.txt").write_text("x\n", encoding="utf-8")
    _git(dirty, "add", "other.txt")
    _git(dirty, "commit", "-qm", "other")
    assert _run("bash -c 'git checkout other.txt'", monkeypatch, capsys, cwd=str(dirty)) is None


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
@pytest.mark.parametrize("word", ["through", "right", "digit", "fight", "gitignore", "github-cli"])
def test_the_depth_cap_ignores_bodies_that_only_contain_git_or_gh_inside_a_word(monkeypatch, capsys, word):
    """Prose listing four wrapper names in code spans, followed by an apostrophe,
    reads as wrappers nested four deep. The cap asks only when the unread body
    names git or gh as a word; `through` (holds `gh`) or `gitignore` is not one.
    Found when this repo's own README row about wrappers asked in a heredoc."""
    prose = ("git commit -F - <<'EOF'\nAlso inside a `bash -c`, `sh -c`, `pwsh -Command` "
             f"or `cmd /c` body |\nresolved {word} symlinks, or the plugin's own root\nEOF")
    assert _run(prose, monkeypatch, capsys) is None


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
@pytest.mark.parametrize("name", ["git", "GIT", "gh", "/usr/bin/git", "git.exe"])
def test_the_depth_cap_still_asks_when_the_unread_body_names_git(monkeypatch, capsys, name):
    inner = f"{name} status"
    for _ in range(shell._WRAP_DEPTH + 1):
        inner = "eval " + json.dumps(inner)
    payload = _run(inner, monkeypatch, capsys)
    assert payload is not None and shell.WRAP_DEPTH_REASON in _reason(payload)


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
def test_wrappers_nested_past_the_depth_cap_ask_rather_than_pass(monkeypatch, capsys):
    """Three levels are read. A fourth is not, and asks instead of being allowed:
    the body there was never read."""
    inner = "git status"
    for _ in range(shell._WRAP_DEPTH):
        inner = "eval " + json.dumps(inner)
    assert _run(inner, monkeypatch, capsys) is None
    payload = _run("eval " + json.dumps(inner), monkeypatch, capsys)
    assert payload is not None
    assert shell.WRAP_DEPTH_REASON in _reason(payload)
    assert shell.UNRESOLVED_REASON not in _reason(payload)


def test_a_command_with_nothing_to_expand_is_read_as_itself():
    """The expansion is invisible to every other command: nothing appended, so
    each existing check reads exactly the text it read before."""
    for command in ("git push origin main", "echo hi", "git commit -m 'bash -c x'"):
        text, scanned, unread = hook._scan(command)
        assert text == command and unread is None
        assert scanned == shell_text.strip_quoted_spans(command)


def test_each_part_is_quote_stripped_on_its_own():
    """An odd quote in the command must not pair with one in an appended body."""
    command = "echo \"it's\" ; bash -c 'git push -f origin x' ; echo '"
    text, scanned, _ = hook._scan(command)
    assert len(text) == len(scanned)
    parts, _ = shell.expand(command)
    assert text == shell._PART_SEP.join(parts)
    assert scanned.split(shell._PART_SEP) == [shell._stripped(p) for p in parts]


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("X=push; git $X -f origin x", _FORCE),
        ("X=push; git ${X} -f origin x", _FORCE),
        ('export X=push && git "$X" --force origin x', _FORCE),
        ("git 'push' -f origin x", _FORCE),
        ('git "reset" --hard', _HARD),
        ("git $'branch' -D topic", _DELETE),
        ("F=--force; git push $F origin x", _FORCE),
        ("M=--hard; git reset $M HEAD~1", _HARD),
        ("A=push; B=-f; git $A $B origin x", _FORCE),
        # every value a name is given is tried
        ("X=status; git $X; X=push; git $X -f origin x", _FORCE),
        ('bash -c \'X=push; git $X -f origin x\'', _FORCE),
        ("$X = 'push'; git $X -f origin x", _FORCE),
        # a `$(...)` value ends at its own `)`, so the next assignment is read
        ("X=$(date) Y=push; git $Y -f origin x", _FORCE),
        ("echo ); X=$(date) Y=push; git $Y -f origin x", _FORCE),
        # a comparison is no assignment, so it adds no unknown value
        ("X=push; [[ $X == push ]] && git $X -f origin x", _FORCE),
        # each quoted name is filled in unquoted, inside the round cap
        ('A=-f; B=-u; git push "$A" "$B" origin x', _FORCE),
    ],
)
def test_a_resolved_expansion_asks_like_the_literal(command, expected, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, f"expected an ask for: {command!r}"
    reason = _reason(payload)
    assert expected in reason, reason
    assert shell.UNRESOLVED_REASON not in reason, reason


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    "command",
    [
        "git $SUB -f origin x",
        "git ${SUB} origin x",
        'git "$@"',
        "git $1 --hard",
        "git $(echo push) -f origin x",
        "git `echo push` -f origin x",
        "X=$(echo push); git $X -f origin x",
        # an array assignment, not a value
        "X=(push); git $X -f origin x",
        "for s in push; do git $s -f origin x; done",
        "git -C repo $SUB",
        "sudo git $SUB",
        "git push $F origin x",
        "git reset $MODE",
        "git branch $FLAGS topic",
        "bash -c 'git $SUB -f origin x'",
        "$X = Get-Verb; git $X -f origin x",
        "$X = @('push'); git $X -f origin x",
        "X='push;x'; git $X -f origin x",
        "[[ $X == push ]] && git $X -f origin x",
        "env -i git $SUB",
        "GIT_TRACE=1 git $SUB",
        "git `echo push` -f origin x",
    ],
)
def test_an_unresolved_expansion_asks(command, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, f"expected an ask for: {command!r}"
    assert shell.UNRESOLVED_REASON in _reason(payload)


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    "command",
    [
        "X=status; git $X",
        "X=log; git $X --oneline",
        'git -C "$DIR" push origin x',
        'git -c "$KEY" status',
        'git --git-dir "$D" status',
        'git push origin "$BRANCH"',
        "git push -u origin $BRANCH",
        "git push -u origin $(git branch --show-current)",
        'git push "$REMOTE" "$BRANCH"',
        'git branch "$NAME"',
        'git reset --soft "$BASE"',
        'git log --format="%H $X"',
        'grep -rn git "$ROOT"',
        'ls repo.git "$X"',
        'echo git "$X"',
        # a word that only ends in `git` is another command
        "my-git $SUB origin x",
        'git commit -m "$MSG"',
        "git push '$remote' $BRANCH",
    ],
)
def test_an_expansion_that_cannot_change_the_decision_stays_silent(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None, command


def test_rewrites_past_their_cap_ask_rather_than_pass(monkeypatch, capsys):
    """Each value is tried, up to `_EXPAND_MAX_LINES` lines; past that the
    command asks rather than being read in part."""
    values = "; ".join(f"X=v{i}" for i in range(shell._EXPAND_MAX_LINES + 1))
    payload = _run(values + "; git $X", monkeypatch, capsys)
    assert payload is not None
    assert shell.UNRESOLVED_REASON in _reason(payload)
    assert _run("X=v1; X=v2; git $X", monkeypatch, capsys) is None
    # The cap is 64 lines, stated here as a number: the lines above follow the
    # constant, so they would pass on any cap.
    values = "; ".join(f"X=v{i}" for i in range(65))
    payload = _run(values + "; git $X", monkeypatch, capsys)
    assert payload is not None and shell.UNRESOLVED_REASON in _reason(payload)


def test_a_merge_through_a_wrapper_still_honours_the_merge_override(monkeypatch, capsys):
    """`ALLOW_PR_MERGE=1` in the environment drops the wrapped merge's prompt
    exactly as it drops a bare one's; a wrapped force-push still asks."""
    monkeypatch.setenv("ALLOW_PR_MERGE", "1")
    assert _run('bash -c "gh pr merge 27"', monkeypatch, capsys) is None
    capsys.readouterr()
    payload = _run("bash -c 'gh pr merge 27 && git push -f origin x'", monkeypatch, capsys)
    assert payload is not None
    assert _FORCE in _reason(payload) and "PR merge" not in _reason(payload)


# requirement: git-guards / A destructive git command run through a shell wrapper asks first
@pytest.mark.parametrize(
    ("tool", "command"),
    [
        ("Bash", 'bash -c "git push -f origin x"'),
        ("Bash", "X=push; git $X -f origin x"),
        ("PowerShell", "pwsh -Command 'git reset --hard'"),
        ("PowerShell", "$X = 'push'; git $X -f origin x"),
    ],
)
def test_the_dispatcher_asks_on_a_wrapped_command(tool, command, tmp_path):
    """End to end through the real Bash/PowerShell dispatcher, as Claude Code runs it."""
    payload = json.dumps({"tool_name": tool, "tool_input": {"command": command}, "cwd": str(tmp_path)})
    result = subprocess.run(
        [sys.executable, str(_HOOKS_DIR / "dispatch-bash-pretooluse.py")],
        input=payload, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"


# --- the measured handler deadline ------------------------------------------------


def test_the_history_probes_stop_at_a_measured_handler_deadline(history, monkeypatch, capsys):
    """A stamp 14s old leaves `15 - 14 - 1` = 0s of handler: the history probes,
    which run last, start none rather than risk a kill that would drop every
    reason already found, and the hook asks because it could not look."""
    monkeypatch.setenv("CLA_HOOK_T0", f"{time.time() - 14.0:.6f}")
    calls = _history_probe(monkeypatch)
    reason = _reason(_run("git rebase main", monkeypatch, capsys, cwd=str(history)))
    assert reasons.HISTORY_UNCHECKED_REASON in reason and gitprobes._BUDGET_SPENT in reason
    assert calls == []
    monkeypatch.setenv("CLA_HOOK_T0", f"{time.time() - 0.5:.6f}")
    _run("git rebase main", monkeypatch, capsys, cwd=str(history))
    assert calls, "a fresh stamp leaves the probes their budget"


def test_a_wrapper_body_without_git_is_not_read_further(monkeypatch, capsys):
    """Only a body that holds `git` or `gh` is read: nesting past the depth cap
    with nothing a guard reads is no reason to ask."""
    inner = "echo hi"
    for _ in range(shell._WRAP_DEPTH + 2):
        inner = "eval " + json.dumps(inner)
    assert _run(inner, monkeypatch, capsys) is None


def test_wrapped_text_past_its_cap_asks(monkeypatch, capsys):
    """Appended text is capped at the command's length plus `_EXPAND_SLACK`; a
    command whose bodies outgrow that asks rather than being read in part."""
    small = "git status; " * 10
    assert _run("bash -c \"sh -c '" + small + "'\"", monkeypatch, capsys) is None
    big = "git status; " * (shell._EXPAND_SLACK // 8)
    payload = _run("bash -c \"sh -c '" + big + "'\"", monkeypatch, capsys)
    assert payload is not None
    assert shell.UNRESOLVED_REASON in _reason(payload)


def test_expansions_past_the_round_cap_ask(monkeypatch, capsys):
    """Each round fills in one expansion per git line, and a round that still
    produced a new line leaves the next unread: `_EXPAND_ROUNDS` names in one
    line ask, one fewer is read to the end."""
    names = "ABCDEFGHIJ"[: shell._EXPAND_ROUNDS]
    assigns = "; ".join(f"{n}=v" for n in names)
    refs = " ".join(f"${n}" for n in names)
    payload = _run(f"{assigns}; git push {refs}", monkeypatch, capsys)
    assert payload is not None
    assert shell.UNRESOLVED_REASON in _reason(payload)
    fewer = "; ".join(f"{n}=v" for n in names[:-1])
    refs = " ".join(f"${n}" for n in names[:-1])
    assert _run(f"{fewer}; git push {refs}", monkeypatch, capsys) is None


def test_appended_text_never_joins_a_continued_last_line(monkeypatch, capsys):
    """A command ending in `\\` must not continue into the body appended after
    it: the push here is not forced."""
    command = "bash -c 'git log -f' ; git push origin x \\"
    assert _run(command, monkeypatch, capsys) is None


# --- quoted and partly expanded flags ---------------------------------------------
# Each of these was allowed by the first version of `_expand`: it read a flag only
# when a whole word was one `$NAME`, and a subcommand only when its first
# character was a quote, `$` or backtick.


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    ("command", "expected"),
    [
        # a flag's literal start is `-`, and the rest cannot be known
        ("git push --force$X origin x", shell.UNRESOLVED_REASON),
        ("git push -f$X origin x", shell.UNRESOLVED_REASON),
        ("git reset --hard$X", shell.UNRESOLVED_REASON),
        ("git branch -D$X foo", shell.UNRESOLVED_REASON),
        ("git push origin x --force$X", shell.UNRESOLVED_REASON),
        ('git push "-f"$X origin x', shell.UNRESOLVED_REASON),
        ("git push ${F} origin x", shell.UNRESOLVED_REASON),
        # the value of `X` runs to its own closing `)`, past the one inside it,
        # so `Y` is assigned inside a computed value and is not known
        ("X=$( (a) Y=push ); git $Y -f origin x", shell.UNRESOLVED_REASON),
        # a subcommand with an expansion inside it
        ('git pu$X"sh" -f origin x', shell.UNRESOLVED_REASON),
        # quoted or escaped flags and subcommands read as their value
        ('git push "-f" origin x', _FORCE),
        ("git push '--force' origin x", _FORCE),
        ("git push -\\f origin x", _FORCE),
        ('bash -c "git push \\"-f\\" origin x"', _FORCE),
        ('git reset "--hard"', _HARD),
        ('git branch "-D" topic', _DELETE),
        ("git p'us'h -f origin x", _FORCE),
        ('X=""; git pu$X"sh" -f origin x', _FORCE),
        ("X=; git push --force$X origin x", _FORCE),
        # what follows a `+` or a `--name=` cannot change what they are
        ("git push origin '+main'", _FORCE),
        ("git push origin +$B", _FORCE),
        ('git push origin "+$B"', _FORCE),
        ("git push --force=$X origin x", _FORCE),
    ],
)
def test_a_quoted_or_partly_expanded_flag_asks(command, expected, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, f"expected an ask for: {command!r}"
    reason = _reason(payload)
    assert expected in reason, reason
    if expected != shell.UNRESOLVED_REASON:
        assert shell.UNRESOLVED_REASON not in reason, reason


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "$MSG"',
        'git push origin "$BRANCH"',
        'git -C "$DIR" push origin x',
        'git --git-dir="$D" status',
        "git --exec-path=$X status",
        'git "status"',
        "git push origin 'main'",
        'git reset --soft "HEAD~1"',
        'git branch -d "$B"',
        "git push --push-option=$X origin x",
        "git push --force-with-lease=$X origin x",
        "X=-with-lease; git push --force$X origin x",
    ],
)
def test_a_quoted_or_partly_expanded_harmless_word_stays_silent(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None, command


# --- reading time ---------------------------------------------------------------
# The first version of `_expand` walked the rest of the command once per wrapper
# word and once per `X=$(`: 20 kB of `eval eval ...` ran past the 15 s handler
# timeout, which Claude Code answers by ALLOWING the call, unread. Measured in
# processing time, not wall time, so a loaded machine cannot fail these.

_SCAN_CAP = int(
    re.search(
        r"^MAX_SCANNED_COMMAND_CHARS = ([\d_]+)",
        (_HOOKS_DIR / "dispatch-bash-pretooluse.py").read_text(encoding="utf-8"),
        re.M,
    ).group(1)
)


_PUSH_F = "git push -f origin x"


def _fill(head: str, unit: str, tail: str = "") -> str:
    """`unit` repeated between `head` and `tail` up to the dispatcher's cap."""
    return head + unit * ((_SCAN_CAP - len(head) - len(tail)) // len(unit)) + tail


# requirement: git-guards / A long command is read within the guard's time
@pytest.mark.parametrize(
    ("command", "expected", "unread"),
    [
        pytest.param(_fill("", "eval ", _PUSH_F), _FORCE, True, id="eval-run-then-push"),
        pytest.param(_fill(_PUSH_F + "; echo ", "eval "), _FORCE, False, id="push-then-eval-run"),
        pytest.param(_fill(_PUSH_F + " # ", "sh "), _FORCE, False, id="push-then-sh-run"),
        pytest.param(_fill(_PUSH_F + "; ", "X=$("), _FORCE, False, id="push-then-unclosed-substitutions"),
        pytest.param(_fill("", "eval "), None, False, id="eval-run"),
    ],
)
def test_a_command_at_the_scan_cap_is_read_in_time(command, expected, unread, monkeypatch, capsys):
    """Each shape asks as its push asks, and nothing more: a reader that walks the
    text again per word runs into the work cap, which adds the unresolved reason.
    The eval run before the push asks that too, for a body longer than the cap on
    appended text."""
    assert len(command) > _SCAN_CAP - 8
    started = time.process_time()
    payload = _run(command, monkeypatch, capsys)
    elapsed = time.process_time() - started
    assert elapsed < budget(2.0), f"{elapsed:.2f}s of processing for {len(command)} characters"
    if expected is None:
        assert payload is None
        return
    reason = _reason(payload)
    assert expected in reason
    assert (shell.UNRESOLVED_REASON in reason) is unread, reason


# requirement: git-guards / A long command is read within the guard's time
def test_reading_past_the_work_cap_asks_rather_than_reading_in_part(monkeypatch, capsys):
    """With no work allowed, the first word a wrapper hands on stops the reading,
    and the command asks instead of passing on what was read so far."""
    command = "bash -c 'git status'"
    assert _run(command, monkeypatch, capsys) is None
    monkeypatch.setattr(shell, "_WORK_FACTOR", 0)
    hook._scan.cache_clear()
    shell.expand.cache_clear()
    try:
        payload = _run(command, monkeypatch, capsys)
    finally:
        # The capped reading is cached; no later test may be handed it.
        hook._scan.cache_clear()
        shell.expand.cache_clear()
    assert payload is not None
    assert shell.UNRESOLVED_REASON in _reason(payload)


def test_a_long_wrapped_command_is_read_inside_the_work_cap(monkeypatch, capsys):
    """A real command is read in full: a long wrapped chain of pushes stays silent,
    and one force-push in it asks for that alone."""
    body = "git push origin b; " * 400
    assert _run(f"bash -c '{body}'", monkeypatch, capsys) is None
    payload = _run(f"bash -c '{body}{_PUSH_F}'", monkeypatch, capsys)
    assert payload is not None
    reason = _reason(payload)
    assert _FORCE in reason and shell.UNRESOLVED_REASON not in reason, reason
    # A long value is walked twice, where it is assigned and in the line it fills:
    # more than the command's own length plus the slack, and inside the cap.
    assert _run("X=" + "a" * 20000 + "; git push origin $X", monkeypatch, capsys) is None


# --- backticks that close a span opened before `git` ------------------------------
# Prose quotes git commands in backticks. In `` run `git status` here `` the
# backtick after `status` closes a span that opened before `git`; reading it as a
# substitution inside the word asked on every heredoc commit message or PR body
# that quoted a git command.


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    "command",
    [
        "git commit -F - <<'EOF'\nfix: don't trust `git status` here\nEOF",
        "gh pr create --title t --body-file - <<'EOF'\nIt's fixed; run `git log` to see.\nEOF",
        "cat > notes.md <<'EOF'\nthe framework's temp dir\nextract with `git archive`, then run\nEOF",
        "git commit -F - <<'EOF'\nsee `git branch -m`, which renamed it\nEOF",
        # outside a heredoc the span is read: the flag ends at its backtick
        "echo `git branch -m`, which renamed it",
        'echo `git "status"`, then more',
        # the span ends the git command: `-f` is an argument of `echo`
        'echo `git "push"` -f origin x',
        # apostrophes pair across the prose and hide two backticks, so the count
        # before `git` is even; the backtick right before it still opens a span
        "gh pr create --body-file - <<'EOF'\nthe ` mark: it's `y`, that's `git status`, so\nEOF",
        "echo it's `git branch -a` that lists step 2's `-d` and `-D` here",
        "git commit -F - <<'EOF'\nit's `git push origin x`, then `git reset --soft HEAD~1`\nEOF",
    ],
)
def test_a_backtick_after_a_quoted_git_command_stays_silent(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None, command


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("git `echo push` -f origin x", shell.UNRESOLVED_REASON),
        ("git push -f`echo` origin x", _FORCE),
        # the flag before a closing backtick is still read
        ("echo `git branch topic -D` here", _DELETE),
        # an even number of backticks before `git`: one in a word opens a
        # substitution, whose output cannot be known
        ("git push -`echo f` origin x", shell.UNRESOLVED_REASON),
        ("git push --`echo force` origin x", shell.UNRESOLVED_REASON),
        ("git reset --`echo hard`", shell.UNRESOLVED_REASON),
        ("git branch -`echo D` foo", shell.UNRESOLVED_REASON),
        ("git pu`echo sh` -f origin x", shell.UNRESOLVED_REASON),
        ("git re`echo set` --hard", shell.UNRESOLVED_REASON),
        ('git push "-`echo f`" origin x', shell.UNRESOLVED_REASON),
        ("bash -c 'git push -`echo f` origin x'", shell.UNRESOLVED_REASON),
        ("X=f; git push -`echo $X` origin x", shell.UNRESOLVED_REASON),
        # inside a span, an escaped backtick still opens one a level down
        ("echo `git push -\\`echo f\\` origin x`", shell.UNRESOLVED_REASON),
        # a backtick on an earlier line, in a comment or a heredoc body, or
        # after an escaped backslash, opens no span around this git
        ("true # `\ngit push -`echo f` origin x", shell.UNRESOLVED_REASON),
        ("cat <<'EOF'\nsee `\nEOF\ngit reset --`echo hard`", shell.UNRESOLVED_REASON),
        ("echo \\\\`echo x`; git push -`echo f` origin x", shell.UNRESOLVED_REASON),
        ("cat <<'EOF'\nsee `\nEOF\ngit pu`echo sh` -f origin x", shell.UNRESOLVED_REASON),
        ("# it's a `test\ngit branch -`echo D` foo", shell.UNRESOLVED_REASON),
        # a span closed before the next command leaves that command whole
        ('echo "`git status`" && git push -f origin x', _FORCE),
        ("echo `git status` && git push -f origin x", _FORCE),
    ],
)
def test_a_backtick_that_opens_a_substitution_still_counts(command, expected, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, command
    assert expected in _reason(payload)


def test_many_quoted_git_commands_add_nothing_to_read():
    """A git word whose only backtick closes it is not an expansion, so it adds
    no rewritten line; were each mention rewritten, the line cap would ask."""
    command = "echo " + "`git status` " * (shell._EXPAND_MAX_LINES + 16)
    text, _, unread = hook._scan(command)
    assert unread is None and text == command


def _shipped_prose() -> list[Path]:
    """Every shipped `.md` in the plugin and every `docs/*.md`, read from the
    tree at test time: the text a chain quotes in commit messages and PR bodies."""
    root = _HOOKS_DIR.parents[3]
    return sorted([*(_HOOKS_DIR.parent).rglob("*.md"), *(root / "docs").glob("*.md")])


_PROSE = _shipped_prose()


def test_the_prose_corpus_is_not_empty():
    assert len(_PROSE) > 20, _PROSE


# requirement: git-guards / A git subcommand or flag from an unresolved expansion asks first
@pytest.mark.parametrize(
    "path", _PROSE, ids=[str(p.relative_to(_HOOKS_DIR.parents[3])) for p in _PROSE]
)
def test_shipped_prose_in_a_heredoc_is_read_in_full(path):
    """A commit message or PR body built from this repo's own prose is never
    unreadable. It may still ask for a destructive command it quotes (the same
    asks as before the expansion reading existed); only the reason `_expand`
    adds, for text it could not read, is checked here."""
    command = "git commit -F - <<'EOF'\n" + path.read_text(encoding="utf-8") + "\nEOF"
    assert hook._scan(command)[2] is None
