"""Wiring-integrity tests that read the interpreter probe's source and the five wiring prologues. One of the files split from `test_hooks_wiring.py`; helpers are in `hooks_wiring_harness.py`."""

from __future__ import annotations
from hooks_wiring_harness import _HOOKS_DIR, _PROBE_SH, _probe_source  # noqa: F401
import ast
import json
import re


def _wiring_commands() -> list[str]:
    import json
    data = json.loads((_HOOKS_DIR / "hooks.json").read_text(encoding="utf-8"))
    return [h["command"] for ev in data["hooks"].values() for m in ev for h in m["hooks"]]


def _probe_code() -> str:
    """The probe with comment lines stripped.

    Substring assertions against the whole file are a trap this repo has already
    paid for: half of `probe-python.sh` is rationale prose that QUOTES the code
    it explains, so `"exit 1" in src` matches the header comment even after the
    real `exit 1` becomes `exit 0`. Assert against code, not against prose.
    """
    return "\n".join(
        line for line in _probe_source().splitlines()
        if not line.lstrip().startswith("#")
    )


def test_every_wiring_sources_the_shared_probe():
    """Replaces `test_every_wiring_shares_one_probe`, which held five inlined
    copies equal to a sixth reference copy -- they had drifted from it once
    already. One file cannot drift from itself; what can still break is a wiring
    that stops reaching it, or reaches a different path."""
    for cmd in _wiring_commands():
        assert cmd.startswith("PYEXE=;"), (
            "a wiring can inherit a stale PYEXE when the probe does not run:\n" + cmd[:120]
        )
        assert '. "$_cla_probe"' in cmd and "/hooks/probe-python.sh" in cmd, (
            "a wiring does not source the shared probe:\n" + cmd[:200]
        )
        assert '"$PYEXE" "${CLAUDE_PLUGIN_ROOT}/hooks/' in cmd, (
            "a wiring does not run its hook through the probed interpreter:\n" + cmd[:200]
        )


def test_every_wiring_is_byte_identical_up_to_its_hook():
    """Restores the job the deleted `test_every_wiring_shares_one_probe` did.

    Extracting the probe deduplicated the probe BODY but left a ~200-char
    prologue -- the clear, the source, the postcondition clause -- copied into all
    five commands. A mutation run deleting `exit 1` from ONE wiring's clause left
    the whole suite green, because the only executed test reads
    `hooks.PreToolUse[0]` and the only text test asserted a substring that
    survived the deletion. One set-equality assertion closes all five at once.
    """
    prologues = {c.split('; "$PYEXE"')[0] for c in _wiring_commands()}
    assert len(prologues) == 1, (
        f"{len(prologues)} distinct probe prologues across the wirings; they must "
        "be identical or a fix reaches only some of them:\n"
        + "\n---\n".join(sorted(prologues))
    )


def test_every_wiring_checks_the_postcondition_not_the_source_status():
    """`. probe || { ... }` misses the case extraction created: a probe file that
    is PRESENT but empty. `.` returns 0 on a zero-byte file, so the clause never
    fires and the wiring runs `"" some-hook.py` -- measured rc=127 on bash, sh and
    dash, with the tool call proceeding. Guarding the source with `[ -r ... ]`
    additionally stops `.` from failing at all, which matters because sh and dash
    abort on a failed `.` and never reach a trailing clause.
    """
    for cmd in _wiring_commands():
        assert '[ -r "$_cla_probe" ] && . "$_cla_probe"' in cmd, (
            "a wiring lets a failed `.` abort sh/dash before its message:\n" + cmd[:200]
        )
        assert '[ -x "$PYEXE" ] ||' in cmd, (
            "a wiring trusts the source's exit status instead of the postcondition, "
            "so an empty probe file runs the hook with no interpreter. `-x` and not "
            "`-n`: a CRLF probe under dash sets PYEXE to a bare carriage return, "
            "which is non-empty and useless, and `-x \"\"` is false anyway so `-x` "
            "subsumes the emptiness check:\n" + cmd[:200]
        )
        assert "NOT running" in cmd and "exit 1;" in cmd, (
            "a wiring proceeds silently when $PYEXE is unset:\n" + cmd[:200]
        )


def test_the_probe_has_no_carriage_returns():
    """A CRLF checkout disables every guard hook in the plugin.

    A shell reads `\\r` as content, not as a line ending, so a CRLF probe fails on
    its first statement with `$'\\r': command not found`, leaves $PYEXE unset, and
    every wiring stops working -- the silent degradation the probe exists to
    prevent, reintroduced by a checkout setting. This repo has
    `core.autocrlf=true`; `.gitattributes` pins `hooks/*.sh` to LF because of it.

    This test is the half that ships: `.gitattributes` lives at the SOURCE repo
    root and does not govern a consuming repo's checkout, but the plugin's own
    test scope travels with the plugin.
    """
    assert b"\r" not in _PROBE_SH.read_bytes(), (
        f"{_PROBE_SH.name} has CRLF line endings; no shell can source it, so "
        "every guard hook is silently disabled. Check .gitattributes and re-checkout."
    )


def test_probe_runs_each_interpreter_candidate_before_accepting_it():
    """`command -v` only proves a name resolves, not that it works.

    Asserting the VERSION via stdout, not merely running `-c "import sys"`: that
    weaker check succeeds on Python 2.7 and on any wrapper that swallows `-c`,
    so a stub exiting 0 for everything was still accepted. A silent stub prints
    nothing and a Python 2 prints `0`, so both now fail the comparison.
    """
    code = _probe_code()
    assert "sys.version_info" in code, "the probe accepts an interpreter unversioned"
    assert "sys.stdout.buffer.write" in code, (
        "version must be asserted via STDOUT, and as BYTES: `print` emits `1\\r\\n` "
        "on Windows and dash does not strip the CR from a command substitution, so "
        "the print form rejected a working Python 3.13 under dash"
    )
    assert '") = 1 ]' in code or '" = 1 ]' in code, (
        "the version result must be compared against exactly 1"
    )


def test_probe_clears_pyexe_before_probing():
    """REGRESSION guard. The loop only assigns on success, so without an explicit
    clear `$PYEXE` reads whatever the parent exported and the probe hands every
    hook to it. Executed counterpart: `test_probe_rejects_a_stale_exported_pyexe`."""
    body = [
        line for line in _probe_source().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert body and body[0] == "PYEXE=", (
        "the probe can inherit a stale PYEXE from the environment; first "
        f"non-comment line is {body[0] if body else '<empty>'!r}"
    )


def test_probe_announces_failure_and_exits_non_zero():
    """Still fail-open -- only exit 2 blocks a tool call -- but stderr from an
    exit-0 hook reaches the debug log only. `_dispatch_lib` documents that
    contract and both dispatchers follow it; the probe was the one place that
    regressed to stderr + exit 0, so its own "announced rather than silent"
    comment was false.

    Asserted against `_probe_code()`, not the raw source. A mutation run changed
    the real `exit 1` to `exit 0` and this test still passed, because the header
    comment contains the words "`exit 1`s the CALLING shell". Same substring,
    different line -- the exact class of survivor that let a deleted install path
    through elsewhere in this file.
    """
    code = _probe_code()
    assert "NOT running" in code, "the probe degrades silently when nothing is usable"
    assert ">&2" in code and "exit 1" in code, (
        "refusal must reach stderr AND exit non-zero, or it lands in the debug log only"
    )
    assert "exit 0" not in code, "the probe must never refuse with a zero exit"


def test_the_refusal_message_names_the_escape_hatch():
    """A user whose interpreter is somewhere stages 2 and 3 do not look needs to
    be told what to do about it, in the message they actually see."""
    src = _probe_source()
    assert "Set CLA_PYTHON" in src, (
        "the refusal message does not tell the user how to fix it"
    )


def test_probe_does_not_use_the_bare_command_v_chain():
    """The exact shape that shipped broken. Pinned by text because the failure
    is invisible at runtime on a machine where `python3` happens to work."""
    assert "command -v python3 2>/dev/null || command -v py" not in _probe_source(), (
        "the probe reverted to the trust-the-first-name form"
    )


def test_probe_tries_the_candidate_names_in_the_same_order():
    """The candidate ORDER is the load-bearing part of stage 2.

    `python3` first matters on Windows, where it commonly resolves to the Store
    alias stub: the probe RUNS each candidate rather than trusting the first
    name that resolves, so a stub that cannot execute is skipped instead of
    silently disabling every dispatched hook.

    The `break` is half of it and is asserted separately: without it the LAST
    working name wins, and this header assertion cannot see that. Executed
    counterpart: `test_the_first_working_candidate_name_wins`.
    """
    code = _probe_code()
    assert "for _c in python3 py python" in code
    assert "PYEXE=$_p; break" in code, (
        "without the break the last working candidate wins, not the first"
    )


def test_probe_searches_install_locations_off_path():
    """The three NAMES are not enough, and the failure is invisible from pytest.

    Measured on one Windows machine: the hook's PATH and the PATH a tool call
    sees are different, and the real interpreter is on the second but not the
    first. Under the hook's PATH `python3` is a wrapper delegating to `python`,
    which there is the Store alias stub; `py` is absent; `python` is the same
    stub. All three fail the version assertion, the probe reports that nothing
    is usable, and every dispatched hook stops running.

    `test_probe_still_selects_a_working_interpreter` cannot catch this -- it runs
    the probe under the TEST process's PATH, which has a real python on it.

    Both families are asserted because the defect is not Windows-specific: a hook
    PATH missing `/usr/local/bin` fails the same way. An unmatched glob stays
    literal, `-x` is then false, and the entry is skipped -- so each family is
    inert on the other's platform.

    EVERY location is pinned individually, against CODE and not against the file.
    This assertion has now been fooled TWICE by the same trick, which is why it
    reads `_probe_code()`:

    - v1 asserted `"Python3*/python.exe" in src` once. Deleting the per-user
      Windows path -- the single location that fixed the machine this defect came
      from -- still passed, because the all-users path two lines down matches the
      same substring.
    - v2 pinned all six, but against `_probe_source()`. Deleting `/usr/bin/python3`
      still passed, because the COMMENT above the list names it as an example.

    Dropping a location should cost a second edit here, on purpose.
    """
    src = _probe_code()
    expected = (
        '"$HOME"/AppData/Local/Programs/Python/Python3*/python.exe',  # per-user installer
        "/c/Program\\ Files/Python3*/python.exe",                     # all-users installer
        "/c/Python3*/python.exe",                                     # legacy root install
        "/opt/homebrew/bin/python3",                                  # Apple Silicon Homebrew
        "/usr/local/bin/python3",                                     # Intel Homebrew, /usr/local
        "/usr/bin/python3",                                           # system python
    )
    missing = [p for p in expected if p not in src]
    assert not missing, f"stage 3 no longer searches: {missing}"


# --------------------------------------------------------------------------- #
# No synced-core hook may prescribe a branch NAMING CONVENTION
#
# `guard-worktree-isolation.py` told the user to run
# `git worktree add ... -b feature/<task>`. These hooks are synced core, so a
# consuming repo whose convention is e.g. `claude/fix/...` had an ENFORCING hook
# instructing it to create a branch its own rules forbid — and no way to correct
# that downstream. It did not even match this plugin's own tooling, which uses
# `manual_worktree.DEFAULT_BRANCH_PREFIX` (`worktree-`).
#
# Reported by a consumer, which also noted the existing test would not have
# caught it: it asserted only `returncode == 2` and `"worktree" in stderr`,
# leaving the remediation command itself unpinned.
# --------------------------------------------------------------------------- #


def _runtime_string_constants(path):
    """Every string literal in the module EXCEPT docstrings.

    Docstrings are prose for a maintainer and may legitimately use a concrete
    example; a runtime string is what the user is actually told to run.
    """
    import ast
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                if isinstance(body[0].value.value, str):
                    docstrings.add(id(body[0].value))
    return [
        n.value for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
    ]


def test_no_hook_prescribes_a_branch_naming_convention_at_runtime():
    import re
    # Scoped to what follows the BRANCH flag. An earlier, broader form also
    # flagged `.claude/worktrees/<task>` — a directory this plugin owns and is
    # entitled to name (`manual_worktree.DEFAULT_WORKTREE_DIR`), not a
    # convention imposed on the consuming repo. The defect is specifically
    # telling someone what to call their BRANCH.
    prescriptive = re.compile(r"-b\s+(?!<)[\w.-]+/?[\w.-]*")
    offenders = []
    for hook in sorted(_HOOKS_DIR.glob("*.py")):
        for s in _runtime_string_constants(hook):
            for m in prescriptive.finditer(s):
                offenders.append(f"{hook.name}: {m.group(0)!r} in {s[:60]!r}")
    assert not offenders, (
        "a synced-core hook prescribes a branch naming convention the consuming "
        "repo may forbid; say `<branch>` or point at /cla:new-worktree instead:\n"
        + "\n".join(offenders)
    )
