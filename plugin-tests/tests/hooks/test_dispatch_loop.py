"""Tests for the loop both dispatchers share (`_dispatch_lib.run_dispatch`) and the guard declarations it reads. One of the files split from `test_dispatch.py`; helpers are in `dispatch_harness.py`."""

from __future__ import annotations
from dispatch_harness import _ExpiredDeadline, _dispatch_inprocess, _fake_runs, _hooks_copy, _load_dispatcher, _patch_deadline, _patch_loop, _run_copy  # noqa: F401
import contextlib
import io
import json
import sys
from pathlib import Path
import pytest


# --------------------------------------------------------------------------- #
# One loop for both dispatchers (`_dispatch_lib.run_dispatch`), and what each
# guard declares about itself
# --------------------------------------------------------------------------- #


def _drop_declarations(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    kept = [line for line in text.splitlines(keepends=True) if not line.startswith("HOOK_")]
    assert len(kept) < len(text.splitlines()), f"{path.name} declared nothing to drop"
    path.write_text("".join(kept), encoding="utf-8")


@pytest.mark.parametrize("command, asks", [("bash -c 'ls'", True), ("ls", False)])
def test_an_undeclared_guard_runs_as_enforcing_and_says_so(tmp_path, command, asks):
    """A guard with no declaration is never skipped and never multiplied across
    wrapper parts, and the agent is told which guard is undeclared. The call asks
    only when there were wrapped parts it did not check."""
    hooks_dir = _hooks_copy(tmp_path)
    _drop_declarations(hooks_dir / "warn-heredoc-escape-mangling.py")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": command}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert "warn-heredoc-escape-mangling.py does not declare itself correctly" in nested["additionalContext"]
    assert "HOOK_CLASS is missing" in nested["additionalContext"]
    if asks:
        reason = nested["permissionDecisionReason"]
        assert "warn-heredoc-escape-mangling.py" in reason and "not on each wrapped part" in reason
    else:
        assert "permissionDecision" not in nested


def test_an_undeclared_guard_that_fails_to_load_asks(tmp_path):
    """Nothing to read its class from, so it is enforcing, and its failure asks."""
    hooks_dir = _hooks_copy(tmp_path)
    (hooks_dir / "warn-heredoc-escape-mangling.py").write_text("this is ) not ( valid\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "warn-heredoc-escape-mangling.py" in nested["permissionDecisionReason"]


# requirement: guard-hooks / A guard that could not run asks first
@pytest.mark.parametrize(
    "dispatcher, guard, payload",
    [
        ("dispatch-bash-pretooluse.py", "block-unsafe-recursive-delete.py", {"tool_input": {"command": "ls"}}),
        ("dispatch-edit-write-pretooluse.py", "block-worktree-path-escape.py",
         {"tool_input": {"file_path": "notes.md", "content": "x\n"}}),
    ],
)
def test_a_blocking_guard_that_fails_to_load_asks_naming_it(tmp_path, dispatcher, guard, payload):
    """End to end, from a real broken file: its declarations stay readable, so it
    is classed as the enforcing guard it is."""
    hooks_dir = _hooks_copy(tmp_path)
    source = (hooks_dir / guard).read_text(encoding="utf-8")
    (hooks_dir / guard).write_text(source + "\nthis is ) not ( valid python\n", encoding="utf-8")
    r = _run_copy(hooks_dir, dispatcher, {**payload, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "ENFORCING guard could not run" in nested["permissionDecisionReason"]
    assert guard in nested["permissionDecisionReason"]


# requirement: guard-hooks / A guard that could not run asks first
def test_a_best_effort_guard_that_fails_to_load_does_not_ask(tmp_path):
    hooks_dir = _hooks_copy(tmp_path)
    source = (hooks_dir / "ask-broad-git-add.py").read_text(encoding="utf-8")
    (hooks_dir / "ask-broad-git-add.py").write_text(source + "\nthis is ) not ( valid\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert "permissionDecision" not in nested
    assert "failed to load ask-broad-git-add.py" in nested["additionalContext"]


# requirement: guard-hooks / A warning guard that could not run is reported
def test_a_warning_guard_that_fails_to_load_is_reported_on_a_file_edit(tmp_path):
    hooks_dir = _hooks_copy(tmp_path)
    source = (hooks_dir / "warn-comment-dates.py").read_text(encoding="utf-8")
    (hooks_dir / "warn-comment-dates.py").write_text(source + "\nthis is ) not ( valid\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-edit-write-pretooluse.py",
                  {"tool_input": {"file_path": "notes.md", "content": "x\n"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert "permissionDecision" not in nested
    assert "failed to load warn-comment-dates.py" in nested["additionalContext"]


def _context_json(text: str) -> str:
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}})


# requirement: guard-hooks / Every guard warning reaches the agent
def test_a_bash_guards_stdout_warning_reaches_the_agent(monkeypatch):
    """The Bash dispatcher used to read only a guard's stderr and its ask; a
    warning a guard printed as `additionalContext` was dropped there."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")

    def fake(filename, stdin_text):
        if filename == "warn-stacked-pr-merge.py":
            return lib.HookResult(0, _context_json("planted stdout warning"), "")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, nested = _dispatch_inprocess(mod, monkeypatch, "ls")
    assert rc == 0
    assert "planted stdout warning" in nested["additionalContext"]


def _edit_block_after(monkeypatch, mod, fake, deadline=None) -> tuple[int, str]:
    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    if deadline is not None:
        _patch_deadline(monkeypatch, mod, deadline)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"file_path": "x.md"}})))
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(err):
        rc = mod.main()
    assert out.getvalue() == "", "a blocked call prints no JSON"
    return rc, err.getvalue()


# requirement: guard-hooks / A block carries the earlier warnings and skips
@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_block_carries_the_earlier_warnings(monkeypatch, dispatcher):
    """An earlier guard's warning, from either channel, rides ahead of the
    block's reason; the reason itself is kept whole."""
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _context_json("planted context"), "planted warning\n")
        if filename == last:
            return lib.HookResult(2, "", "planted block\n")
        return lib.HookResult(0, "", "")

    rc, err = _edit_block_after(monkeypatch, mod, fake)
    assert rc == 2
    assert err.index("planted warning") < err.index("planted context") < err.index("planted block")
    assert "[non-blocking warning from an earlier hook this same call]\nplanted context" in err


# requirement: guard-hooks / A block carries the earlier warnings and skips
def test_a_block_names_the_guard_skipped_for_time(monkeypatch):
    """On Edit/Write the blocking guard runs last, after the date warning the
    budget may have skipped; the block's message says it was skipped."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")

    def fake(filename, stdin_text):
        if filename == "block-worktree-path-escape.py":
            return lib.HookResult(2, "", "planted block\n")
        return lib.HookResult(0, "", "")

    rc, err = _edit_block_after(monkeypatch, mod, fake, deadline=_ExpiredDeadline)
    assert rc == 2
    skip = err.index("so they were skipped: warn-comment-dates.py")
    assert skip < err.index("planted block")
    assert "advisory or best-effort" not in err, "no best-effort guard was skipped"


def test_the_skip_notice_says_best_effort_only_when_one_was_skipped(monkeypatch, capsys):
    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    _patch_deadline(monkeypatch, mod, _ExpiredDeadline)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": "ls"}})))
    assert mod.main() == 0
    err = capsys.readouterr().err
    assert "these advisory or best-effort hooks, so they were skipped: ask-broad-git-add.py" in err
    assert "only warnings and best-effort checks were lost" in err


def test_main_sets_guard_not_run_from_the_loop(monkeypatch):
    """The Copilot adapter reads the flag after `main()`; it follows the loop's
    second return value and is reset on the next call."""
    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    monkeypatch.setattr(mod, "run_dispatch", lambda *a, **k: (0, True))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert mod.main() == 0 and mod.GUARD_NOT_RUN is True
    monkeypatch.setattr(mod, "run_dispatch", lambda *a, **k: (2, False))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert mod.main() == 2 and mod.GUARD_NOT_RUN is False


def _main_output(monkeypatch, mod, tool_input: dict) -> tuple[int, str, str]:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": tool_input})))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main()
    return rc, out.getvalue(), err.getvalue()


def _ask_json(reason: str) -> str:
    return json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason,
    }})


# requirement: guard-hooks / A guard that could not run asks first
def test_a_misdeclared_blocking_guard_runs_once_asks_and_raises_the_flag(monkeypatch):
    """A blocking guard that loads but declares itself wrongly runs on the
    command only, so a wrapped body goes unchecked by it: the call asks, and the
    Copilot adapter's flag goes up."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    guard = "block-unsafe-recursive-delete.py"
    real_load = lib.load_declared_hook
    runs: list[int] = []

    def load(filename):
        hook = real_load(filename)
        if filename == guard:
            return hook._replace(declaration=lib.UNDECLARED, problems=["HOOK_CLASS is missing"])
        return hook

    real_each = lib.run_loaded_hook_each

    def each(hook, texts):
        if hook.filename == guard:
            runs.append(len(texts))
        return real_each(hook, texts)

    _patch_loop(monkeypatch, mod, "load_declared_hook", load)
    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", each)
    _patch_deadline(monkeypatch, mod, _ExpiredDeadline)
    rc, out, _ = _main_output(monkeypatch, mod, {"command": "bash -c 'ls'"})
    assert rc == 0
    assert runs == [1], "never skipped for time, and run on the command only"
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert guard in nested["permissionDecisionReason"]
    assert "not on each wrapped part" in nested["permissionDecisionReason"]
    assert mod.GUARD_NOT_RUN is True


def _misdeclare(monkeypatch, mod, guard: str) -> list[str]:
    """Make `guard` load as misdeclared; return the list the firing log writes to."""
    import _dispatch_lib as lib

    real_load = lib.load_declared_hook

    def load(filename):
        hook = real_load(filename)
        if filename == guard:
            return hook._replace(declaration=lib.UNDECLARED, problems=["HOOK_CLASS is missing"])
        return hook

    logged: list[str] = []
    _patch_loop(monkeypatch, mod, "load_declared_hook", load)
    _patch_loop(monkeypatch, mod, "log_firing", logged.append)
    return logged


@pytest.mark.parametrize("dispatcher, tool_input", [
    ("dispatch-bash-pretooluse.py", {"command": "ls"}),
    ("dispatch-edit-write-pretooluse.py", {"file_path": "x.md", "content": "x\n"}),
])
def test_a_misdeclared_guard_with_no_wrapped_parts_only_says_so(monkeypatch, dispatcher, tool_input):
    """It ran on all there was, so the call does not ask, the flag stays down
    (Copilot does not deny it), and the dispatcher logs no ask of its own."""
    mod = _load_dispatcher(dispatcher)
    logged = _misdeclare(monkeypatch, mod, mod._HOOK_FILES[0])
    rc, out, _ = _main_output(monkeypatch, mod, tool_input)
    assert rc == 0
    nested = json.loads(out)["hookSpecificOutput"]
    assert "permissionDecision" not in nested
    assert f"{mod._HOOK_FILES[0]} does not declare itself correctly" in nested["additionalContext"]
    assert mod.GUARD_NOT_RUN is False
    assert not any(name.endswith(dispatcher) for name in logged)


def test_the_dispatchers_own_asks_come_before_the_guards_asks(monkeypatch):
    """When the asks overflow the cap the tail is cut, so a guard's long ask
    must not push out why the call is unguarded."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-bash-pretooluse.py")
    logged = _misdeclare(monkeypatch, mod, "block-unsafe-recursive-delete.py")

    def fake(filename, stdin_text):
        if filename == "block-dishonest-commit.py":
            return lib.HookResult(0, _ask_json("planted guard ask " + "g" * 30_000), "")
        if filename == "guard-bash-text.py":
            return lib.HookResult(0, "", "", errored=True)
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, _ = _main_output(monkeypatch, mod, {"command": "bash -c 'ls'"})
    assert rc == 0
    assert len(out) <= lib.HOOK_OUTPUT_CHAR_LIMIT
    reason = json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"]
    enforcing = reason.index("an ENFORCING guard could not run on this call — guard-bash-text.py")
    misdeclared = reason.index("a guard does not declare itself correctly — block-unsafe-recursive-delete.py")
    assert enforcing < misdeclared < reason.index("planted guard ask")
    assert mod.GUARD_NOT_RUN is True
    assert any(name.endswith("dispatch-bash-pretooluse.py") for name in logged)


def test_an_ask_matching_the_guards_own_warning_still_asks(monkeypatch):
    """Repeats are dropped per channel: an ask whose reason is also the guard's
    stderr text is not taken for a repeat of that warning."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    first = mod._HOOK_FILES[0]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _ask_json("planted same text"), "planted same text\n")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, _ = _main_output(monkeypatch, mod, {"file_path": "x.md"})
    assert rc == 0
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "planted same text" in nested["permissionDecisionReason"]


@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_flooded_call_fits_the_cap_and_keeps_the_ask_whole(monkeypatch, dispatcher):
    """Through the shared loop: the printed answer fits Claude Code's hook output
    limit, the ask reason survives whole, and the warnings are what shrink."""
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _context_json("c" * 30_000), "w" * 30_000 + "\n")
        if filename == last:
            return lib.HookResult(0, _ask_json("planted ask reason"), "")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, _ = _main_output(monkeypatch, mod, {"command": "ls", "file_path": "x.md"})
    assert rc == 0
    assert len(out) <= lib.HOOK_OUTPUT_CHAR_LIMIT, "the printed newline counts too"
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "planted ask reason" in nested["permissionDecisionReason"]
    assert 0 < len(nested["additionalContext"]) < 60_000


@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
@pytest.mark.parametrize("char", ["g", "—"], ids=["ascii", "em-dash"])
@pytest.mark.parametrize("with_context", [False, True], ids=["ask-only", "with-context"])
def test_a_long_ask_reason_fits_the_cap_and_still_asks(monkeypatch, dispatcher, char, with_context):
    """The reason used to be capped at the whole limit and the JSON envelope put on
    top, so a long ask printed over the cap (measured: a 12,000-character ask
    printed 10,123 characters) and Claude Code showed a file path in its place.
    The printed answer now fits, still asks, and keeps the reason's head."""
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if with_context and filename == first:
            return lib.HookResult(0, _context_json("c" * 30_000), "")
        if filename == last:
            return lib.HookResult(0, _ask_json("planted long ask " + char * 12_000), "")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, err = _main_output(monkeypatch, mod, {"command": "ls", "file_path": "x.md"})
    assert rc == 0
    assert len(out) <= lib.HOOK_OUTPUT_CHAR_LIMIT, "the printed newline counts too"
    assert "cannot be shrunk further" not in err
    nested = json.loads(out)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert nested["permissionDecisionReason"].startswith("planted long ask ")
    assert "characters of hook output exceeded" in nested["permissionDecisionReason"]
    if with_context:
        # Never a silent fragment: a piece of the context carries its truncation
        # notice, or a short line says the context was dropped. With an ascii
        # reason filling the cap, no room is left for a noticed piece.
        context = nested["additionalContext"]
        assert context == lib._CONTEXT_DROPPED or context.endswith(lib._TRUNCATION_END)
        if char == "g":
            assert context == lib._CONTEXT_DROPPED


def test_an_ask_whose_json_is_exactly_the_cap_is_written_whole_with_no_newline(monkeypatch):
    """`print` added a newline after the JSON (two characters on Windows), so a
    payload sized to exactly the cap was written over it. The answer is written
    bare: exactly the measured payload, here untruncated."""
    import _dispatch_lib as lib

    mod = _load_dispatcher("dispatch-edit-write-pretooluse.py")
    envelope = len(_ask_json(""))
    reason = "g" * (lib.HOOK_OUTPUT_CHAR_LIMIT - envelope)
    assert len(_ask_json(reason)) == lib.HOOK_OUTPUT_CHAR_LIMIT
    last = mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == last:
            return lib.HookResult(0, _ask_json(reason), "")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, _ = _main_output(monkeypatch, mod, {"file_path": "x.md"})
    assert rc == 0
    assert out == _ask_json(reason), "exactly the payload: no newline, nothing cut"
    assert len(out) == lib.HOOK_OUTPUT_CHAR_LIMIT


def test_a_guard_printing_while_it_loads_leaves_the_answer_readable(tmp_path):
    """Only a guard's `main()` ran with its output captured, so text a guard printed
    at import went to the dispatcher's own stdout, ahead of its JSON answer. Here
    the answer is an ask (another guard cannot load), and it must still parse."""
    hooks_dir = _hooks_copy(tmp_path)
    printer = hooks_dir / "warn-heredoc-escape-mangling.py"
    printer.write_text(printer.read_text(encoding="utf-8") + '\nprint("planted load-time text")\n', encoding="utf-8")
    broken = hooks_dir / "block-unsafe-recursive-delete.py"
    broken.write_text(broken.read_text(encoding="utf-8") + "\nthis is ) not ( valid python\n", encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "block-unsafe-recursive-delete.py" in nested["permissionDecisionReason"]
    # Off the answer's channel, and in front of Claude as a warning. Written
    # with no newline (text mode would show a Windows "\r\n" as "\n").
    assert r.stdout.startswith("{") and not r.stdout.endswith("\n")
    notice = "warn-heredoc-escape-mangling.py printed while loading:\nplanted load-time text"
    assert notice in nested["additionalContext"]


def test_text_a_failing_guard_printed_while_loading_reaches_claude(tmp_path):
    """A guard that prints and then fails to load: the text rides with its load
    error, which Claude sees, not only the dispatcher's debug stderr."""
    hooks_dir = _hooks_copy(tmp_path)
    broken = hooks_dir / "block-unsafe-recursive-delete.py"
    broken.write_text(broken.read_text(encoding="utf-8")
                      + '\nprint("planted load-time text")\nraise RuntimeError("planted")\n', encoding="utf-8")
    r = _run_copy(hooks_dir, "dispatch-bash-pretooluse.py",
                  {"tool_input": {"command": "ls"}, "cwd": str(tmp_path)}, tmp_path)
    assert r.returncode == 0
    nested = json.loads(r.stdout)["hookSpecificOutput"]
    assert nested["permissionDecision"] == "ask"
    assert "block-unsafe-recursive-delete.py printed while loading:\nplanted load-time text" in nested["additionalContext"]
    assert "failed to load block-unsafe-recursive-delete.py" in nested["additionalContext"]


@pytest.mark.parametrize("dispatcher", ["dispatch-bash-pretooluse.py", "dispatch-edit-write-pretooluse.py"])
def test_a_flooded_block_fits_the_cap_and_keeps_its_reason(monkeypatch, dispatcher):
    import _dispatch_lib as lib

    mod = _load_dispatcher(dispatcher)
    first, last = mod._HOOK_FILES[0], mod._HOOK_FILES[-1]

    def fake(filename, stdin_text):
        if filename == first:
            return lib.HookResult(0, _context_json("c" * 30_000), "w" * 30_000 + "\n")
        if filename == last:
            return lib.HookResult(2, "", "planted block reason\n")
        return lib.HookResult(0, "", "")

    _patch_loop(monkeypatch, mod, "run_loaded_hook_each", _fake_runs(fake))
    rc, out, err = _main_output(monkeypatch, mod, {"command": "ls", "file_path": "x.md"})
    assert rc == 2 and out == ""
    assert len(err) <= lib.HOOK_OUTPUT_CHAR_LIMIT
    assert "planted block reason" in err
