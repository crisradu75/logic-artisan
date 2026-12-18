"""Tests for the Bash dispatcher's reading of a command: substitutions, the oversize cap, option runs and wrapped commands. One of the files split from `test_dispatch.py`; helpers are in `dispatch_harness.py`."""

from __future__ import annotations
from dispatch_harness import _BASH_DISPATCH, _HOOKS_DIR, _dispatch_inprocess, _git, _load_dispatcher, _patch_deadline, _patch_loop, _run, _skippable, _unsafe_delete_target  # noqa: F401
import contextlib
import io
import json
import shlex
import subprocess
import sys
from pathlib import Path
import pytest


# --------------------------------------------------------------------------- #
# Command substitution inside double quotes / backticks EXECUTES, so the guards
# must see its body; single-quoted text and plain prose must stay hidden.
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "command, reason_word",
    [
        ('echo "$(git reset --hard HEAD~1)"', "reset --hard"),
        ("echo `git push --force origin feat`", "force-push"),
        ('echo "`git push --force origin feat`"', "force-push"),
        ('echo "x $(echo y; git push --force origin feat) z"', "force-push"),
        ('git commit -m "$(git reset --hard HEAD~1)"', "reset --hard"),
        # the flag is the LAST thing before the substitution closes
        ('echo "$(git reset --hard)"', "reset --hard"),
        ('echo "$(git push -f)"', "force-push"),
        ('echo "$(git push --force)"', "force-push"),
        ("x=`git reset --hard`", "reset --hard"),
        # an UNQUOTED heredoc is expanded, so its substitutions run
        ("cat <<EOF\nnow $(git reset --hard HEAD)\nEOF", "reset --hard"),
        # a heredoc fed to a shell executes its body, however the shell is spelled
        ("bash <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("/bin/bash <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("bash.exe <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("cat <<'EOF' | bash\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("cat <<'EOF' | sh -s\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("cat <<EOF | bash\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("tee x.sh <<'EOF' | bash\ngit reset --hard HEAD~1\nEOF", "reset --hard"),
        ("ssh host <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        # the interpreter is the only thing on an otherwise data-looking line
        ("/bin/bash -c \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        ("bash.exe -c \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        ("C:\\\\Git\\\\bin\\\\bash.exe -c \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        ("source /dev/stdin <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        (". /dev/stdin <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("fish <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("pwsh -Command - <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("source <(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)", "reset --hard"),
        ("eval \"$(cat <<'EOF'\ngit reset --hard HEAD\nEOF\n)\"", "reset --hard"),
        # a script written and then run, or written to a name that may be run
        ("cat > x.sh <<'EOF'\ngit reset --hard HEAD\nEOF\nbash x.sh", "reset --hard"),
        ("cat > x.sh <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        ("cat > runme <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        # only a plain quoted word is a delimiter we trust
        ("cat <<-'EOF' > n.md\n\tgit reset --hard HEAD\n\tEOF", "reset --hard"),
        ("cat > n.md <<EOF\nplain git reset --hard prose\nEOF", "reset --hard"),
        ('cat <<E"O"F\nhello\nEOF\ngit reset --hard\nE', "reset --hard"),
        ("cat <<'END-OF-FILE'\nx\nEND-OF-FILE\ngit reset --hard HEAD\nEND", "reset --hard"),
        # an operator that is not a real heredoc must not hide the lines after it
        ('echo "<<EOF"\ngit reset --hard HEAD\nEOF', "reset --hard"),
        ("# cat <<'EOF'\ngit reset --hard HEAD\nEOF", "reset --hard"),
        # a heredoc body written inside another heredoc body is data; what follows is not
        ("cat <<'A'\ncat <<'B'\nA\ngit reset --hard\nB", "reset --hard"),
        # an unquoted body is expanded, so quotes and case do not hide the command
        ('cat <<EOF\n$(echo ")"; git reset --hard)\nEOF', "reset --hard"),
        ("cat <<EOF\n$(case x in x) git reset --hard;; esac)\nEOF", "reset --hard"),
        # CRLF line endings: the body is data but what follows is not
        ("cat <<'EOF'\r\nx\r\nEOF\r\ngit reset --hard HEAD\r\n", "reset --hard"),
        # the "operator" is not one the shell sees: comment, single quotes, another body
        ("git commit -m x # \"x \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git status; # \"x \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m 'a \"$(cat <<'EOF'\n'; git reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -F - <<X\ngit commit -m \"$(cat <<'EOF'\nX\n: \\\"\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -F - <<<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\nmsg\nEOF\n)\" ; git reset --hard HEAD~1", "reset --hard"),
        # inside $( ), bash also ends a heredoc at a line that only STARTS with the word
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOF)\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOF )\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOF\t)\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        ("git commit --allow-empty -m \"$(cat <<'EOF'\nEOFx)\"; git reset --hard HEAD~1; : \"\nEOF\n)\"", "reset --hard"),
        # a backtick inside a quote must not pair across real commands
        ("cat > x.sh <<'EOF'\n echo ' ` '; git reset --hard HEAD~1; echo ' ` '\nEOF\nchmod +x x.sh && ./x.sh", "reset --hard"),
        ("cat > Makefile <<'EOF'\nall:\n\t@echo ' ` '; git reset --hard HEAD~1; echo ' ` '\nEOF\nmake", "reset --hard"),
        # backtick spans are not blanked when the heredoc is not plainly data
        ("# `cat <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("bash <<'EOF' # `\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("sh <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("$SHELL <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("$0 <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("/bin/bash <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("bash.exe <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        ("ls # cat <<'EOF'\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        # an earlier unquoted heredoc may make the quoted "operator" a body line
        ("cat <<X\ncat > f <<'EOF'\nX\n`git reset --hard HEAD~1`\nEOF", "reset --hard"),
        # `.` runs a script: an alias or a sourced stdin reads the message back
        ("git commit --allow-empty -m \"$(cat <<'EOF'\n: \\\"\ngit reset --hard HEAD~1\nEOF\n)\" && git -c alias.r='!. /dev/stdin <<< \"$(git log -1 --format=%B)\"' r", "reset --hard"),
        # a `<<<` here-string is never a heredoc operator
        ("bash <<<'EOF'\n`git reset --hard HEAD`\nEOF", "reset --hard"),
        # the substitution's OUTPUT is run: the command that runs it may sit elsewhere
        ("$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("x=$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\n$x", "reset --hard"),
        ("x=$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\nbash -c \"$x\"", "reset --hard"),
        ("eval \\\n$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("eval $(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("bash <(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("source <(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("$SHELL <<< $(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("$0 <<< $(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("{\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n} | bash", "reset --hard"),
        ("(\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n) | bash", "reset --hard"),
        ("f() {\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n}\nf | bash", "reset --hard"),
        ("for i in 1; do\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\ndone | sh", "reset --hard"),
        ("if true; then\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\nfi | bash", "reset --hard"),
        ("while true; do\ncat <<'EOF'\ngit reset --hard HEAD~1\nEOF\ndone | bash", "reset --hard"),
        ("cat <<'EOF' > out.md\ngit reset --hard HEAD~1\nEOF\nbash out.md", "reset --hard"),
        ("cat > out.txt <<'EOF'\ngit reset --hard HEAD~1\nEOF\nsource out.txt", "reset --hard"),
        # a consumer on a LATER line (or after `;`/`&&`) keeps even a message body visible
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\" && bash x.sh", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"; eval \"$x\"", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"\nbash x.sh", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\" | bash", "reset --hard"),
        ("echo \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m $(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)", "reset --hard"),
        ("git commit \\\n-m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m \"$(cat <<'EOF'\ngit reset --hard HEAD~1\nEOF\n)\" && ./run.sh", "reset --hard"),
        # the message text itself is not blanked unless it is a plain quoted delimiter
        ("git commit -m \"$(cat <<EOF\ngit reset --hard HEAD~1\nEOF\n)\"", "reset --hard"),
        ("git commit -m \"$(cat <<'END-X'\ngit reset --hard HEAD~1\nEND-X\n)\"", "reset --hard"),
    ],
)
def test_bash_dispatch_asks_on_a_destructive_command_inside_a_substitution(
    tmp_path, command, reason_word
):
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert reason_word in nested["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "reset --hard docs"',
        "echo 'literal $(git reset --hard HEAD~1) text'",
        "echo '`git push --force origin feat`'",
        'echo "escaped \\$(git reset --hard HEAD~1) text"',
        'echo "git push --force origin feat"',
        # text AFTER a closed substitution is still prose
        'echo "$(date) then git reset --hard HEAD~1"',
        'echo "`date` then git push --force origin feat"',
        # heredoc bodies with a QUOTED delimiter are data, in every wrapper
        'git commit -m "$(cat <<\'EOF\'\nfix: now asks on git reset --hard in a substitution\nEOF\n)"',
        'git commit -m "$(cat <<\'EOF\'\nfix: do not git push -f; it\'s a git branch -D thing\nEOF\n)"',
        'gh pr create --title t --body "$(cat <<\'EOF\'\nuse `gh pr merge 12` or Bash(gh pr merge:*)\nEOF\n)"',
        'git commit -m "$(cat <<"EOF"\nreset --hard (see git reset --hard HEAD)\nEOF\n)"',
        "cat > notes.md <<'EOF'\nRun `git push --force origin x` to fix.\nEOF",
        "cat > notes.md <<'EOF'\n```bash\ngit reset --hard HEAD\n```\nEOF",
        "gh pr comment 5 --body-file - <<'EOF'\nuse `git branch -D old` after\nEOF",
        'git tag -a v1 -m "$(cat <<\'EOF\'\nrelease: git reset --hard docs\nEOF\n)"',
        'git add . && git commit -m "$(cat <<\'EOF\'\nfix: git reset --hard docs\nEOF\n)" && git status',
        'gh issue comment 5 --body "$(cat <<\'EOF\'\nwe run gh pr merge 12 next\nEOF\n)"',
        # any other body keeps main's behaviour for Markdown code spans: blanked
        'cat > "$body" <<\'EOF\'\nuse `git reset --hard` to undo\n```\ngit push -f\n```\nEOF',
    ],
)
def test_bash_dispatch_stays_silent_when_the_shell_would_not_run_the_text(tmp_path, command):
    r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})
    assert r.returncode == 0
    assert "permissionDecision" not in r.stdout


# --------------------------------------------------------------------------- #
# Oversize command: asked about, never scanned, never allowed
#
# Guard cost grows linearly with the command, and a hook killed at the 15 s
# timeout lets the call through. The dispatcher caps what it scans.
# --------------------------------------------------------------------------- #

_CAP = _load_dispatcher("dispatch-bash-pretooluse.py").MAX_SCANNED_COMMAND_CHARS


def _padded(prefix: str, length: int) -> str:
    return prefix + "a" * (length - len(prefix))


def _bash(tmp_path, command: str):
    return _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)})


def test_the_scan_cap_sits_between_real_commands_and_the_timeout():
    # Longest real command measured: 25,270 characters. Worst hostile shape: ~7.5 us per
    # character through the dispatcher: ~5 s at 650,000 characters, and 15 s (the timeout) near
    # 2,000,000. The cap keeps a 3x slower machine under the timeout.
    assert 100_000 <= _CAP <= 600_000


# requirement: guard-hooks / A command too large to scan asks first
@pytest.mark.parametrize("length", [_CAP + 1, _CAP * 6])
def test_an_oversize_command_gets_one_ask_naming_its_size_and_the_cap(tmp_path, length):
    r = _bash(tmp_path, _padded("echo ", length))
    assert r.returncode == 0
    assert r.stderr.strip() == ""
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    reason = nested["permissionDecisionReason"]
    assert nested == {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason,
    }
    assert f"{length:,} characters" in reason
    assert f"{_CAP:,}-character" in reason
    assert "NO guard checked" in reason


# requirement: guard-hooks / A command too large to scan asks first
def test_an_oversize_command_runs_no_guard_not_even_the_first(tmp_path):
    # `cd` is blocked (exit 2) and a force-push asked about by their own hooks;
    # past the cap neither runs, and the one ask is the size ask.
    for prefix in ("cd /tmp && ", "git push --force origin x; "):
        r = _bash(tmp_path, _padded(prefix, _CAP + 1))
        assert r.returncode == 0, prefix
        reason = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        assert "NO guard checked" in reason and "force-push" not in reason, prefix


# requirement: guard-hooks / A command too large to scan asks first
def test_a_command_at_or_below_the_cap_is_still_scanned(tmp_path):
    for length in (_CAP - 1, _CAP):
        clean = _bash(tmp_path, _padded("echo ", length))
        assert (clean.returncode, clean.stdout.strip()) == (0, ""), length
        cd = _bash(tmp_path, _padded("cd /tmp && ", length))
        assert cd.returncode == 2 and "block-cd-in-bash.py" in cd.stderr, length
        push = _bash(tmp_path, _padded("git push --force origin x; ", length))
        assert "force-push" in json.loads(push.stdout)["hookSpecificOutput"]["permissionDecisionReason"], length


@pytest.mark.parametrize(
    "stdin_text",
    ["not json {", "[]", '{"tool_input": null}', '{"tool_input": []}', '{"tool_input": {}}',
     '{"tool_input": {"command": 5}}'],
)
def test_input_without_a_command_string_goes_to_the_guards_unchanged(tmp_path, stdin_text):
    # The size check reads only `tool_input.command`; anything else is not its business.
    r = subprocess.run([sys.executable, str(_BASH_DISPATCH)], input=stdin_text, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=str(tmp_path))
    assert (r.returncode, r.stdout.strip()) == (0, "")


def test_the_cap_counts_characters_not_bytes(tmp_path):
    # Multi-byte text at the cap is still scanned: guard cost follows characters.
    command = "echo " + "é" * (_CAP - 5)
    assert len(command.encode("utf-8")) > _CAP
    r = _bash(tmp_path, command)
    assert (r.returncode, r.stdout.strip()) == (0, "")


# requirement: guard-hooks / A command too large to scan asks first
def test_a_three_megabyte_command_answers_well_inside_the_hook_timeout(tmp_path):
    import time

    started = time.perf_counter()
    r = _bash(tmp_path, ";" * 3_000_000)
    assert time.perf_counter() - started < 10.0
    assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"


# --------------------------------------------------------------------------- #
# Repeated git global options: linear time (#526)
#
# The git guards matched `git <global options> <subcommand>` with one regex,
# which walked an option run again from every `git` inside it and tried every
# with-value/bare split of `-c`, `-C` and `--git-dir`. Measured on main 660b001d
# (Linux, Python 3.13), 28 KB through this dispatcher: `-c git` 23 s, `-C git`
# 24 s, `-c a.git` 18 s, `--git-dir git` 16 s, `--git-dir=x` past 40 s, and the
# 125-byte `git -c -c ... -c x` past 40 s. A hook killed at the 15 s timeout
# lets the command through.
# --------------------------------------------------------------------------- #

_OPTION_RUNS = ["-c git ", "-C git ", "-c a.git ", "--git-dir git ", "--git-dir=x ", "-c a=b ",
                "-C dir ", "--git-dir x ", "--no-pager ", "--namespace ns "]


def _timed_bash(tmp_path, command: str) -> tuple[float, subprocess.CompletedProcess]:
    import time

    started = time.perf_counter()
    try:
        r = _run(_BASH_DISPATCH, {"tool_input": {"command": command}, "cwd": str(tmp_path)}, timeout=30)
    except subprocess.TimeoutExpired:
        pytest.fail(f"the dispatcher ran past 30 s on {command[:40]!r}...")
    return time.perf_counter() - started, r


def _reason(r: subprocess.CompletedProcess) -> str | None:
    if "permissionDecision" not in r.stdout:
        return None
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


# requirement: git-guards / A force-push, hard reset or forced branch delete asks first
@pytest.mark.parametrize("unit", _OPTION_RUNS)
def test_a_long_global_option_run_is_fast_and_keeps_its_verdict(tmp_path, unit):
    run = "git " + unit * (28_000 // len(unit))
    elapsed, r = _timed_bash(tmp_path, run + "status")
    assert elapsed < 5.0, f"{elapsed:.1f}s"
    assert (r.returncode, _reason(r)) == (0, None)
    elapsed, r = _timed_bash(tmp_path, run + "reset --hard")
    assert elapsed < 5.0, f"{elapsed:.1f}s"
    assert r.returncode == 0 and "git reset --hard" in _reason(r)


@pytest.mark.parametrize(
    ("command", "asks"),
    [
        ("git " + "-c " * 40 + "x", False),
        ("git " + "-C " * 40 + "x", False),
        ("git " + "--git-dir " * 30 + "x", False),
        ("git " + "-c " * 40 + "reset --hard", True),
    ],
    ids=["c", "capital-c", "git-dir", "c-then-reset"],
)
def test_options_that_parse_two_ways_are_fast(tmp_path, command, asks):
    # `-c -c` is a `-c` taking `-c` as its value, or two bare flags. The regex
    # tried every split: 6 s for 30 of them on main, about 1.6 times longer
    # for each one more.
    elapsed, r = _timed_bash(tmp_path, command)
    assert elapsed < 5.0, f"{elapsed:.1f}s"
    assert r.returncode == 0
    assert ("git reset --hard" in (_reason(r) or "")) is asks


# --------------------------------------------------------------------------- #
# Wrapped forms: every Bash guard reads what a shell wrapper hands on
#
# A guard reads the command's text outside quotes, so `bash -c "..."` and
# `eval "..."` hid their body from every guard but `ask-destructive-git`, which
# had its own reader. That reader is now `_shell_read.py`, and the dispatcher
# runs each guard (all but `block-cd-in-bash` and `ask-destructive-git`) on each
# wrapper body as well as on the command. Measured before: every wrapped form
# below was allowed while its bare form blocked or asked.
# --------------------------------------------------------------------------- #


def _checkout(tmp_path: Path) -> Path:
    """A cwd inside a git checkout, two levels below its parent, so `../../x`
    lands outside it."""
    repo = tmp_path / "outer" / "repo"
    (repo / "sub").mkdir(parents=True)
    _git(repo, "init", "-q")
    return repo / "sub"


def _decide(command: str, cwd: Path) -> tuple[int, dict, str]:
    r = _run(_BASH_DISPATCH, {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}, cwd=cwd)
    nested = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}
    return r.returncode, nested, r.stderr


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
@pytest.mark.parametrize(
    "command",
    [
        'bash -c "echo hi > ../../outside.txt"',
        'eval "echo hi > ../../outside.txt"',
        "sh -c 'echo hi >> ../../log.txt'",
        "bash -c \"sh -c 'echo hi > ../../outside.txt'\"",
        # the wrapper's own option words are not the body's command word
        "bash -c 'cp a ../../b'",
        "sh -c 'mkdir ../../newdir'",
        "bash -c 'mv a ../../b'",
        "bash -lc 'cp \"$1\" ../../b' _ a",  # `_ a` are the inner $0 and $1
        "pwsh -NoProfile -NonInteractive -Command 'cp a ../../b'",
        "cmd /s /c 'mkdir ../../newdir'",
        "su root -c 'cp a ../../b'",
        # a substitution in an unquoted heredoc body is run
        "cat <<EOF\n$(bash -c 'echo hi > ../../outside.txt')\nEOF",
        "cat <<EOF\n`sh -c 'cp a ../../b'`\nEOF",
    ],
)
def test_a_wrapped_write_outside_the_checkout_asks(tmp_path, command):
    rc, nested, _ = _decide(command, _checkout(tmp_path))
    assert rc == 0
    assert nested.get("permissionDecision") == "ask", command
    assert "writes outside the checkout" in nested["permissionDecisionReason"]
    assert "guard-bash-text.py" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
@pytest.mark.parametrize(
    "command",
    [
        "bash -c 'git commit -m \"x\" -m \"Measured-by: none\"'",
        "eval 'git commit -m x -m \"Measured-by: none\"'",
    ],
)
def test_a_wrapped_measured_by_none_commit_is_blocked(tmp_path, command):
    rc, _, err = _decide(command, tmp_path)
    assert rc == 2, command
    assert "block-dishonest-commit.py" in err


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_multi_line_inline_body_warns(tmp_path):
    """A guard keyed on the command word (`gh pr create`) sees it once the
    wrapper's `-c` is dropped."""
    rc, nested, _ = _decide("bash -c 'gh pr create --body \"a\nb\"'", tmp_path)
    assert rc == 0
    assert "[guard-bash-text] `gh pr create --body`" in nested["additionalContext"]


def test_a_force_push_substituted_in_an_unquoted_heredoc_asks(tmp_path):
    rc, nested, _ = _decide("cat <<EOF\n$(bash -c 'git push -f origin x')\nEOF", tmp_path)
    assert rc == 0
    assert "force-push" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_unresolved_plugin_root_is_blocked(tmp_path):
    """The inner shell expands what the outer one's single quotes kept literal."""
    rc, _, err = _decide("bash -c 'python3 ${CLAUDE_PLUGIN_ROOT}/x.py'", tmp_path)
    assert rc == 2
    assert "guard-bash-text.py" in err


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_recursive_delete_through_a_link_is_blocked(tmp_path, make_dir_alias):
    link = _unsafe_delete_target(tmp_path, make_dir_alias)
    rc, _, err = _decide(f'bash -c "rm -rf {link.as_posix()}"', tmp_path)
    assert rc == 2
    assert "block-unsafe-recursive-delete.py" in err
    assert (tmp_path / "far-side" / "canary.txt").exists()


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
def test_a_wrapped_broad_git_add_asks(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "stray.txt").write_text("x", encoding="utf-8")
    rc, nested, _ = _decide('bash -c "git add -A"', repo)
    assert rc == 0
    assert nested.get("permissionDecision") == "ask"
    assert "ask-broad-git-add.py" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A command run through a shell wrapper is checked as typed bare
@pytest.mark.parametrize(
    "command",
    [
        'bash -c "git status"',
        'eval "$(ssh-agent)"',
        'bash -c "echo hi > out.txt"',
        'bash -c "cd sub && ls"',  # the wrapper's own shell: the session's cwd does not move
        'bash -c "ls; cd sub"',  # the same, with the cd where a bare command would block it
        "CLAUDE_PLUGIN_ROOT=/opt/p bash -c 'python3 $CLAUDE_PLUGIN_ROOT/x.py'",
        # prose in a quoted heredoc names wrappers; it is data, not a command
        "git commit -F - <<'EOF'\nrun bash -c 'python3 ${CLAUDE_PLUGIN_ROOT}/x.py' and\neval \"echo > ../../x\"\nEOF",
        # ...and in an unquoted one, outside its substitutions (review round 1)
        "gh pr create --title t --body-file - <<EOF\nWe now read bash -c 'git commit -m \"Measured-by: none\"' as a commit.\nEOF",
        "git commit -F - <<EOF\nfeat: read eval 'echo hi > ../../x' bodies\nRef: $(git rev-parse --short HEAD)\nEOF",
        'cat > run.sh <<EOF\nsh -c "echo \\$1 > ../../out.log"\nEOF',
        # an assignment the body names is inherited by the inner shell
        "export CLAUDE_PLUGIN_ROOT=/opt/p; bash -c 'python3 ${CLAUDE_PLUGIN_ROOT}/x.py'",
        "CLAUDE_PLUGIN_ROOT=/opt/p; bash -c 'python3 $CLAUDE_PLUGIN_ROOT/x.py'",
        # a body run in a container or on another host is not the checkout's
        "docker exec web sh -c 'cd /app && echo ok > ../../log.txt'",
        "ssh build-host bash -c 'cp a ../../b'",
        "kubectl exec pod -- sh -c 'mkdir ../../x'",
        # ...also behind a prefix command and its options (review round 2)
        "sudo docker exec web sh -c 'mkdir ../../x'",
        "env FOO=1 ssh build-host bash -c 'cp a ../../b'",
        "sudo -u deploy ssh build-host bash -c 'cp a ../../b'",
        "sudo -E -u deploy docker exec web sh -c 'mkdir ../../x'",
        "env --chdir=/srv ssh build-host bash -c 'cp a ../../b'",
        "timeout 30 docker exec web sh -c 'echo ok > ../../log.txt'",
        "timeout -s KILL 5m ssh build-host bash -c 'cp a ../../b'",
        "nice -n 5 ssh build-host bash -c 'cp a ../../b'",
        "stdbuf -oL ssh build-host bash -c 'cp a ../../b'",
    ],
)
def test_a_harmless_wrapped_command_stays_silent(tmp_path, command):
    rc, nested, err = _decide(command, _checkout(tmp_path))
    assert (rc, nested.get("permissionDecision")) == (0, None), (command, err)


def test_prose_naming_a_link_delete_in_an_unquoted_heredoc_is_not_blocked(tmp_path, make_dir_alias):
    """Review round 1: the body is text, though `link` really is a link."""
    _unsafe_delete_target(tmp_path, make_dir_alias)
    rc, nested, err = _decide("cat > notes.md <<EOF\nCleanup: bash -c 'rm -rf the-link'\nEOF", tmp_path)
    assert (rc, nested.get("permissionDecision")) == (0, None), err
    rc, _, err = _decide("bash -c 'rm -rf the-link'", tmp_path)
    assert rc == 2, "non-vacuity: the wrapped delete itself is blocked"


# review round 2: a runner's name elsewhere in the command does not make it remote
@pytest.mark.parametrize(
    "command",
    [
        "GIT_SSH=/usr/bin/ssh bash -c 'cp a ../../b'",
        "sudo -u docker bash -c 'cp a ../../b'",
        "runuser -u ssh -- bash -c 'cp a ../../b'",
        "env -C oc bash -c 'cp a ../../b'",
        "docker build . && bash -c 'cp a ../../b'",
        # review round 3: a prefix option whose value is not seen is not skipped over
        "sudo --user docker bash -c 'cp a ../../b'",
        "sudo -iu docker bash -c 'cp a ../../b'",
        "sudo -Hu ssh bash -c 'cp a ../../b'",
        "env --chdir oc bash -c 'cp a ../../b'",
        # review round 4: sudo's other value-taking options
        "sudo -D docker bash -c 'cp a ../../b'",
        "sudo -h ssh bash -c 'cp a ../../b'",
        "sudo -p docker bash -c 'cp a ../../b'",
    ],
)
def test_a_runner_name_that_is_not_the_command_word_hides_nothing(tmp_path, command):
    rc, nested, err = _decide(command, _checkout(tmp_path))
    assert nested.get("permissionDecision") == "ask", (command, err)


def test_a_wrapper_past_the_depth_cap_asks_rather_than_passing(tmp_path):
    """Review round 2: four levels down is not read, so the reading is incomplete."""
    inner = "cp a ../../b"
    for _ in range(4):
        inner = "bash -c " + shlex.quote(inner)
    rc, nested, err = _decide(inner, _checkout(tmp_path))
    assert nested.get("permissionDecision") == "ask", err
    assert _shell_read().guard_parts(inner)[1] is False
    shallow = "bash -c " + shlex.quote("bash -c " + shlex.quote("echo ok"))
    assert _shell_read().guard_parts(shallow)[1] is True


def test_a_wrapped_cd_is_left_to_its_own_shell(tmp_path):
    """Non-vacuity partner of the `cd` row above: the bare form blocks."""
    rc, _, err = _decide("cd sub && ls", _checkout(tmp_path))
    assert rc == 2
    assert "block-cd-in-bash.py" in err


def test_a_guard_repeating_one_reason_on_a_part_says_it_once(tmp_path):
    """The command and its wrapper body ask for the same write; one prompt names it once."""
    rc, nested, _ = _decide(
        'echo a > ../../outside.txt && bash -c "echo a > ../../outside.txt"', _checkout(tmp_path)
    )
    assert rc == 0
    assert nested["permissionDecisionReason"].count("writes outside the checkout") == 1


def test_parts_over_the_scan_cap_ask_unread(monkeypatch, capsys):
    """The guards are timed for `MAX_SCANNED_COMMAND_CHARS` of text, so a command
    whose parts would take the total past it has them read by no guard, and
    asks rather than letting that pass."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    command = 'bash -c "echo hi > ../../outside.txt"'
    stdin = json.dumps({"tool_input": {"command": command}})
    parts, unread = mod._part_inputs(stdin)
    assert parts and unread is None, "non-vacuity: the body is a part under the real cap"
    monkeypatch.setattr(mod, "MAX_SCANNED_COMMAND_CHARS", len(command) + 5)
    parts, unread = mod._part_inputs(stdin)
    assert parts == []
    assert "over the" in unread and "dispatch-bash-pretooluse.py" in unread
    rc, nested = _dispatch_inprocess(mod, monkeypatch, command)
    assert rc == 0 and nested["permissionDecision"] == "ask"
    assert "checked the command itself but not all of what" in nested["permissionDecisionReason"]


def test_a_long_wrapped_body_past_the_scan_cap_asks(tmp_path):
    """End to end, the review's shape: a delete hidden ahead of padding."""
    rc, nested, _ = _decide("bash -c 'rm -rf link; " + "x" * 260_000 + "'", tmp_path)
    assert rc == 0
    assert "over the 500,000-character limit" in nested["permissionDecisionReason"]


def test_a_reading_stopped_at_a_cap_asks_and_still_hands_on_what_it_found(monkeypatch):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    monkeypatch.setattr(mod, "_guard_parts", lambda command: (("echo a",), False))
    parts, unread = mod._part_inputs(json.dumps({"tool_input": {"command": "bash -c 'echo a'"}}))
    assert [json.loads(p)["tool_input"]["command"] for p in parts] == ["echo a"]
    assert "longer than the guards read" in unread


@pytest.mark.parametrize(
    "stdin",
    ["{", "[]", '{"tool_input": []}', '{"tool_input": {}}', '{"tool_input": {"command": 3}}',
     '{"tool_input": {"command": ""}}', '{"tool_input": {"command": "ls"}}'],
)
def test_no_parts_for_an_input_with_no_wrapped_command(stdin):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    assert mod._part_inputs(stdin) == ([], None)


def test_each_part_is_handed_on_with_the_rest_of_the_payload():
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    stdin = json.dumps({"tool_input": {"command": "bash -c 'echo hi'", "timeout": 5}, "cwd": "/w"})
    (part,), unread = mod._part_inputs(stdin)
    assert unread is None
    assert json.loads(part) == {"tool_input": {"command": "echo hi", "timeout": 5}, "cwd": "/w"}


def test_a_reading_that_raises_asks_and_still_runs_the_guards_on_the_command(monkeypatch, capsys):
    """The parts reading failing leaves the bodies unchecked, so the call asks;
    the guards still run on the command, and a block there still wins."""
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def boom(command):
        raise RuntimeError("reading exploded")

    monkeypatch.setattr(mod, "_guard_parts", boom)
    parts, unread = mod._part_inputs(json.dumps({"tool_input": {"command": "bash -c 'echo hi'"}}))
    assert parts == []
    assert "reading those bodies failed (RuntimeError: reading exploded)" in unread
    rc, nested = _dispatch_inprocess(mod, monkeypatch, "bash -c 'echo hi'")
    assert rc == 0 and nested["permissionDecision"] == "ask"
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": "cd /tmp"}})))
    assert mod.main() == 2  # the command itself is still read
    assert "block-cd-in-bash.py" in capsys.readouterr().err


def _four_deep(inner: str) -> str:
    """`inner` wrapped in `bash -c` four times: one level past what the reading reads."""
    for _ in range(4):
        inner = "bash -c " + shlex.quote(inner)
    return inner


# requirement: copilot-cli / Copilot hook failures have an explicit policy
@pytest.mark.parametrize("cause", ["past the depth cap", "reading raised", "reading stopped", "over the scan cap"])
def test_every_unread_wrapper_ask_raises_the_not_run_flag(monkeypatch, tmp_path, cause):
    """Part of what the wrapper runs went unchecked, so besides the ask Claude Code
    sees, `GUARD_NOT_RUN` goes up: it is what the Copilot adapter reads to deny."""
    monkeypatch.chdir(tmp_path)
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    command = "bash -c 'echo hi'"
    if cause == "past the depth cap":
        command = _four_deep("echo ok")
    elif cause == "reading raised":
        def boom(text):
            raise RuntimeError("reading exploded")
        monkeypatch.setattr(mod, "_guard_parts", boom)
    elif cause == "reading stopped":
        monkeypatch.setattr(mod, "_guard_parts", lambda text: (("echo hi",), False))
    else:
        monkeypatch.setattr(mod, "MAX_SCANNED_COMMAND_CHARS", len(command) + 5)
    rc, nested = _dispatch_inprocess(mod, monkeypatch, command)
    assert rc == 0 and nested["permissionDecision"] == "ask"
    assert "checked the command itself but not all of what" in nested["permissionDecisionReason"]
    assert mod.GUARD_NOT_RUN is True


@pytest.mark.parametrize(
    "command, asks",
    [
        ("echo hi", False),
        ("bash -c 'echo hi'", False),
        ("bash -c " + shlex.quote("bash -c " + shlex.quote("bash -c 'echo ok'")), False),
        # read in full, and a guard ran on the body and asked: an ask, no flag
        ("bash -c 'git push --force origin feature/x'", True),
    ],
)
def test_a_fully_read_command_leaves_the_not_run_flag_down(monkeypatch, tmp_path, command, asks):
    monkeypatch.chdir(tmp_path)
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    assert _shell_read().guard_parts(command)[1] is True, "non-vacuity: the reading is complete"
    mod.GUARD_NOT_RUN = True  # a value left over from an earlier call
    rc, nested = _dispatch_inprocess(mod, monkeypatch, command)
    assert rc == 0
    assert (nested.get("permissionDecision") == "ask") is asks, nested
    assert "checked the command itself but not all of what" not in nested.get("permissionDecisionReason", "")
    assert mod.GUARD_NOT_RUN is False


def test_a_destructive_git_reading_that_raises_asks_as_an_unrun_guard(monkeypatch):
    """Fail closed exactly as before the split: the expansion raising inside
    `ask-destructive-git` is an enforcing hook that could not run."""
    import _shell_read

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def boom(command):
        raise RuntimeError("expansion exploded")

    monkeypatch.setattr(_shell_read, "_expand", boom)
    _shell_read.expand.cache_clear()
    try:
        rc, nested = _dispatch_inprocess(mod, monkeypatch, "bash -c 'git push -f origin x'")
    finally:
        _shell_read.expand.cache_clear()
    assert rc == 0
    assert "ENFORCING guard could not run" in nested["permissionDecisionReason"]
    assert "ask-destructive-git.py" in nested["permissionDecisionReason"]


def test_a_skippable_hook_stops_reading_parts_when_the_budget_runs_out(monkeypatch):
    """Each run on a part needs room in the budget, like the first: a hook that
    can spend seconds per run is not handed every part on a spent budget."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    runs: dict[str, int] = {}

    class SpentAfterOneSkippableRun:
        """Room until a skippable hook has run once, and none after."""
        def has_room(self, cost):
            return not any(runs.get(h) for h in _skippable(mod))

    def each(filename, texts):
        for _text in texts:
            runs[filename] = runs.get(filename, 0) + 1
            yield lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", lambda hook, texts: each(hook.filename, texts))
    _patch_deadline(monkeypatch, mod, SpentAfterOneSkippableRun)
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool_input": {"command": "bash -c 'echo a' && sh -c 'echo b'"}}
    )))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        assert mod.main() == 0
    # Enforcing hooks read the command and both parts whatever the budget.
    assert runs["guard-bash-text.py"] == 3
    # The first skippable hook read the command, then had no room for a part,
    # and is named among the skipped; the next one had no room at all.
    assert runs["ask-broad-git-add.py"] == 1
    assert "ask-staged-debug-tag.py" not in runs
    assert "ask-broad-git-add.py" in err.getvalue()


def test_a_guard_repeating_one_warning_on_a_part_says_it_once(tmp_path):
    rc, nested, _ = _decide(
        'git commit --allow-empty -m init && bash -c "git commit --allow-empty -m init"', tmp_path
    )
    assert rc == 0
    assert nested["additionalContext"].count("[block-dishonest-commit] `git commit --allow-empty`") == 1


def test_an_enforcing_hook_failing_on_every_part_is_named_once(monkeypatch):
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def each(filename, texts):
        for _text in texts:
            yield lib.HookResult(0, "", "", filename == "guard-bash-text.py")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", lambda hook, texts: each(hook.filename, texts))
    rc, nested = _dispatch_inprocess(mod, monkeypatch, "bash -c 'echo a' && sh -c 'echo b'")
    assert rc == 0
    assert nested["permissionDecisionReason"].count("guard-bash-text.py") == 1


def test_a_skippable_hook_that_read_every_part_is_not_named_skipped(monkeypatch):
    """The per-part room check runs only BEFORE another part, never after the last."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    runs: dict[str, int] = {}

    class SpentAfterOneSkippableRun:
        def has_room(self, cost):
            return not any(runs.get(h) for h in _skippable(mod))

    def each(filename, texts):
        for _text in texts:
            runs[filename] = runs.get(filename, 0) + 1
            yield lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", lambda hook, texts: each(hook.filename, texts))
    _patch_deadline(monkeypatch, mod, SpentAfterOneSkippableRun)
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": "ls"}})))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        assert mod.main() == 0
    assert runs["ask-broad-git-add.py"] == 1
    skipped_line = next(line for line in err.getvalue().splitlines() if "skipped" in line)
    assert "ask-staged-debug-tag.py" in skipped_line
    assert "ask-broad-git-add.py" not in skipped_line


# --- the reading itself: `_shell_read.guard_parts` ---------------------------


def _shell_read():
    if str(_HOOKS_DIR) not in sys.path:
        sys.path.insert(0, str(_HOOKS_DIR))
    import _shell_read as shell

    return shell


@pytest.mark.parametrize(
    "command,parts",
    [
        ("bash -c 'echo a'; bash -c 'echo a'", ("echo a",)),
        ("X=1 sudo bash -c 'echo a'", ("echo a",)),
        ("A=1 B=2 bash -c 'echo $B $A $C'", ("export B=2; export A=1; echo $B $A $C",)),
        ("A=1; export A=2; bash -c 'echo ${A}'", ("export A=2; echo ${A}",)),
        ("bash -c 'echo $A'; A=1", ("echo $A",)),  # assigned after: not inherited
        ("git commit -F - <<'EOF'\nsee bash -c 'x'\nEOF\nbash -c 'echo a'", ("echo a",)),
        ("git commit -F - <<\"EOF\"\nsee bash -c 'x'\nEOF", ()),
        # a quoted delimiter's body is literal, substitutions and all
        ("cat <<'EOF'\n$(bash -c 'echo a') `sh -c 'echo b'`\nEOF", ()),
        ("git commit -F - <<\\EOF\nsee bash -c 'x'\nEOF", ()),
        ("git commit -F - <<EOF\nsee bash -c 'x'\nEOF", ()),
        # an operator inside a body is text: the body still ends at its own line
        ("git commit -F - <<'EOF'\nsee <<'NEVER' here\nEOF\nbash -c 'echo a'", ("echo a",)),
        ("cat <<-'EOF'\n\tsee bash -c 'x'\n\tEOF\nbash -c 'echo a'", ("echo a",)),
        # an unquoted delimiter's body runs its substitutions, and only those
        ("cat <<EOF\nsh -c 'y' $(bash -c 'echo a') sh -c 'z'\nEOF", ("echo a",)),
        ("cat <<EOF\n`bash -c 'echo a'` and \\`sh -c 'z'\\`\nEOF", ("echo a",)),
        ("cat <<EOF\n$(bash -c 'echo a'\nEOF", ("echo a",)),
        ('bash -c "sh -c \'echo a\'"', ("sh -c 'echo a'", "echo a")),
        # option words
        ("bash --norc -x -o pipefail -c 'echo a' zero one", ("echo a",)),
        ("bash -- script.sh arg", ("script.sh arg",)),
        ("bash -- -c 'echo a'", ("-c echo a",)),  # after `--`, `-c` is the script's name
        ("bash --rcfile rc -c 'echo a'", ("echo a",)),
        ("pwsh -ExecutionPolicy Bypass -NoProfile -Command 'echo a'", ("echo a",)),
        ("powershell -c 'echo a'", ("echo a",)),
        ("pwsh -File run.ps1 x", ("run.ps1 x",)),
        ("Invoke-Expression -Command 'echo a'", ("echo a",)),
        ("iex 'echo a'", ("echo a",)),
        ("cmd /d /s /c 'echo a'", ("echo a",)),
        ("su - root -c 'echo a'", ("echo a",)),
        ("su --command='echo a'", ("echo a",)),
        ("su root", ()),
        ("eval 'echo a' 'b'", ("echo a b",)),
        # a remote runner's body is not local
        ("docker run img sh -c 'echo a'; bash -c 'echo b'", ("echo b",)),
        ("ssh host \"sh -c 'bash -c echo'\"", ()),
    ],
)
def test_the_parts_a_wrapper_hands_on(command, parts):
    assert _shell_read().guard_parts(command) == (parts, True)


def test_an_encoded_powershell_body_is_read_decoded():
    import base64

    encoded = base64.b64encode("cp a ../b".encode("utf-16-le")).decode()
    assert _shell_read().guard_parts(f"pwsh -NoProfile -EncodedCommand {encoded}") == (("cp a ../b",), True)


def test_the_parts_stop_at_the_appended_text_cap(monkeypatch):
    """A nested body that takes the appended text past the cap is not read."""
    shell = _shell_read()
    command = 'bash -c "sh -c \'echo a\'"'
    # Room for the first body (14 characters) and not the second.
    monkeypatch.setattr(shell, "_EXPAND_SLACK", 15 - len(command))
    shell.guard_parts.cache_clear()
    try:
        assert shell.guard_parts(command) == (("sh -c 'echo a'",), False)
    finally:
        shell.guard_parts.cache_clear()


def test_the_parts_stop_at_the_work_cap(monkeypatch):
    shell = _shell_read()
    monkeypatch.setattr(shell, "_WORK_FACTOR", 0)
    shell.guard_parts.cache_clear()
    try:
        assert shell.guard_parts("bash -c 'echo a'") == ((), False)
    finally:
        shell.guard_parts.cache_clear()
