"""Unit tests for `_dispatch_lib.py` — the module the two dispatcher scripts
share to run sibling hooks in-process. These target the load-isolation and
loud-fail-open behavior added after a code review found both were previously
silent: an unhandled exception discarded all its diagnostic output on exit 0
(stderr is dropped entirely on a non-blocking exit per the documented
PreToolUse hook contract), and a hook that failed to LOAD could crash the
whole dispatcher, taking out every hook positioned after it in the list.

The quote stripping and the git invocation matcher, once in `_dispatch_lib.py`,
live in `_shell_text.py`; their tests stay here and load that module as
`shell_text`.
"""

from __future__ import annotations

import importlib.util
import json
import random
import re
from pathlib import Path
from types import ModuleType

import pytest
from time_budget import budget

_HOOKS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"
_LIB_PATH = _HOOKS_DIR / "_dispatch_lib.py"
_SHELL_TEXT_PATH = _HOOKS_DIR / "_shell_text.py"


def _load_module(name: str = "dispatch_lib_under_test", path: Path = _LIB_PATH):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lib = _load_module()
# The quote stripping and the git matcher moved out of `_dispatch_lib.py` into
# `_shell_text.py`; their tests stay here and reach them in their real home.
shell_text = _load_module("shell_text_under_test", _SHELL_TEXT_PATH)


def _stub_module(name: str, main_body: str) -> ModuleType:
    mod = ModuleType(name)
    exec(compile(main_body, f"<stub:{name}>", "exec"), mod.__dict__)
    return mod


# --------------------------------------------------------------------------- #
# run_hook: exception / SystemExit handling
# --------------------------------------------------------------------------- #

def test_run_hook_raising_main_is_loud_fail_open():
    mod = _stub_module("stub_raises", "def main():\n    raise RuntimeError('boom')\n")
    result = lib.run_hook(mod, "{}")
    assert result.code == 0
    assert result.errored is True
    assert "boom" in result.stderr
    assert "RuntimeError" in result.stderr


def test_run_hook_clean_main_is_not_flagged_errored():
    mod = _stub_module("stub_clean", "def main():\n    return 0\n")
    result = lib.run_hook(mod, "{}")
    assert result.code == 0
    assert result.errored is False


def test_run_hook_system_exit_int_code_preserved_and_not_errored():
    mod = _stub_module("stub_exit_2", "import sys\ndef main():\n    sys.exit(2)\n")
    result = lib.run_hook(mod, "{}")
    assert result.code == 2
    assert result.errored is False


def test_run_hook_bare_system_exit_is_not_errored():
    # A bare `sys.exit()` (no args) is a normal, intentional success exit —
    # must NOT be misclassified as an error (regression: e.code is None was
    # once treated the same as a non-int code).
    mod = _stub_module("stub_bare_exit", "import sys\ndef main():\n    sys.exit()\n")
    result = lib.run_hook(mod, "{}")
    assert result.code == 0
    assert result.errored is False


def test_run_hook_system_exit_non_int_code_is_loud_fail_open():
    mod = _stub_module("stub_exit_str", "import sys\ndef main():\n    sys.exit('bad happened')\n")
    result = lib.run_hook(mod, "{}")
    assert result.code == 0
    assert result.errored is True
    assert "bad happened" in result.stderr


# --------------------------------------------------------------------------- #
# load_declared_hook: load-failure isolation
# --------------------------------------------------------------------------- #

def _run_once(filename: str, stdin_text: str):
    return next(lib.run_loaded_hook_each(lib.load_declared_hook(filename), [stdin_text]))


def test_a_missing_hook_file_is_an_isolated_load_failure():
    result = _run_once("this-file-does-not-exist.py", "{}")
    assert result.code == 0
    assert result.errored is True
    assert "this-file-does-not-exist.py" in result.stderr


def test_a_real_sibling_loads_and_runs():
    result = _run_once("warn-stray-scratch-artifact.py", '{"tool_input": {"command": "ls"}}')
    assert result.errored is False
    assert result.code == 0


@pytest.mark.parametrize("code", [0, 2, None])
def test_a_guard_exiting_at_import_is_an_isolated_load_failure(tmp_path, monkeypatch, code):
    """`sys.exit()` at import raises `SystemExit`, not an `Exception`: it must
    still be one guard's load failure, classed from its source, not the end of
    the dispatcher."""
    monkeypatch.setattr(lib, "_HOOKS_DIR", tmp_path)
    import sys

    monkeypatch.setattr(sys, "path", list(sys.path))  # loading puts the dir on it
    (tmp_path / "block-x.py").write_text(
        f'import sys\nHOOK_CLASS = "block"\nHOOK_WORST_CASE_SECONDS = 0.0\nsys.exit({code})\n',
        encoding="utf-8",
    )
    hook = lib.load_declared_hook("block-x.py")
    assert hook.module is None and hook.load_error.errored
    assert "failed to load block-x.py" in hook.load_error.stderr
    assert hook.declaration == lib.HookDeclaration("block", 0.0)


@pytest.mark.parametrize("fails", [False, True], ids=["loads", "then-fails"])
def test_a_guard_printing_at_import_writes_to_stderr_not_stdout(tmp_path, monkeypatch, capsys, fails):
    """The dispatcher's stdout is its one JSON answer, so text a guard prints while
    it loads goes to stderr; a guard that prints and then fails to load keeps its
    text too."""
    monkeypatch.setattr(lib, "_HOOKS_DIR", tmp_path)
    import sys

    monkeypatch.setattr(sys, "path", list(sys.path))  # loading puts the dir on it
    tail = "raise RuntimeError('planted')\n" if fails else ""
    (tmp_path / "warn-x.py").write_text(
        'HOOK_CLASS = "warn"\nHOOK_WORST_CASE_SECONDS = 0.0\nprint("planted import text")\n' + tail,
        encoding="utf-8",
    )
    capsys.readouterr()
    hook = lib.load_declared_hook("warn-x.py")
    out, _ = capsys.readouterr()
    assert out == ""
    notice = "[dispatch] warn-x.py printed while loading:\nplanted import text"
    assert (hook.module is None) is fails
    if fails:
        # In the load error Claude is shown, ahead of the traceback.
        assert notice in hook.load_error.stderr
        assert hook.load_error.stderr.index(notice) < hook.load_error.stderr.index("failed to load warn-x.py")
    else:
        assert hook.printed == notice


def test_load_hook_alone_sends_load_time_text_to_stderr(tmp_path, monkeypatch, capsys):
    """Called without a buffer, as outside the loop, the text still leaves stdout."""
    monkeypatch.setattr(lib, "_HOOKS_DIR", tmp_path)
    import sys

    monkeypatch.setattr(sys, "path", list(sys.path))
    (tmp_path / "warn-y.py").write_text('print("planted import text")\n', encoding="utf-8")
    capsys.readouterr()
    lib.load_hook("warn-y.py")
    out, err = capsys.readouterr()
    assert out == ""
    assert "[dispatch] warn-y.py printed while loading:\nplanted import text" in err


# --------------------------------------------------------------------------- #
# GIT_GLOBAL_OPTS / strip_quoted_spans — shared by every git-matching hook.
# Tested once here at the source rather than duplicated per hook: a fix (or a
# regression) in the shared pattern shows up in exactly one place.
# --------------------------------------------------------------------------- #

def _git_push_pattern():
    return shell_text.GitInvocation(r"push\b")


def _branch_create_pattern():
    return shell_text.GitInvocation(r"(?:checkout\s+-b|switch\s+(?:-c|--create))\s+(\S+)")


# The global-option pattern as it stood before #526, frozen as the reference
# `GitInvocation` is held to below. The git guards composed it as
# `GIT_CMD + GIT_SEP + <this> + <subcommand>` and searched with the result.
_SEP = r"(?:[ \t]|\\\r?\n)+"
_FROZEN_GLOBAL_OPTS = (
    r"(?:(?:(?:-[cC]" + _SEP + r"\S+)"
    r"|(?:--(?:git-dir|work-tree|namespace|super-prefix)\b(?:=\S+|" + _SEP + r"\S+)?)"
    r"|(?:-[A-Za-z])"
    r"|(?:--[A-Za-z][\w-]*(?:=\S+)?))" + _SEP + r")*"
)
# `_TAIL` now runs past the `&` of a redirection, on purpose; the copy follows, so the
# comparison below still holds `GitInvocation` to the composed pattern.
_TAIL = r"((?:\\\r?\n|(?<=[<>])&|&(?=>)|[^&|;\n])*)"


def test_the_exported_option_pattern_is_unchanged():
    # Repos with their own hooks may import it; #526 changed how the guards
    # here match, not what the constant says.
    assert shell_text.GIT_SEP == _SEP
    assert shell_text.GIT_GLOBAL_OPTS == _FROZEN_GLOBAL_OPTS


@pytest.mark.parametrize(
    ("after", "capture_opts"),
    [
        (r"push\b" + _TAIL, False),
        (r"reset\b" + _TAIL, False),
        (r"stash\b" + _TAIL, True),
        (r"(?:add|commit)\b", False),
        (r"(?:checkout\s+-b|switch\s+(?:-c|--create))\s+(\S+)", False),
    ],
)
def test_git_invocation_matches_what_the_old_pattern_matched(after, capture_opts):
    """Every match, group and span, on generated commands dense in the shapes
    that split two ways (`-c` with or without a value, `--git-dir=x` read as
    either long-option arm) and in `git` tokens inside option values."""
    opts = "(" + _FROZEN_GLOBAL_OPTS + ")" if capture_opts else _FROZEN_GLOBAL_OPTS
    old = re.compile(shell_text.GIT_CMD + _SEP + opts + after)
    new = shell_text.GitInvocation(after, capture_opts=capture_opts)
    tokens = ["git", "git", "GIT.exe", "-c", "-C", "x=y", "--git-dir", "--git-dir=x", "--work-tree",
              "--namespace", "--no-pager", "--bare", "-p", "push", "reset", "--hard", "stash", "status",
              "add", "commit", "checkout", "-b", "switch", "-cfoo", "--git-dirx", "--git-dir-x",
              "--foo=bar", "a.git", "x;git", "=", "-", "--", "-c=x", "\\", "pushx", "c",
              # An option value ending in `\`, which a following newline turns
              # into a continuation.
              "a\\", "k=v\\", "--git-dir=x\\"]
    seps = [" ", " ", " ", "  ", "\t", "\\\n", " \\\n ", "\n", ";", " && ", "", "\\\r\n", "\r", "\r\n"]
    # The `git `-prefixed half favours separators that continue a command, and
    # still draws every one, `\r` and `\\\r\n` included.
    git_seps = seps[:6] * 3 + seps
    rng = random.Random(20261118)
    commands = ["git " + "".join(rng.choice(tokens) + rng.choice(git_seps) for _ in range(rng.randint(1, 12)))
                for _ in range(1500)]
    commands += ["".join(rng.choice(tokens) + rng.choice(seps) for _ in range(rng.randint(1, 12)))
                 for _ in range(1500)]
    # Fixed cases where a named option's value is also the subcommand word, so
    # both readings reach a match: the regex reads the value first, and the
    # tail (or, for stash, the captured options) shows which reading won.
    commands += ["git --git-dir push push --force x", "git --work-tree stash stash pop",
                 "git --namespace reset reset --hard", "git --super-prefix add add x",
                 "git --git-dir checkout -b checkout -b y"]
    hits = 0
    for command in commands:
        want = [[m.span(g) for g in range(old.groups + 1)] for m in old.finditer(command)]
        got = [[m.span(g) for g in range(old.groups + 1)] for m in new.finditer(command)]
        assert got == want, repr(command)
        hits += bool(want)
        found = new.search(command)
        assert (found.span() if found else None) == (want[0][0] if want else None), repr(command)
    assert 0 < hits < len(commands), "the generated commands must hold both hits and misses"


@pytest.mark.parametrize("after", [r"(?:push)?", r"\s*", r"\s+\w+", r"\\?\w*", r"[ \t]*x", r".*"])
def test_git_invocation_refuses_a_subcommand_pattern_that_can_start_at_a_separator(after):
    # Each option step has one useful end only because the subcommand cannot
    # start where a shorter separator would leave the next item. The check
    # probes three short strings, so it catches a pattern that matches empty
    # or a separator before a word; it is not a proof for every pattern.
    with pytest.raises(ValueError, match="whitespace or a backslash"):
        shell_text.GitInvocation(after)


def test_git_invocation_accepts_every_subcommand_pattern_the_guards_use():
    for after in (r"push\b" + _TAIL, r"stash\b" + _TAIL, r"(?:add|commit)\b",
                  r"(?:checkout\s+-b|switch\s+(?:-c|--create))\s+(\S+)"):
        shell_text.GitInvocation(after)


def test_git_invocation_groups_read_like_a_match():
    m = shell_text.GitInvocation(r"stash\b" + _TAIL, capture_opts=True).search("ls; git -C a -c k=v stash pop && x")
    assert m.group() == "git -C a -c k=v stash pop "
    assert m.group(1) == "-C a -c k=v "
    assert m.group(2) == " pop "
    assert m.span(1) == (8, 20) and m.start(2) == 25 and m.end() == 30
    absent = shell_text.GitInvocation(r"push(x)?").search("git push")
    assert absent.group(1) is None and absent.span(1) == (-1, -1)


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git -c core.x=y push origin main",
        "git -C /some/path push origin main",
        "git --work-tree /some/path push origin main",
        "git --git-dir /some/path push origin main",
        "git --git-dir=/some/path push origin main",
        "git --namespace ns push origin main",
        "git --no-pager push origin main",
        "git --bare push origin main",
        "git -c core.x=y -C /some/path --work-tree /other push origin main",
    ],
)
def test_git_global_opts_recognizes_every_documented_prefix_shape(command):
    assert _git_push_pattern().search(command), f"expected a match for: {command!r}"


def test_git_global_opts_gap_fails_safe_without_eating_the_subcommand():
    # --exec-path is deliberately NOT in the named space-value-taking list
    # (see GIT_GLOBAL_OPTS's own docstring). Asserted as a SAFETY property, not
    # as required behavior: whatever this shape does, it must not produce a
    # garbled partial match that swallows the real subcommand token. Adding
    # `exec-path` to the named set later is a strict improvement and must NOT
    # make this test fail, so don't assert the no-match itself.
    command = "git --exec-path /x push origin main"
    m = _git_push_pattern().search(command)
    if m is not None:
        assert m.group(0).endswith("push"), (
            f"pattern matched but did not land on the `push` subcommand: {m.group(0)!r}"
        )


def test_git_global_opts_matches_a_legitimate_non_main_push_shape():
    # Push-SHAPE detection is separate from the main/master-target check a
    # caller layers on top. This asserts the shared pattern still matches an
    # ordinary feature-branch push (the target check is what spares it) — it is
    # not a false-positive test, despite what an earlier name here implied.
    assert _git_push_pattern().search("git push origin feature/x")


@pytest.mark.parametrize(
    "quoted_value",
    [
        '"/some/checkout path/with a space"',
        "'/some path/with a space'",
    ],
)
def test_strip_quoted_spans_lets_a_quoted_c_or_capital_c_value_with_a_space_match(quoted_value):
    # Before this fix, `-C "/path with space"` broke the mandatory trailing
    # `\s+` in GIT_GLOBAL_OPTS because `\S+` stopped at the space INSIDE the
    # still-quoted value — a real, not exotic, shape (e.g. a checkout under
    # something like "Documents/My Project" on macOS/Windows).
    command = f"git -C {quoted_value} push origin main"
    scanned = shell_text.strip_quoted_spans(command)
    assert _git_push_pattern().search(scanned), f"expected a match after stripping: {scanned!r}"


def test_strip_quoted_spans_is_length_preserving():
    # Length-preservation is load-bearing, not cosmetic: it's what lets a
    # caller capture a match GROUP against the scanned string (e.g. a branch
    # name) and re-slice the same offsets out of the ORIGINAL command to
    # recover real text a naive collapse-to-`''` would have destroyed.
    command = "git checkout -b 'feature/foo'"
    scanned = shell_text.strip_quoted_spans(command)
    assert len(scanned) == len(command)

    m = _branch_create_pattern().search(scanned)
    assert m is not None
    real_branch = command[m.start(1) : m.end(1)].strip("'\"")
    assert real_branch == "feature/foo"


def test_strip_quoted_spans_still_hides_a_git_command_mentioned_in_quoted_prose():
    # The original, pre-existing purpose of this function: a `git commit`
    # substring inside a quoted commit message / echoed string must not
    # itself look like a real invocation to a caller matching on `scanned`.
    command = 'echo "run git commit -m foo later" && ls'
    scanned = shell_text.strip_quoted_spans(command)
    assert "git commit" not in scanned


# --------------------------------------------------------------------------- #
# strip_quoted_spans -- the documented SCOPE of what it does and does not cover
# --------------------------------------------------------------------------- #


def test_strip_quoted_spans_keeps_executed_substitution_bodies_visible():
    # A backtick span and a `$(...)` inside double quotes are RUN by the shell,
    # so the guards must see them; the surrounding prose is still blanked.
    for command in (
        "echo `git commit -m x` && ls",
        'echo "say $(git commit -m x) now" && ls',
        'echo "say `git commit -m x` now" && ls',
    ):
        scanned = shell_text.strip_quoted_spans(command)
        assert "git commit -m x" in scanned, command
        assert len(scanned) == len(command)
    assert "say" not in shell_text.strip_quoted_spans('echo "say $(git commit -m x) now"')


def test_strip_quoted_spans_blanks_unexecuted_substitution_text():
    for command in (
        "echo '$(git commit -m x)' && ls",
        "echo '`git commit -m x`' && ls",
        'echo "\\$(git commit -m x)" && ls',
        'echo "\\`git commit -m x\\`" && ls',
    ):
        scanned = shell_text.strip_quoted_spans(command)
        assert "git commit" not in scanned, command
        assert len(scanned) == len(command)


M = "git commit -m \"$(cat <<'EOF'\n{body}\nEOF\n)\""


def test_strip_quoted_spans_blanks_a_commit_message_heredoc_body():
    command = M.format(body="fix: git push origin main `git reset --hard`")
    scanned = shell_text.strip_quoted_spans(command)
    assert "push origin main" not in scanned and "reset" not in scanned
    assert len(scanned) == len(command) and scanned.count("\n") == command.count("\n")


@pytest.mark.parametrize(
    "command",
    [
        "git tag -a v1 -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "gh pr create --title t --body \"$(cat <<\"EOF\"\ngit reset --hard\nEOF\n)\"",
        "gh issue comment 5 --body \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "gh pr create --title \"fix: x (y)\" --body \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "git add . && git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" && git status",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" && git push origin feat",
    ],
)
def test_strip_quoted_spans_blanks_each_message_verb_shape(command):
    assert "git reset --hard" not in shell_text.strip_quoted_spans(command)


def test_strip_quoted_spans_keeps_an_unquoted_heredoc_body_fully_visible():
    command = "cat <<EOF\nprose git reset --hard $(git push -f) `git branch -D x`\nEOF"
    assert shell_text.strip_quoted_spans(command) == command


def test_strip_quoted_spans_keeps_line_structure_and_crlf_of_a_blanked_body():
    command = "git commit -m \"$(cat <<'EOF'\r\nsecret one\r\nsecret two\r\nEOF\r\n)\"\r\n"
    scanned = shell_text.strip_quoted_spans(command)
    assert "secret" not in scanned
    assert scanned.count("\r\n") == command.count("\r\n") and len(scanned) == len(command)
    assert scanned.endswith("EOF\r\n)\"\r\n")


def test_strip_quoted_spans_skips_an_operator_written_inside_a_blanked_body():
    # `B`'s operator is inside A's body, so the backtick line after A is not B's
    # body and must stay visible.
    nested = "cat <<'A'\ncat <<'B'\nA\n`git reset --hard`\nB"
    assert "git reset --hard" in shell_text.strip_quoted_spans(nested)


@pytest.mark.parametrize(
    "command",
    [
        "cat > n.md <<'EOF'\ngit reset --hard\nEOF",                # bare heredocs: as on main
        "git commit -F - <<'EOF'\ngit reset --hard\nEOF",
        "cat <<'EOF' | bash\ngit reset --hard\nEOF",
        "x=$(cat <<'EOF'\ngit reset --hard\nEOF\n)\nbash -c \"$x\"",  # bare substitution
        "git commit -m \"$(cat <<EOF\ngit reset --hard\nEOF\n)\"",      # unquoted delimiter
        "git commit -m \"$(cat <<'END-X'\ngit reset --hard\nEND-X\n)\"",
        "git commit -m $(cat <<'EOF'\ngit reset --hard\nEOF\n)",        # no `\"` before `$(`
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" && bash x.sh",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"; eval \"$x\"",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" | sh",
        "git commit \\\n-m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",   # continued line
        "echo \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",                # not a message verb
        "$SHELL -c \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "$0 -c \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" -- $SHELL",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" -- ${SHELL}",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" -- $0",
        "git status \\\ngit commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",  # joined lines
        "git commit -m $(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",           # no `\"` before `$(`
        "git log \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",              # no message verb
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" | tee log",  # a pipe
        "git -c core.editor=bash commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "git -c core.editor=/bin/bash commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "git -c core.editor=bash.exe commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n )\"",       # not closed at once
        "git commit -m \"$(cat <<'EOF'\nEOF)\"; git reset --hard; : \"\nEOF\n)\"",
        "git commit -m \"$(cat <<'EOF'\nEOFx)\"; git reset --hard; : \"\nEOF\n)\"",
        "git commit -m \"$(cat <<'EOF'\nEOF\t)\"; git reset --hard; : \"\nEOF\n)\"",
        "cat > x.sh <<'EOF'\n echo ' ` '; git reset --hard; echo ' ` '\nEOF",   # quotes pair first
        "git commit -m x # \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",   # a comment
        "git commit -m 'a \"$(cat <<'EOF'\n'; git reset --hard\nEOF\n)\"",  # single quotes
        "git commit -m \"a | b\" -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\"",
        "git commit -m \"$(cat <<'EOF'\nEOF\ngit reset --hard\nEOF\n)\"",   # ends at the FIRST EOF
        "echo `cat <<'EOF'\n`git reset --hard`\nEOF",                       # backtick before the operator
        "echo 'x\ncat > f <<'EOF'\n`git reset --hard`\nEOF",                # stray single quote
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" && bash x.sh",
        "git commit -m \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" ; ./run.sh",
    ],
)
def test_strip_quoted_spans_defaults_to_visible_unless_a_message_heredoc(command):
    assert "git reset --hard" in shell_text.strip_quoted_spans(command)


def test_strip_quoted_spans_blanks_markdown_spans_after_balanced_earlier_quotes():
    command = "git commit -q -m 'chore: x' && cat > p.md <<'EOF'\nuse `git reset --hard`\nEOF"
    assert "git reset --hard" not in shell_text.strip_quoted_spans(command)


def test_strip_quoted_spans_blanks_nothing_past_the_operator_and_line_caps():
    def span(pad: int, ops: int) -> str:
        return "cat" + " " * pad + " > f <<'EOF'\nuse `git reset --hard` " + "<< " * ops + "\nEOF"

    assert "git reset --hard" not in shell_text.strip_quoted_spans(span(100, 100))
    assert "git reset --hard" in shell_text.strip_quoted_spans(span(100, 201))   # too many operators
    assert "git reset --hard" in shell_text.strip_quoted_spans(span(5000, 1))    # operator line too long


def test_strip_quoted_spans_stays_fast_and_total_on_hostile_input():
    import time

    cases = [
        "cat <<A\n" * 8000,                       # 64 KB of unterminated operators
        "cat <<A\n" * 25000,                      # 200 KB
        "printf '" + "x << y; " * 14000 + "'",    # 107 KB of `<<` on one line
        "cat <<'A'\n" * 3000 + "A\n",
        M.format(body="line\n" * 40000),
    ]
    for command in cases:
        started = time.perf_counter()
        scanned = shell_text.strip_quoted_spans(command)
        assert time.perf_counter() - started < budget(2.0), len(command)
        assert len(scanned) == len(command)


@pytest.mark.parametrize(
    "command",
    [
        "bash <<'EOF'\ngit reset --hard\nEOF",   # a shell runs its stdin
        "cat <<'EOF'\ngit reset --hard\n",        # no terminator line: leave it visible
        "cat <<<x\ngit reset --hard\nx",          # here-string, not a heredoc
        "bash <<<'EOF'\ngit reset --hard\nEOF",   # a quoted here-string is not one either
    ],
)
def test_strip_quoted_spans_leaves_executed_heredoc_shapes_visible(command):
    assert "reset --hard" in shell_text.strip_quoted_spans(command)


def test_strip_quoted_spans_heredoc_in_substitution_ignores_apostrophes():
    command = "x=\"$(cat <<'EOF'\ndon't\nEOF\n)\" && git reset --hard"
    scanned = shell_text.strip_quoted_spans(command)
    assert "git reset --hard" in scanned


def test_strip_quoted_spans_matches_shell_semantics_for_a_midword_apostrophe():
    # `echo don't && git push origin main && echo won't` — bash reads the span
    # between the two apostrophes as ONE single-quoted literal and never runs
    # the push, so a hook that stops seeing the `git push` here is CORRECT, not
    # bypassed. Pinned because it looks like a bypass on first read: "fixing"
    # it (e.g. requiring quotes at token boundaries) would make the git hooks
    # fire on commands the shell would never execute.
    command = "echo don't && git " + "push origin main && echo won't"
    scanned = shell_text.strip_quoted_spans(command)
    assert "git push" not in scanned


# --------------------------------------------------------------------------- #
# import resolution -- the hooks' one non-stdlib dependency
# --------------------------------------------------------------------------- #


def test_ensure_hooks_dir_importable_is_idempotent_and_adds_the_hooks_dir():
    import sys

    hooks_dir = str(_HOOKS_DIR)
    original = list(sys.path)
    try:
        sys.path[:] = [p for p in sys.path if p != hooks_dir]
        lib.ensure_hooks_dir_importable()
        assert sys.path.count(hooks_dir) == 1
        lib.ensure_hooks_dir_importable()
        assert sys.path.count(hooks_dir) == 1, "second call must not duplicate the entry"
    finally:
        sys.path[:] = original


# The files that DEFINE git matchers. `ask-destructive-git.py` defines none of
# its own any more: its matchers live in `_shell_read.py` (the ones the shell
# reading rewrites) and the `_destructive_git_*.py` rule modules (the rest), and
# it imports them.
_GIT_HOOK_FILES = [
    "warn-stray-scratch-artifact.py",
    "_shell_read.py",
    "_destructive_git_discards.py",
    "_destructive_git_branch_stash.py",
    "_destructive_git_history.py",
    "block-dishonest-commit.py",
    "ask-staged-debug-tag.py",
    "warn-lossy-merge-resolution.py",
]

# A matcher table that strips nothing itself, mapped to the file that strips
# every text before the table's matchers read it. `ask-destructive-git.py`'s
# `_scan` hands its checks only `_shell_read._stripped` text, part by part.
_STRIPPED_BY = {
    "_destructive_git_discards.py": "ask-destructive-git.py",
    "_destructive_git_branch_stash.py": "ask-destructive-git.py",
    "_destructive_git_history.py": "ask-destructive-git.py",
}

# Every file that imports `_dispatch_lib` or `_shell_text` (or a sibling that
# does) at module level, and so must put the hooks dir on `sys.path` first.
_BOOTSTRAPPED_FILES = _GIT_HOOK_FILES + [
    "ask-destructive-git.py",
    "_destructive_git_probes.py",
    "_destructive_git_common.py",
    "_destructive_git_push.py",
    "_destructive_git_merges.py",
]


@pytest.mark.parametrize("filename", _GIT_HOOK_FILES)
def test_git_hooks_import_the_shared_pattern_instead_of_re_inlining_it(filename):
    # The whole point of consolidating GIT_GLOBAL_OPTS was that a bug fixed in
    # one copy no longer has to be fixed in four. A behavioral test can't catch
    # someone pasting a CORRECT duplicate back in — which silently re-creates
    # the drift this consolidation removed — so assert the structure directly.
    # Since #526 the shared matcher is `GitInvocation`, which walks the same
    # grammar in linear time; a hook composing `GIT_GLOBAL_OPTS` into its own
    # regex brings back the quadratic (and exponential) search it replaced.
    source = (_HOOKS_DIR / filename).read_text(encoding="utf-8")
    assert "from _shell_text import GitInvocation" in source, (
        f"{filename} must import the shared matcher, not define its own"
    )
    assert not re.search(r"^from _shell_text import GIT_GLOBAL_OPTS", source, re.MULTILINE), (
        f"{filename} composes GIT_GLOBAL_OPTS into a regex again; use GitInvocation"
    )
    assert not re.search(r"^_G\s*=\s*r?['\"]\(\?:", source, re.MULTILINE), (
        f"{filename} appears to re-inline a local _G pattern literal"
    )


# --------------------------------------------------------------------------- #
# Deadline -- keeps a dispatcher inside the hooks.json handler timeout
# --------------------------------------------------------------------------- #


def test_deadline_with_a_spent_budget_reports_expired():
    assert lib.Deadline(budget_seconds=0.0).expired() is True


def test_deadline_with_budget_left_is_not_expired_and_reports_remaining():
    d = lib.Deadline(budget_seconds=30.0)
    assert d.expired() is False
    assert 0 < d.remaining() <= 30.0


def test_deadline_defaults_to_less_than_the_handler_timeout():
    # The default must leave headroom for interpreter startup before the first
    # hook and the dispatcher's own compose/print after the last — neither of
    # which the Deadline can observe. A default equal to the handler timeout
    # would guarantee an overshoot on a fully-spent budget.
    assert lib.Deadline().remaining() < lib.HANDLER_TIMEOUT_SECONDS


# --------------------------------------------------------------------------- #
# Output caps -- Claude Code truncates hook output past 10,000 chars, writing
# the payload to a file. For a warn hook that is a silent downgrade, so the
# dispatchers clamp deliberately and say that they did.
# --------------------------------------------------------------------------- #


def test_clamp_output_leaves_short_text_untouched():
    assert lib.clamp_output("short", 100) == "short"


def test_clamp_output_result_never_exceeds_the_limit():
    # The truncation notice is spent FROM the budget, not added on top of it —
    # otherwise clamping to the cap would itself breach the cap.
    out = lib.clamp_output("x" * 5000, 500)
    assert len(out) <= 500


def test_clamp_output_says_it_truncated():
    out = lib.clamp_output("x" * 5000, 500)
    assert "truncated" in out
    assert "5000" in out, "the notice should name the original size"


def test_compose_output_keeps_the_block_reason_whole():
    # The block reason arrives LAST, so a naive tail-truncation drops exactly
    # the part Claude has to act on. It is budgeted first instead.
    reason = "blocked: do not do that. (hook: some-hook.py)"
    out = lib.compose_output(["w" * 9000], must_keep=reason, limit=1000)
    assert out.endswith(reason)
    assert len(out) <= 1000
    assert "truncated" in out, "the sacrificed preamble should say it was cut"


def test_compose_output_drops_advisory_text_when_the_reason_fills_the_budget():
    reason = "b" * 400
    out = lib.compose_output(["advisory noise"], must_keep=reason, limit=400)
    assert "advisory noise" not in out
    assert len(out) <= 400


def test_fit_json_payload_measures_the_serialized_envelope_not_the_inner_text():
    """The whole reason this exists instead of a bare `clamp_output` call.

    Both dispatchers print JSON, so the cap applies to the SERIALIZED payload —
    envelope keys plus escaping — and clamping only the inner string left the
    printed total over the cap in both of them. The function ran on every
    non-trivial dispatcher call, and the `test_dispatch_*.py` files assert on the JSON they
    print — but nothing measured the SERIALIZED size, so a rewrite that
    pre-clamped `text` and skipped the re-measure loop passed the suite while
    re-opening that.

    Quote characters are the honest expansion to test with: each escapes to two
    chars, so `clamp_output(text, limit)` alone leaves `text` comfortably under
    the limit while the JSON around it is over — the exact shape of the bug.
    """
    limit = 2000
    text = '"' * 1200

    naive = lib.clamp_output(text, limit)
    assert len(naive) <= limit, "the pre-clamp does bound the STRING..."
    assert len(json.dumps({"additionalContext": naive})) > limit, (
        "...and the payload around it is still over the cap, which is why "
        "clamping the inner string is not enough"
    )

    out = lib.fit_json_payload(lambda t: {"additionalContext": t}, text, limit=limit)
    assert len(out) <= limit, (
        "the size is measured on the JSON, not on the string that goes into it"
    )
    assert json.loads(out)["additionalContext"], (
        "and it must still carry text — emptying the payload is not a fit"
    )


@pytest.mark.parametrize(
    "char,name",
    [
        ("a", "ascii (1:1)"),
        ('"', "quote (2:1)"),
        ("—", "em dash (6:1)"),
        ("日", "CJK (6:1)"),
        ("\U0001F600", "emoji (12:1, surrogate pair)"),
    ],
)
def test_fit_json_payload_keeps_text_at_every_expansion_factor(char, name):
    """The size guarantee held at one sampled ratio; the CONTENT guarantee did
    not, and the previous test's `'"' * 1200` fixture sat at the one ratio where
    it happened to survive.

    `json.dumps` defaults to `ensure_ascii=True`, so a non-ASCII character costs
    six serialized chars and an astral one costs twelve. The old subtractive
    re-clamp took `len(text) - overflow` with the two operands in DIFFERENT
    UNITS, over-correcting by the whole expansion factor. Measured before the
    fix, at limit=10,000 over a 20,000-char message:

        ascii 9968 | 1% em-dash 8975 | 10% em-dash 0 | CJK 0 | quotes 0

    A zero there is a hook that ran, produced output, and delivered an empty
    string — and `clamp_output`'s `keep == 0` branch drops its own truncation
    notice, so nothing said so. This repo's house style alone (em dashes, `…`,
    `→`) reaches that regime.
    """
    limit = 10_000
    text = char * 20_000
    out = lib.fit_json_payload(lambda t: {"additionalContext": t}, text, limit=limit)

    assert len(out) <= limit, f"{name}: the size guarantee is absolute"
    kept = json.loads(out)["additionalContext"]
    assert kept, f"{name}: silently delivering nothing is the failure being fixed"

    # The floor is on the SERIALIZED payload, not on the character count. A
    # 12:1 astral character legitimately yields ~830 characters of text in a
    # 10,000-char budget, so a flat character floor would demand the impossible
    # at high ratios and prove nothing at low ones. What must hold at EVERY
    # ratio is that the budget is actually spent — an over-correcting re-clamp
    # shows up here as a payload far below the cap it was allowed to fill.
    assert len(out) >= limit * 0.5, (
        f"{name}: used only {len(out)} of a {limit}-char budget; the re-clamp "
        "is over-correcting again, which is how this reached zero before"
    )


@pytest.mark.parametrize("char,name", [("a", "ascii"), ("—", "em dash")])
def test_fit_json_payload_budgets_around_a_fixed_component(char, name):
    """The real dispatcher shape: `build` closes over a `reason` that does NOT
    shrink, so the room left for `text` is `limit` minus that fixed part.

    This is the case that separates a correct expansion ratio from a
    tautological one. Dividing the whole payload by the text it contains cancels
    to `len(out)/len(text)`, which makes `fixed` zero — the arithmetic then
    hands `text` the entire budget and the fixed part pushes the total over.
    Measured with a 5,000-char reason: 10,266 characters against a 10,000 cap
    for ascii, 10,190 for em dashes, versus exactly 10,000 and 9,183 when the
    fixed part is subtracted.

    A test with no fixed component cannot see this — both forms agree there,
    which is why the first version of these tests missed it.
    """
    limit = 10_000
    reason = "R" * 5_000

    def build(t):
        nested = {"hookEventName": "PreToolUse", "permissionDecisionReason": reason}
        if t:
            nested["additionalContext"] = t
        return {"hookSpecificOutput": nested}

    out = lib.fit_json_payload(build, char * 20_000, limit=limit)

    assert len(out) <= limit, (
        f"{name}: {len(out)} chars against a {limit} cap — the fixed component "
        "is not being subtracted before the text is sized"
    )
    kept = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert kept, f"{name}: room remained for text and none was delivered"
    assert json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] == reason, (
        "the fixed component must survive intact — it is the part that cannot "
        "be shrunk, not the part to sacrifice"
    )


def test_fit_json_payload_says_so_when_the_overflow_is_not_the_hook_text(capsys):
    """It can only shrink `text`. Both dispatchers close over `reason`, which
    `compose_output` caps at exactly `limit` — so the envelope always pushes the
    payload over and no choice of `text` fits.

    Measured: a 9,990-char reason prints 10,077 characters. Claude Code then
    writes the payload to a file and shows a preview, downgrading an `ask` on
    the one channel that cannot be ignored. This cannot be fixed here (the
    caller owns the fixed part), so the requirement is that it is ANNOUNCED
    rather than returned quietly.
    """
    reason = "R" * 9_990

    def build(t):
        nested = {"hookEventName": "PreToolUse", "permissionDecisionReason": reason}
        if t:
            nested["additionalContext"] = t
        return {"hookSpecificOutput": nested}

    capsys.readouterr()
    out = lib.fit_json_payload(build, "advisory text " * 20, limit=10_000)

    assert len(out) > 10_000, "this fixture exists to reach the unfittable case"
    err = capsys.readouterr().err
    assert str(len(out)) in err, "the diagnostic should name the actual size"
    assert "cannot be shrunk further" in err


def _ask_build(reason: str) -> dict:
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason,
    }}


@pytest.mark.parametrize("char", ["R", "—", '"'], ids=["ascii", "em-dash", "quote"])
def test_fit_ask_reason_fits_the_envelope_and_keeps_the_head(char):
    """`compose_output` capped the reason at the whole limit, so the envelope always
    pushed the printed payload over it. The fitted reason leaves room for the
    envelope, keeps the asks listed first, and says once how long the whole was."""
    asks = ["the dispatcher's own ask", char * 12_000]
    reason = lib.fit_ask_reason(asks, _ask_build, limit=10_000)
    assert len(json.dumps(_ask_build(reason))) <= 10_000
    assert reason.startswith("the dispatcher's own ask\n")
    whole = len("\n".join(asks))
    assert reason.count("characters of hook output exceeded") == 1
    assert f"{whole} characters" in reason, "the notice names the real length, not a clamped one"
    assert len(json.dumps(_ask_build(reason))) >= 5_000, "the budget is spent, not thrown away"


def test_fit_ask_reason_leaves_a_short_reason_alone():
    assert lib.fit_ask_reason(["a", "b"], _ask_build) == "a\nb"


def test_fit_ask_reason_is_never_empty():
    """Even when the envelope alone leaves no room, the ask keeps a reason, so a
    caller testing the reason's truth cannot read the ask as an allow."""
    assert lib.fit_ask_reason(["x" * 500], _ask_build, limit=10) == lib._FALLBACK_ASK_REASON
    assert lib.fit_ask_reason([], _ask_build) == lib._FALLBACK_ASK_REASON


def test_fit_json_payload_says_the_text_was_dropped_rather_than_show_a_fragment():
    """When a fixed part leaves no room for the text with its truncation notice,
    the note replaces it: a bare piece of the text tells the reader nothing."""
    note = "[dispatch] context dropped."
    limit = 2_000
    reason = "R" * (limit - 120)

    def build(t):
        nested = {"permissionDecisionReason": reason}
        if t:
            nested["additionalContext"] = t
        return nested

    out = lib.fit_json_payload(build, "c" * 5_000, limit=limit, dropped_note=note)
    assert len(out) <= limit
    assert json.loads(out)["additionalContext"] == note


def test_fit_json_payload_keeps_a_noticed_truncation_over_the_note():
    """Non-vacuity partner: with room for a piece and its notice, the piece stays."""
    out = lib.fit_json_payload(lambda t: {"additionalContext": t}, "c" * 5_000,
                               limit=2_000, dropped_note="[dispatch] context dropped.")
    kept = json.loads(out)["additionalContext"]
    assert kept.startswith("ccc") and kept.endswith(lib._TRUNCATION_END)


def test_fit_json_payload_stays_silent_when_it_does_fit(capsys):
    """Non-vacuity partner: a diagnostic on every ordinary payload is noise that
    trains the reader to ignore the one that matters."""
    capsys.readouterr()
    lib.fit_json_payload(lambda t: {"additionalContext": t}, "short", limit=10_000)
    assert capsys.readouterr().err == ""


def test_fit_json_payload_leaves_a_payload_that_already_fits_alone():
    """Non-vacuity partner: a function that clamped unconditionally would pass
    the test above and silently truncate every ordinary hook message."""
    out = lib.fit_json_payload(lambda t: {"additionalContext": t}, "short", limit=500)
    assert json.loads(out) == {"additionalContext": "short"}


def test_every_environment_escape_hatch_is_neutralised_by_conftest():
    """`conftest.py` clears the guard-disabling env vars for the whole scope, so
    a "must stay silent" assertion cannot pass vacuously. That list is written
    by hand, and nothing about a clean local environment reveals it is wrong —
    mutating an entry to a bogus name left the whole scope green, because the
    variable is unset on this machine anyway. The list only matters on a machine
    where a hatch IS exported.

    So pin the list against its source instead: every `os.environ.get("ALLOW_…")`
    in `hooks/*.py` must be neutralised. That kills the rename AND catches the
    real future failure — a new guard shipping a new hatch nobody adds here.
    Measured with `ALLOW_DESTRUCTIVE_GIT=1` exported before the fixture existed:
    64 tests failed and the one non-vacuity guarantee passed vacuously.
    """
    # Loaded by PATH, not as `import conftest`. The dev tree is one pytest scope
    # holding five sibling `conftest.py` files, so a bare `import conftest`
    # resolves to whichever one reached `sys.modules` first — which is not
    # necessarily this directory's, and the wrong one has no `_ESCAPE_HATCHES`.
    spec = importlib.util.spec_from_file_location(
        "_ut_hooks_conftest", Path(__file__).resolve().parent / "conftest.py"
    )
    conftest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest)

    hatches = set()
    for path in _HOOKS_DIR.glob("*.py"):
        src = path.read_text(encoding="utf-8")
        hatches |= set(re.findall(r'os\.environ\.get\(\s*"(ALLOW_[A-Z_]+)"', src))

    assert hatches, "found no escape hatches at all — the pattern has drifted"
    missing = hatches - set(conftest._ESCAPE_HATCHES)
    assert not missing, (
        f"these guard-disabling env vars are read in hooks/ but not cleared by "
        f"conftest.py, so every 'must stay silent' test in this scope passes "
        f"vacuously when one is exported: {sorted(missing)}"
    )
    stale = set(conftest._ESCAPE_HATCHES) - hatches
    assert not stale, (
        f"conftest.py clears env vars no hook reads any more: {sorted(stale)}"
    )


def test_hook_output_char_limit_is_the_documented_cap():
    """The constant is the one number the whole clamp layer is calibrated to,
    and every production caller takes it as a DEFAULT argument — so a change
    here re-tunes `clamp_output`, `compose_output` and `fit_json_payload`
    together.

    Not a change-detector: measured, `10_000 -> 300` breaks eight other tests,
    but `10_000 -> 12_000` is invisible to every one of them. A RAISED cap is
    precisely the silent downgrade the comment at the constant describes — the
    payload starts going to a file Claude may never open — so the only guard
    against a modest re-tune is naming the value here.

    10,000 is Claude Code's cap, not this plugin's choice; it is an external
    fact with no local source of truth, so re-derive it from current Claude Code
    docs before changing this line rather than treating the number as ours.
    """
    assert lib.HOOK_OUTPUT_CHAR_LIMIT == 10_000


def test_deadline_has_room_weighs_the_cost_rather_than_just_asking_if_time_is_up():
    """The REAL `Deadline.has_room`, which no test ever ASSERTED anything about.

    It did run — the `test_dispatch_*.py` files drive both dispatchers through `main()` as
    subprocesses, and each builds a real `Deadline` and calls `has_room` for
    every advisory hook. But the only `has_room` a reader could find in
    `hooks/tests/` was `_ExpiredDeadline`'s hardcoded `False`, and nothing
    anywhere pinned what the real one returns.

    Revert the body to `return not self.expired()` — the exact pre-fix bug it
    was written to replace — and the whole suite passes. This is the case that
    separates them: budget left, but less than the hook's worst case. The
    reverted version starts a hook it cannot finish and lets the handler
    timeout cut it off, taking every later hook with it.
    """
    fresh = lib.Deadline(budget_seconds=5.0)
    assert not fresh.expired(), "the discriminating case has budget remaining"
    assert not fresh.has_room(60.0), (
        "a hook whose worst case exceeds the remaining budget must be skipped, "
        "not started and cut off by the handler timeout"
    )
    assert fresh.has_room(1.0), "non-vacuity: a hook that does fit is admitted"


def test_deadline_has_room_refuses_even_a_zero_cost_hook_once_overspent():
    """Pins what the `>=` actually does, against a docstring that used to
    promise otherwise.

    A zero cost is the guard's own declaration, not proof it is free. Once
    `remaining()` is negative the handler is already late and the refusal is
    right; recorded so a reader trusting the old wording does not "restore"
    admission and re-open an overrun.
    """
    spent = lib.Deadline(budget_seconds=-1.0)
    assert spent.expired()
    assert not spent.has_room(0.0)


def test_compose_output_without_a_block_reason_still_caps():
    out = lib.compose_output(["w" * 9000], limit=800)
    assert len(out) <= 800


def test_compose_output_joins_sections_and_skips_empties():
    assert lib.compose_output(["a", "", "b"]) == "a\nb"


def test_compose_output_with_nothing_to_say_is_empty():
    # Callers gate their print on a truthy return, so this must not become a
    # bare newline — that would emit an empty warning block on every clean run.
    assert lib.compose_output([]) == ""


@pytest.mark.parametrize("filename", _BOOTSTRAPPED_FILES)
def test_git_hooks_bootstrap_their_own_sys_path_for_standalone_runs(filename):
    # These are loaded two ways — in-process by a dispatcher, and directly by
    # pytest — and hooks.json invokes a few of them standalone. In a standalone
    # run the `_shell_text` import resolves only because CPython sets
    # sys.path[0] to the script's dir, a property suppressed by
    # PYTHONSAFEPATH=1 / -I / -P; in the other two neither mechanism puts the
    # hooks dir first at all. Each hook therefore inserts its own dir explicitly,
    # so an ImportError can never silently disable a guard.
    source = (_HOOKS_DIR / filename).read_text(encoding="utf-8")
    assert "sys.path.insert(0, _HOOKS_DIR)" in source, (
        f"{filename} must bootstrap its own sys.path before importing its siblings"
    )


# --------------------------------------------------------------------------- #
# GIT_CMD -- the executable token
#
# Added after a consuming repo found that `\bgit\s+` cannot match `git.exe`
# (`\s` does not match `.`), so EVERY git guard in the plugin silently allowed
# the Windows extension spellings. Measured before the fix: `git push origin
# main` blocked, `git.exe push origin main` allowed. Reachable by ordinary use --
# PowerShell tab-completion emits `git.exe`.
#
# The whole class was invisible because no test anywhere varied the executable
# token; every case in this file and its siblings hardcoded a bare `git`.
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "exe",
    [
        "git", "git.exe", "git.cmd", "git.EXE", "git.Cmd",
        # The command NAME, not just the extension. These RUN on a
        # case-insensitive filesystem, so a guard that misses them is bypassed
        # by typing, not by evasion.
        "GIT", "GIT.EXE", "Git", "Git.Exe", "gIt.cMd",
    ],
)
def test_git_cmd_matches_every_runnable_spelling(exe):
    """Every spelling a case-insensitive shell will actually execute."""
    assert re.search(shell_text.GIT_CMD + r"\s", f"{exe} push origin main")


@pytest.mark.parametrize(
    "text",
    [
        "gitfoo push origin main",   # \b must not let a longer name through
        "mygit push origin main",
        "git.py push origin main",   # not an executable extension
        "digit push",
        "DIGIT push",                # the case-folded name must not relax \b
    ],
)
def test_git_cmd_does_not_over_match(text):
    """A guard that fires on `gitfoo` is worse than one that misses `git.exe`.

    `re.search`, NOT `re.match`, because every consumer of this constant uses
    `.search` — the guards scan a whole command line, not a string anchored at
    position 0. Under `re.match` the two cases that exist to prove the leading
    `\\b` (`mygit`, `digit`) passed VACUOUSLY: they are rejected by the anchor
    before `\\b` is ever consulted, so deleting `\\b` from GIT_CMD left this
    test green. Measured on a `\\b`-stripped pattern: `re.match` rejected all
    four, `re.search` matched `mygit push origin main` and `digit push`.
    """
    assert not re.search(shell_text.GIT_CMD + r"\s", text)


def test_git_cmd_over_blocks_only_where_the_subcommand_is_an_english_word():
    """The measured COST of case-folding the command name, pinned as a trade.

    A terminal uppercase `GIT` path segment followed by the matched subcommand
    now matches. That is only reachable where the subcommand is also an
    ordinary word, so it lands on `commit`, not on `push`. Pinned in both
    directions so a future reader sees the real shape of the trade rather than
    a claim that widening was free.
    """
    assert re.search(shell_text.GIT_CMD + r"\s+commit\b", "cd /srv/GIT commit")
    # `push` gains the SAME exposure — the earlier comment here claimed it did
    # not, and the assertion below could not have caught the error because its
    # subject contained no `push` at all: it passed for every possible value of
    # GIT_CMD, including `.*`. Measured against the real guard,
    # `ls /d/GIT push --force origin main` does fire. The trade is that an
    # over-blocking enforcing guard announces itself and is trivially worked
    # around, while the `GIT push` bypass it closes is silent and total.
    assert re.search(shell_text.GIT_CMD + r"\s+push\b", "ls /d/GIT push --force origin main")
    assert not re.search(shell_text.GIT_CMD + r"\s+push\b", "cd /srv/GIT && ls")


def test_every_git_guard_uses_the_shared_constant():
    """The point of the constant is that the fix lands once. A hook that
    re-anchors on a bare `\bgit` has opted out of it, which is how six copies
    drifted apart the first time.

    This is a LINT, and its limits are worth stating plainly rather than
    overselling it as a guarantee. It previously matched only the
    DOUBLE-QUOTED literal `r"\\bgit`, so re-introducing the identical bypassed
    regex with single quotes evaded it entirely and the whole suite stayed
    green with the bug live. Both quote styles are matched now, and the
    positive half — that the hook actually imports `GIT_CMD` — is asserted
    too, since a hook can equally opt out by spelling `re.compile("git...",
    re.I)` and never mentioning the literal at all.

    What it still cannot see: a hook that imports the constant and then
    composes it wrongly. Behavioural coverage for that lives in each hook's
    own test file, and `test_every_git_global_opts_consumer_strips_quoted_spans`
    below closes the one composition mistake that actually occurred.
    """
    reanchored, unimported = [], []
    for f in _HOOKS_DIR.glob("*.py"):
        # NOTE: this skip means the two dispatchers are never scanned. That is
        # deliberate (they route, they do not match git commands) but it is a
        # hole if one ever grows a matcher.
        if f.name.startswith(("_", "dispatch-")):
            continue
        src = f.read_text(encoding="utf-8")
        body = "\n".join(
            ln for ln in src.splitlines() if not ln.lstrip().startswith("#")
        )
        if re.search(r"""r['"]\\bgit""", body):
            reanchored.append(f.name)
        elif f.name in _GIT_HOOK_FILES and not re.search(r"\b(?:GIT_CMD|GitInvocation)\b", body):
            unimported.append(f.name)
    assert not reanchored, (
        f"re-anchor on the bare pattern instead of GIT_CMD: {reanchored}"
    )
    assert not unimported, (
        f"a git guard that never references GIT_CMD has opted out silently: {unimported}"
    )


@pytest.mark.parametrize("filename", _GIT_HOOK_FILES)
def test_every_git_global_opts_consumer_strips_quoted_spans(filename):
    """`GIT_GLOBAL_OPTS`' precondition, which lived in prose only.

    Its value-consuming alternatives use `\\S+`, which cannot span an
    un-stripped internal space, so a command MUST pass through
    `strip_quoted_spans` before matching. The docstring says so and every
    consumer in `_GIT_HOOK_FILES` honours it; nothing checked that they do.

    Not hypothetical: a consuming repo added a further consumer that imported
    both `GIT_CMD` and `GIT_GLOBAL_OPTS` and skipped the pre-pass, in an
    ENFORCING hook. `git -C "/path with space" commit` then simply did not
    match — a guard that matches nothing allows everything — and it survived a
    full green suite, because the import test above sees exactly the right
    imports. Measured there: `old=False, new=False, new+strip=True`.

    Textual, and deliberately so: importing the helper is not proof of calling
    it before the match. A stricter AST version could assert the call wraps the
    match argument. This closes the failure that actually occurred — adopting
    the constant and never reaching for the helper at all — and puts the
    precondition in front of whoever adds the next consumer.

    Asserting the IMPORT of the genuine symbol rather than a bare substring,
    which a mutation caught: aliasing a different function to the same local
    name (`import fit_json_payload as _strip_quoted_spans`) leaves the string
    `strip_quoted_spans` in the file at the call site, so a substring check
    stayed green while the pre-pass was gone. Every consumer imports it from
    `_shell_text` by its real name, so the import form is the stable thing to
    pin. (`_GIT_HOOK_FILES` is the single place that list is maintained — by
    hand, so it is not self-updating either. Name the files there rather than
    restating a count in prose; a count was already wrong once.)
    """
    source = (_HOOKS_DIR / filename).read_text(encoding="utf-8")
    if "GitInvocation" not in source and "GIT_GLOBAL_OPTS" not in source:
        pytest.skip(f"{filename} does not match git global options")
    if filename in _STRIPPED_BY:
        # A table: the scanner that feeds it must strip, through the shell
        # reading's cached `_stripped`, which must call the real helper.
        scanner = (_HOOKS_DIR / _STRIPPED_BY[filename]).read_text(encoding="utf-8")
        assert re.search(r"^    _stripped,$", scanner, re.MULTILINE) and "_stripped(" in scanner, (
            f"{_STRIPPED_BY[filename]} no longer strips the text {filename}'s matchers read"
        )
        filename, source = "_shell_read.py", (_HOOKS_DIR / "_shell_read.py").read_text(encoding="utf-8")
    assert re.search(
        r"^from _shell_text import [^\n]*\bstrip_quoted_spans\b", source, re.MULTILINE
    ), (
        f"{filename} consumes GIT_GLOBAL_OPTS but does not import "
        "strip_quoted_spans from _shell_text; its `\\S+` alternatives cannot "
        "match a quoted global-option value, so every "
        "`git -C \"/path with space\" ...` silently bypasses this guard"
    )
    assert "strip_quoted_spans(" in source, (
        f"{filename} imports strip_quoted_spans but never calls it"
    )


# --------------------------------------------------------------------------- #
# CLA_HOOK_T0 -- the measured time before main(), stamped by probe-python.sh
# --------------------------------------------------------------------------- #


def test_deadline_measures_from_a_fresh_stamp(monkeypatch):
    """A stamp 2s old leaves 15 - 2 - 1 = 12s; one 0.5s old leaves 13.5s, more
    than the fixed 12s guess, which is the budget this frees on a quiet machine."""
    import time as _time

    monkeypatch.setenv(lib.HOOK_T0_ENV, f"{_time.time() - 2.0:.6f}")
    d = lib.Deadline()
    assert d.measured is True
    expected = lib.HANDLER_TIMEOUT_SECONDS - 2.0 - lib._POST_HOOK_RESERVE_SECONDS
    assert expected - 0.5 < d.remaining() <= expected + 0.01
    monkeypatch.setenv(lib.HOOK_T0_ENV, f"{_time.time() - 0.5:.6f}")
    assert lib.Deadline().remaining() > lib.HANDLER_TIMEOUT_SECONDS - lib._BUDGET_RESERVE_SECONDS


def test_deadline_reads_a_locale_comma_and_whole_seconds(monkeypatch):
    """bash prints `$EPOCHREALTIME` with the locale's decimal point."""
    import time as _time

    monkeypatch.setenv(lib.HOOK_T0_ENV, f"{_time.time() - 3.0:.6f}".replace(".", ","))
    assert lib.Deadline().measured is True
    monkeypatch.setenv(lib.HOOK_T0_ENV, str(int(_time.time()) - 3))
    d = lib.Deadline()
    assert d.measured is True
    assert d.remaining() < lib.HANDLER_TIMEOUT_SECONDS - 3.0


@pytest.mark.parametrize("label", ["unset", "empty", "garbage", "bsd-date", "future", "stale", "negative"])
def test_deadline_falls_back_to_the_fixed_reserve_without_a_usable_stamp(label, monkeypatch):
    import time as _time

    now = _time.time()
    values = {
        "empty": "",
        "garbage": "soon",
        "bsd-date": f"{int(now)}.N",
        "future": f"{now + 5.0:.6f}",
        "stale": f"{now - lib.HANDLER_TIMEOUT_SECONDS:.6f}",
        "negative": f"-{now:.6f}",
    }
    if label == "unset":
        monkeypatch.delenv(lib.HOOK_T0_ENV, raising=False)
    else:
        monkeypatch.setenv(lib.HOOK_T0_ENV, values[label])
    d = lib.Deadline()
    assert d.measured is False
    fallback = lib.HANDLER_TIMEOUT_SECONDS - lib._BUDGET_RESERVE_SECONDS
    assert fallback - 0.5 < d.remaining() <= fallback


def test_a_stamp_just_inside_the_tolerances_is_used(monkeypatch):
    """Both bounds are inclusive the right way: 0.5s ahead (clock jitter) is
    read as zero elapsed, and 14s old is still this call's."""
    import time as _time

    monkeypatch.setenv(lib.HOOK_T0_ENV, f"{_time.time() + 0.5:.6f}")
    d = lib.Deadline()
    assert d.measured is True
    full = lib.HANDLER_TIMEOUT_SECONDS - lib._POST_HOOK_RESERVE_SECONDS
    assert full - 0.5 < d.remaining() <= full
    monkeypatch.setenv(lib.HOOK_T0_ENV, f"{_time.time() - 14.0:.6f}")
    assert lib.Deadline().measured is True


def test_an_explicit_budget_ignores_the_stamp(monkeypatch):
    import time as _time

    monkeypatch.setenv(lib.HOOK_T0_ENV, f"{_time.time() - 10.0:.6f}")
    d = lib.Deadline(budget_seconds=30.0)
    assert d.measured is False and d.remaining() > 29.0


# --------------------------------------------------------------------------- #
# extract_ask -- one definition for both dispatchers
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_both_dispatchers_use_the_shared_loop(dispatcher):
    """One loop, so the two dispatchers cannot drift apart again in how they
    read a guard's output."""
    source = (_LIB_PATH.parent / dispatcher).read_text(encoding="utf-8")
    assert "run_dispatch(" in source
    for own_copy in ("def _extract_ask", "def _extract_context", "Deadline(", "compose_output("):
        assert own_copy not in source, f"{dispatcher} carries its own {own_copy!r} again"


# --------------------------------------------------------------------------- #
# Guard declarations
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "values, problem",
    [
        ({}, "HOOK_CLASS is missing"),
        ({"HOOK_CLASS": "advisory", "HOOK_WORST_CASE_SECONDS": 0.0}, "HOOK_CLASS is 'advisory'"),
        ({"HOOK_CLASS": "warn"}, "HOOK_WORST_CASE_SECONDS is missing"),
        ({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": True}, "HOOK_WORST_CASE_SECONDS is True"),
        ({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": "4"}, "HOOK_WORST_CASE_SECONDS is '4'"),
        ({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": -1.0}, "HOOK_WORST_CASE_SECONDS is -1.0"),
        ({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": float("nan")}, "HOOK_WORST_CASE_SECONDS is nan"),
        ({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": 16.0}, "HOOK_WORST_CASE_SECONDS is 16.0"),
        ({"HOOK_CLASS": "ask", "HOOK_WORST_CASE_SECONDS": 0.0, "HOOK_BEST_EFFORT": 1}, "HOOK_BEST_EFFORT is 1"),
        ({"HOOK_CLASS": "block", "HOOK_WORST_CASE_SECONDS": 0.0, "HOOK_BEST_EFFORT": True},
         "HOOK_BEST_EFFORT is set on a guard whose HOOK_CLASS is not 'ask'"),
        ({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": 0.0, "HOOK_READS_COMMAND_ONLY": "yes"},
         "HOOK_READS_COMMAND_ONLY is 'yes'"),
    ],
)
def test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once(values, problem):
    declaration, problems = lib.read_declaration(values)
    assert any(p.startswith(problem) for p in problems), problems
    assert declaration == lib.UNDECLARED
    assert not declaration.skippable and declaration.reads_command_only


def test_a_sane_declaration_is_read_as_declared():
    declaration, problems = lib.read_declaration(
        {"HOOK_CLASS": "ask", "HOOK_WORST_CASE_SECONDS": 4, "HOOK_BEST_EFFORT": True}
    )
    assert problems == []
    assert declaration == lib.HookDeclaration("ask", 4.0, True, False)
    assert declaration.skippable
    assert lib.read_declaration({"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": 15.0})[0].skippable
    assert not lib.read_declaration({"HOOK_CLASS": "ask", "HOOK_WORST_CASE_SECONDS": 0})[0].skippable


def test_the_source_reader_keeps_the_declarations_above_a_syntax_error(tmp_path):
    """A guard that fails to load is classed from its source, so a typo further
    down must not cost it its class."""
    path = tmp_path / "warn-x.py"
    path.write_text(
        '"""HOOK_CLASS = "block" in a docstring does not count."""\n'
        'HOOK_CLASS = "warn"  # a comment\n'
        "HOOK_WORST_CASE_SECONDS = (\n    4.0\n)\n"
        "def f():\n    HOOK_BEST_EFFORT = True\n"
        "this is ) not ( valid python\n",
        encoding="utf-8",
    )
    assert lib.declaration_from_source(path) == {"HOOK_CLASS": "warn", "HOOK_WORST_CASE_SECONDS": 4.0}


def test_the_source_reader_takes_the_last_assignment_as_the_module_would(tmp_path):
    """A later literal replaces an earlier one; a later non-literal unsets the
    name, since its value cannot be read without running the file."""
    path = tmp_path / "warn-x.py"
    path.write_text(
        'HOOK_CLASS = "block"\nHOOK_CLASS = "warn"\n'
        "HOOK_WORST_CASE_SECONDS = 1.0\nHOOK_WORST_CASE_SECONDS = 2.0 * x\n",
        encoding="utf-8",
    )
    assert lib.declaration_from_source(path) == {"HOOK_CLASS": "warn"}


def test_the_source_reader_of_a_missing_or_unreadable_file_is_empty(tmp_path):
    assert lib.declaration_from_source(tmp_path / "absent.py") == {}
    (tmp_path / "junk.py").write_text('HOOK_CLASS = "warn" + x\n"""unterminated', encoding="utf-8")
    assert lib.declaration_from_source(tmp_path / "junk.py") == {}


def test_a_guard_that_fails_to_load_is_classed_from_its_source(tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "_HOOKS_DIR", tmp_path)
    import sys

    monkeypatch.setattr(sys, "path", list(sys.path))  # loading puts the dir on it
    (tmp_path / "warn-x.py").write_text(
        'HOOK_CLASS = "warn"\nHOOK_WORST_CASE_SECONDS = 4.0\nthis is ) not ( valid\n', encoding="utf-8"
    )
    (tmp_path / "block-x.py").write_text("this is ) not ( valid\n", encoding="utf-8")
    warn = lib.load_declared_hook("warn-x.py")
    assert warn.module is None and warn.load_error.errored
    assert "failed to load warn-x.py" in warn.load_error.stderr
    assert warn.declaration == lib.HookDeclaration("warn", 4.0)
    assert lib.load_declared_hook("block-x.py").declaration == lib.UNDECLARED


def test_extract_ask_reads_only_an_ask():
    ask = json.dumps({"hookSpecificOutput": {"permissionDecision": "ask", "permissionDecisionReason": "why"}})
    assert lib.extract_ask(ask) == "why"
    assert lib.extract_ask("  " + ask + "\n") == "why"
    assert lib.extract_ask(json.dumps({"hookSpecificOutput": {"permissionDecision": "ask"}})) == (
        "A guard requested confirmation."
    )
    for other in ("", "x", "[]", '{"hookSpecificOutput": 1}',
                  json.dumps({"hookSpecificOutput": {"permissionDecision": "deny"}})):
        assert lib.extract_ask(other) is None, other


def test_extract_ask_keeps_an_ask_beside_other_output():
    """A second object or trailing text after a guard's ask used to drop it,
    which turned the ask into an allow."""
    ask = json.dumps({"hookSpecificOutput": {"permissionDecision": "ask", "permissionDecisionReason": "why"}})
    other = json.dumps({"hookSpecificOutput": {"additionalContext": "note"}})
    assert lib.extract_ask(ask + "\n" + other) == "why"
    assert lib.extract_ask(other + "\n" + ask) == "why"
    assert lib.extract_ask(ask + "\ntrailing text") == "why"
    assert lib.extract_ask("[]" + ask) == "why"
    assert lib.extract_ask("text first " + ask) is None


def test_extract_context_reads_only_a_context_object():
    assert lib.extract_context(json.dumps({"hookSpecificOutput": {"additionalContext": "note"}})) == "note"
    for other in ("", "x", "[]", '"a string"', "3", '{"hookSpecificOutput": "note"}',
                  '{"hookSpecificOutput": ["note"]}', '{"hookSpecificOutput": {"additionalContext": ""}}'):
        assert lib.extract_context(other) is None, other
