"""Wiring-integrity tests that run the interpreter probe and the hook start stamp in real shells. One of the files split from `test_hooks_wiring.py`; helpers are in `hooks_wiring_harness.py`."""

from __future__ import annotations
from hooks_wiring_harness import _HOOKS_DIR, _PLUGIN_ROOT, _PROBE_SH, _probe_source  # noqa: F401
import ast
import json
import re
import sys
from pathlib import Path
import pytest
# --------------------------------------------------------------------------- #
# The interpreter probe -- EXECUTED, not substring-asserted
#
# Every prior test of this probe checked that hooks.json CONTAINS certain text.
# A probe with an unbalanced quote, a `break` in the wrong scope, or a stale
# variable passes all of those. A consuming repo measured three real defects in
# it that substring assertions could not see.
# --------------------------------------------------------------------------- #
import shutil
import subprocess as _sp


def _probe_prefix() -> str:
    """The probe half of a wiring's command, up to the interpreter invocation.

    Taken from the LIVE wiring rather than hand-written, so these executed tests
    exercise the same text a hook actually runs. Reading only wiring [0] is safe
    ONLY because `test_every_wiring_is_byte_identical_up_to_its_hook` proves the
    other four are the same string; without that, this samples one of five.
    """
    cfg = json.loads((_HOOKS_DIR / "hooks.json").read_text(encoding="utf-8"))
    cmd = cfg["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    return cmd.split('; "$PYEXE"')[0]


# The wiring expands ${CLAUDE_PLUGIN_ROOT}; these tests pass a restricted env, so
# they must supply it. Forward slashes because a POSIX shell reads `C:\...`
# backslashes as escapes -- `C:/...` it resolves.
_PLUGIN_ROOT_SH = str(_PLUGIN_ROOT).replace("\\", "/")


_BASH = shutil.which("bash")


# Claude Code runs a hook command through `sh -c` on macOS/Linux and Git Bash on
# Windows, so testing only `bash` tests neither documented production shell
# exactly. The three disagree in ways this probe has already been bitten by:
# `sh` and `dash` abort on a failed `.` where bash continues, and `dash` does NOT
# strip the CR from a command substitution, which silently rejected a working
# Python 3.13 until the version check moved to a byte write. Tests that assert
# SHELL-DEPENDENT behaviour parametrise over whichever of these exist.
_SHELLS = [p for p in (shutil.which(n) for n in ("bash", "sh", "dash")) if p]


def _shell_ids(path):
    from pathlib import Path as _P
    return _P(path).stem


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_rejects_a_stale_exported_pyexe(tmp_path):
    """REGRESSION. The loop only assigns on success, so without an explicit
    clear `${PYEXE:-}` reads whatever the parent exported -- and the probe then
    hands every hook to it. The form this replaced (`PYEXE=$(command -v ...)`)
    always overwrote, so this was a regression.

    (This docstring used to add "and it drifts from both launchers, which do
    clear it." Neither `cla` nor `cla.cmd` mentions PYEXE or probes for an
    interpreter at all -- `grep -n "PYEXE\\|python" cla cla.cmd` returns nothing.
    There is no launcher behaviour to drift from.)

    PATH must therefore contain no USABLE interpreter, which is why it points at
    an empty directory. Not `PATH=""` -- some shells read an empty PATH as the
    cwd, which is not the state this needs. And not a real system directory: the
    refusal fires whenever the loop ends with `PYEXE` unset, which includes an
    interpreter that was found but failed the >=3.8 check (the case the next test
    covers), but a directory holding a WORKING python defeats this test
    specifically, because the loop's `PYEXE=$p` then overwrites the stale value
    and the missing-clear regression becomes invisible. `/usr/bin` is exactly
    such a directory on macOS, where `/usr/bin/python3` is a working interpreter.

    An empty directory needs nothing on PATH to work: on the refusal path the
    probe runs only `command -v`, `[` and `echo`, all builtins in bash and in
    every POSIX sh, and never reaches the `"$p" -c ...` liveness call."""
    empty = tmp_path / "empty-path"
    empty.mkdir()
    # CLA_PY_SEARCH empty suppresses stage 3, the install-location search.
    # Without it the probe finds an interpreter off PATH entirely and the refusal
    # path -- the only path this test examines -- is never reached. Three of the
    # six stage-3 defaults (`/usr/bin/python3`, `/usr/local/bin/python3`,
    # `/opt/homebrew/bin/python3`) are unconditional absolute paths that exist on
    # a normal macOS or Linux box, so poisoning PATH is not enough: stage 3 has
    # to be switched OFF. (An earlier version of this note blamed the
    # `"$HOME"/AppData` glob and claimed bash supplies HOME from the passwd entry
    # when absent. It does not -- `env -i bash -c 'echo $HOME'` prints nothing --
    # and that glob is the one entry that is NOT the problem.)
    env = {
        "PATH": str(empty),
        "PYEXE": "/definitely/not/a/python",
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert "SELECTED:/definitely/not/a/python" not in r.stdout
    assert r.returncode == 1, "must refuse, and non-zero so the notice reaches the transcript"
    assert "NOT running" in r.stderr


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_refuses_a_python_that_is_not_an_executable_file(tmp_path):
    """`command -v` names a shell function, not a file. A working `python3`
    function in the calling shell passes the version check, so only the
    refusal's `-x` stops `$PYEXE` from being a bare name no hook can exec by path.
    PATH and stage 3 as in the stale-PYEXE test: nothing else to find.

    The probe is sourced directly: every wiring re-checks `[ -x "$PYEXE" ]`
    after it, which would hide the probe's own check. This holds the probe's
    stated postcondition, not the wiring's."""
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": "",
        "CLA_PROBE_NO_CACHE": "1",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    real = Path(sys.executable).as_posix()
    script = f'python3() {{ "{real}" "$@"; }}; . "{_PROBE_SH.as_posix()}"; echo "SELECTED:$PYEXE"'
    r = _sp.run([_BASH, "-c", script],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert "SELECTED:python3" not in r.stdout
    assert r.returncode == 1 and "NOT running" in r.stderr


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_rejects_an_interpreter_that_exits_zero_for_everything(tmp_path):
    """A liveness check of `-c "import sys"` succeeds on Python 2.7 and on any
    wrapper that swallows `-c`. Asserting the version VIA STDOUT rejects both:
    a silent stub prints nothing, a Python 2 prints 0.

    PATH is the stub dir ALONE. It previously also held `/usr/bin`, which the
    probe reaches: the loop falls through the rejected `python3` stub to `py`,
    then to `python`, and `/usr/bin/python` is a working 3.8+ interpreter on any
    distro with `python-is-python3` -- the probe then exits 0 and both asserts
    below fail. That never fired on macOS only because `/usr/bin/python` was
    removed in 12.3. Nothing here needs `/usr/bin`: the stub carries its own
    `#!/bin/sh`, which the kernel resolves absolutely."""
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    # See the note in the previous test: empty CLA_PY_SEARCH suppresses stage 3,
    # which would otherwise satisfy the probe off PATH and hide the stub
    # rejection this test exists to prove.
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert "SELECTED:" not in r.stdout or "SELECTED:\n" in r.stdout
    assert r.returncode == 1


def _real_interpreter() -> str:
    """An absolute path to a KNOWN-GOOD interpreter, in a form a POSIX shell
    resolves.

    `sys.executable`, deliberately, and not `command -v python3`: on the machine
    that produced this whole defect the first `python3` on PATH is a wrapper that
    delegates to `python`, so it fails the version check the moment PATH is
    poisoned -- and these tests poison PATH on purpose. The process running
    pytest is by definition a real Python.
    """
    import sys
    return sys.executable.replace("\\", "/")


def _inherited_env(**overrides) -> dict:
    """The real environment plus CLAUDE_PLUGIN_ROOT, for the tests that want a
    normal PATH rather than a poisoned one."""
    import os
    env = dict(os.environ)
    env["CLAUDE_PLUGIN_ROOT"] = _PLUGIN_ROOT_SH
    env.update(overrides)
    return env


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_a_warm_cache_does_not_survive_a_poisoned_path(tmp_path):
    """The interpreter cache keys on PATH, and this is what proves it.

    Every other poisoned-PATH test in this file builds its env from scratch and
    omits HOME, so the cache file resolves under an empty prefix, is unreadable,
    and never participates. They therefore pass whether or not PATH is in the
    key — a vacuous pass on the one property that keeps the cache from handing a
    poisoned run an interpreter found under a different PATH.

    So this one gives the probe a REAL, writable HOME: it warms the cache under
    a good PATH, confirms the file exists, then poisons PATH with the same stub
    the sibling test uses and requires the same refusal. Remove PATH from the key
    in `probe-python.sh` and this is the only test in the suite that goes red.
    """
    home = tmp_path / "home"
    home.mkdir()
    home_sh = str(home).replace("\\", "/")

    # CLA_PY_SEARCH is set EMPTY on both runs so PATH is the only difference
    # between them. Without this the cache misses on the search-list component
    # instead, and the test passes with PATH absent from the key — measured: the
    # mutant `[ -n "$_c_path" ]` survived the whole suite until this line existed.
    # CLA_PROBE_CACHE="" opts out of the conftest's autouse relocation: the
    # probe's `:-` expansion treats empty as unset, so the cache resolves under
    # the HOME below — which is this test's whole subject.
    warm = _inherited_env(HOME=home_sh, CLA_PY_SEARCH="", CLA_PROBE_CACHE="")
    r1 = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                 capture_output=True, text=True, encoding="utf-8", errors="replace", env=warm)
    assert r1.returncode == 0, f"could not warm the cache: {r1.stderr}"
    cache = home / ".cache" / "cla" / "pyexe"
    assert cache.exists(), "the probe wrote no cache, so this test proves nothing"

    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)

    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
        "HOME": home_sh,  # the cache IS readable here — that is the point
        # Built from scratch, so it never carried the autouse relocation; set
        # explicitly anyway so the opt-out is visible in both halves of the test.
        "CLA_PROBE_CACHE": "",
    }
    r2 = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                 capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r2.returncode == 1, (
        "a cache built under a different PATH was reused under a poisoned one — "
        "the probe handed out an interpreter it did not find"
    )
    assert "SELECTED:" not in r2.stdout or "SELECTED:\n" in r2.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_the_cache_actually_skips_the_version_check_when_warm(tmp_path):
    """Non-vacuity partner: the cache must be reachable at all.

    Without this, the test above passes trivially on a probe whose cache never
    works — refusing under a poisoned PATH for the ordinary reason rather than
    because the key held. Asserts a second run reuses the file rather than
    rewriting it, which is the observable difference between a hit and a miss.
    """
    home = tmp_path / "home"
    home.mkdir()
    # Same opt-out as the test above — this one asserts the cache file appears
    # under HOME and is reused, so it must be the HOME-derived path.
    env = _inherited_env(HOME=str(home).replace("\\", "/"), CLA_PROBE_CACHE="")
    cache = home / ".cache" / "cla" / "pyexe"

    r1 = _sp.run([_BASH, "-c", _probe_prefix()], capture_output=True, text=True,
                 encoding="utf-8", errors="replace", env=env)
    assert r1.returncode == 0, r1.stderr
    assert cache.exists()
    first = cache.stat().st_mtime_ns
    marker = cache.read_text(encoding="utf-8")

    r2 = _sp.run([_BASH, "-c", _probe_prefix()], capture_output=True, text=True,
                 encoding="utf-8", errors="replace", env=env)
    assert r2.returncode == 0, r2.stderr
    assert cache.read_text(encoding="utf-8") == marker, "the warm run rewrote the cache"
    assert cache.stat().st_mtime_ns == first, (
        "the warm run rewrote the cache, so it missed rather than hit"
    )


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_still_selects_a_working_interpreter():
    """Non-vacuity partner: the two tests above pass trivially if the probe
    rejects everything.

    Weaker evidence than it looks, and the comment is the point: this runs under
    the TEST process's PATH. The defect that produced stage 3 was a hook PATH on
    which every name failed while this test stayed green.
    """
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env())
    assert r.returncode == 0, r.stderr
    assert re.search(r"SELECTED:\S+", r.stdout), r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_stage_three_finds_an_interpreter_that_is_not_on_path(tmp_path):
    """The whole reason stage 3 exists, exercised rather than asserted by text.

    PATH holds nothing usable, so stages 1 and 2 must fail; CLA_PY_SEARCH then
    points stage 3 at a real interpreter by absolute path. Without a stage 3 this
    refuses -- which is exactly what shipped, and what killed every guard hook on
    a machine whose hook PATH differed from its tool PATH.
    """
    interpreter = _real_interpreter()
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": interpreter,
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_cla_python_overrides_a_working_path_interpreter():
    """The escape hatch has to WIN, or it is not an escape hatch. PATH here is
    the normal one, so stage 2 would succeed; CLA_PYTHON must be taken first."""
    interpreter = _real_interpreter()
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLA_PYTHON=interpreter))
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
@pytest.mark.parametrize("bad", ["stub", "missing"])
def test_an_unusable_cla_python_refuses_loudly(tmp_path, bad):
    """An override is not a bypass, AND it is not silently discardable.

    Two halves. The stub must not be accepted -- that is the bypass half, and it
    was already covered. The new half is that an unusable CLA_PYTHON must REFUSE
    rather than fall through to stages 2 and 3: this variable is what a user
    reaches for BECAUSE the automatic stages picked wrong, so falling through
    hands every hook the interpreter they were trying to replace, with no signal.
    Observed for real during review -- a known-good `sys.executable` passed as
    CLA_PYTHON came back as a DIFFERENT interpreter with exit status 0.

    The previous assertion was `str(stub) not in r.stdout` alone: an absence, with
    no returncode check, so a probe that silently substituted another interpreter
    passed it.
    """
    if bad == "stub":
        target = tmp_path / "fake-python"
        target.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        target.chmod(0o755)
        target = str(target)
    else:
        target = "/definitely/not/a/python"
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLA_PYTHON=target))
    assert target not in r.stdout, "an unusable CLA_PYTHON was accepted"
    assert r.returncode == 1, (
        "an unusable CLA_PYTHON was silently discarded and some other interpreter "
        f"used instead: rc={r.returncode} stdout={r.stdout!r}"
    )
    assert "SELECTED:" not in r.stdout, r.stdout
    assert "CLA_PYTHON" in r.stderr, "the refusal does not name the variable at fault"


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_stage_two_rejects_a_stub_and_stage_three_rescues(tmp_path):
    """The real-world scenario stage 3 was written for, which no other test hits.

    Every other stage-3 test poisons PATH with an EMPTY directory, so stage 2
    finds nothing. The measured defect was different and worse: stage 2 found
    `python3`, RAN it, rejected it, and had nowhere left to look. This exercises
    that exact transition.
    """
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    interpreter = _real_interpreter()
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": interpreter,
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_the_stage_three_DEFAULT_list_is_actually_applied(tmp_path):
    """The default `set --` branch had never executed in any test, on any machine.

    Every other stage-3 test sets CLA_PY_SEARCH, which REPLACES the default list --
    so a mutation making the default branch unreachable left its text byte-identical
    and the suite green. This leaves CLA_PY_SEARCH unset and points HOME at a fake
    Windows install tree, which also exercises the `"$HOME"/...` quoting and the
    "an unmatched glob stays literal, `-x` is then false, entry skipped" claim for
    the five entries that do not match.
    """
    home = tmp_path / "home"
    install = home / "AppData/Local/Programs/Python/Python312"
    install.mkdir(parents=True)
    shim = install / "python.exe"
    # Not a real python: the probe only asks for one byte on stdout, so a shim is
    # a faithful stand-in and keeps the test off the machine's actual installs.
    shim.write_text("#!/bin/sh\nprintf 1\n", encoding="utf-8")
    shim.chmod(0o755)
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "HOME": str(home).replace("\\", "/"),
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert "AppData/Local/Programs/Python/Python312/python.exe" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_cla_py_search_takes_a_multi_entry_list(tmp_path):
    """`set -- $CLA_PY_SEARCH` is deliberately unquoted so the value splits and
    globs. Every other test passes exactly ONE path, so quoting it -- the natural
    "fix" a reviewer or linter would suggest -- would break multi-entry search
    with no test failing. First entry is a dud, so selection proves the loop
    continued rather than stopping at entry one.
    """
    empty = tmp_path / "empty-path"
    empty.mkdir()
    interpreter = _real_interpreter()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": f"/nope/python3 {interpreter}",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_stage_three_stops_at_its_first_match(tmp_path):
    """The stage-3 `break`, which no test could see and a mutation run proved it.

    Stage 3 runs in a command substitution and `printf`s the winner, so without
    the break EVERY working candidate is printed and `$PYEXE` becomes the paths
    concatenated. On this machine only one default matches, so the mutant was
    invisible; two entries in CLA_PY_SEARCH make it visible anywhere.

    The damage is bounded rather than silent -- `[ -x ]` on a concatenation fails,
    so the wiring refuses rather than running garbage -- which is why this is a
    correctness test and not a fail-open one.
    """
    empty = tmp_path / "empty-path"
    empty.mkdir()
    interpreter = _real_interpreter()
    # The same real interpreter twice: two matching entries, one expected result.
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": f"{interpreter} {interpreter}",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}\n" in r.stdout, (
        f"stage 3 did not stop at its first match; selected {r.stdout!r}"
    )


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_a_python_2_lookalike_that_prints_zero_is_rejected(tmp_path):
    """The half of the version claim no test covered.

    Three separate docstrings assert the check rejects "a Python 2, which prints
    0" -- but every stub in this suite printed NOTHING, so only the silent-wrapper
    half was ever exercised, and weakening the comparison from `= 1` to
    "non-empty" survived a mutation run. This is the missing stub.
    """
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\necho 0\n", encoding="utf-8")
    stub.chmod(0o755)
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 1, f"an interpreter printing 0 was accepted: {r.stdout!r}"
    assert "SELECTED:" not in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_the_first_working_candidate_name_wins(tmp_path):
    """Executed counterpart to the candidate-ORDER assertion, which pins only the
    loop header. Two WORKING stubs, `python3` and `python`; without the `break`
    the loop runs to the end and `python` wins. `python3` first is the whole point
    on Windows, where the later names are commonly the Store alias stub.
    """
    stub_dir = tmp_path / "stubs"
    stub_dir.mkdir()
    for name in ("python3", "python"):
        s = stub_dir / name
        s.write_text("#!/bin/sh\nprintf 1\n", encoding="utf-8")
        s.chmod(0o755)
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().endswith("python3"), (
        f"the candidate order or the break is broken; selected {r.stdout!r}"
    )


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
def test_sourcing_does_not_clobber_the_callers_positional_parameters(shell, tmp_path):
    """Stage 3's `set --` runs inside a command substitution for this reason.

    Sourced directly it rewrites the CALLING shell's `$@`, and only on the stage-3
    path -- so it manifests only on the machines that need stage 3, which are the
    ones already in trouble. Harmless with today's wirings, which pass no
    arguments; asserted so it stays that way.
    """
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": _real_interpreter(),
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([shell, "-c", _probe_prefix() + '; echo "ARGS:[$*]"', "argv0", "alpha", "beta"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert "ARGS:[alpha beta]" in r.stdout, (
        f"sourcing the probe clobbered the caller's positional parameters: {r.stdout!r}"
    )


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
@pytest.mark.parametrize("damage", ["absent", "empty", "truncated", "directory"])
def test_wiring_refuses_when_the_probe_is_unusable(shell, damage, tmp_path):
    """Every way the probe file can fail to set $PYEXE, on every shell present.

    THREE separate defects live here, all measured:

    - `empty` and `truncated` are the failures EXTRACTION created. `.` returns 0
      on a zero-byte file, so the original `. probe || {...}` clause never fired
      and the wiring ran `"" some-hook.py` -- rc=127 on bash, sh AND dash, tool
      call proceeds, output `: command not found`, naming neither cla nor the
      probe. A truncated hooks.json was invalid JSON and loaded nothing; a
      truncated .sh degrades to silence. This is why the wiring checks
      `[ -n "$PYEXE" ]` rather than the source's exit status.
    - `absent` under sh/dash: both ABORT on a failed `.` and never reach a
      trailing clause, so on the shells Claude Code documents for macOS/Linux the
      plugin's own diagnostic was never printed. `[ -r "$_cla_probe" ]` keeps `.`
      from failing at all, so every shell reaches the same message.
    - `directory` is the same shape with a different cause, and is why the message
      says "missing or unusable" rather than "missing": the earlier wording named
      a cause it had not established, so a user who confirmed the file exists was
      actively misled.
    CRLF is deliberately NOT one of these cases -- it has its own test, because
    its correct outcome is shell-dependent rather than "refuse".

    Parametrised over shells because bash alone tests neither documented
    production shell exactly -- `sh -c` on macOS/Linux, Git Bash on Windows.
    """
    root = tmp_path / "root"
    probe = root / "hooks" / "probe-python.sh"
    if damage != "absent":
        probe.parent.mkdir(parents=True)

    def _write(text, newline="\n"):
        # newline= is load-bearing: Python's default on Windows rewrites every \n
        # to \r\n, which silently turned the `truncated` fixture into a CRLF one
        # and made it fail for the wrong reason. Each damage case must test the
        # ONE thing it names.
        with open(probe, "w", encoding="utf-8", newline=newline) as fh:
            fh.write(text)

    if damage == "empty":
        _write("")
    elif damage == "truncated":
        # Cut before the refusal block: a plausible partial write, and the shape
        # that returns 0 having set nothing.
        _write(_probe_source().split("# --- 1. explicit override")[0])
    elif damage == "directory":
        probe.mkdir()

    r = _sp.run([shell, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                # PYEXE exported deliberately: without the wiring's own `PYEXE=;`
                # a probe that never runs leaves the parent's value in place and
                # the postcondition passes on a stale interpreter.
                env=_inherited_env(CLAUDE_PLUGIN_ROOT=str(root).replace("\\", "/"),
                                   PYEXE="/definitely/not/a/python"))
    assert r.returncode != 0, f"an unusable probe ({damage}) let the wiring proceed"
    assert "SELECTED:" not in r.stdout, r.stdout
    assert "NOT running" in r.stderr, (
        f"no cla diagnostic on {shell} for a {damage} probe; stderr={r.stderr!r}"
    )


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
def test_a_crlf_probe_never_yields_a_broken_interpreter(shell, tmp_path):
    """CRLF is a shell-dependent hazard, so the contract is not "refuses".

    Measured on this machine: Git Bash and its POSIX mode STRIP the CR and the
    probe works normally; dash does not, mis-parses the file, and -- before the
    postcondition moved from `-n` to `-x` -- left `PYEXE` holding a bare carriage
    return, which `-n` waved through so the wiring ran `<CR> some-hook.py`. That
    is how this test found a live fail-open.

    So two outcomes are acceptable and the third is not:
      OK   refuse, and say so
      OK   succeed with an interpreter that can actually run a hook
      NOT  succeed with something that cannot
    The `-c 'print("ALIVE")'` is what separates the second from the third -- it
    asserts the postcondition's whole purpose rather than its spelling.

    `.gitattributes` pins `hooks/*.sh` to LF in both this repo and the published
    plugin tree, so this should never fire in practice. It exists because that pin
    depends on a checkout setting, and this does not.
    """
    root = tmp_path / "root"
    probe = root / "hooks" / "probe-python.sh"
    probe.parent.mkdir(parents=True)
    with open(probe, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(_probe_source())

    cmd = _probe_prefix() + '; "$PYEXE" -c \'print("ALIVE")\''
    r = _sp.run([shell, "-c", cmd],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLAUDE_PLUGIN_ROOT=str(root).replace("\\", "/"),
                                   PYEXE="/definitely/not/a/python"))
    if r.returncode == 0:
        assert "ALIVE" in r.stdout, (
            f"{shell} accepted a CRLF probe's $PYEXE but it cannot run a hook; "
            f"stdout={r.stdout!r} stderr={r.stderr!r}"
        )
    else:
        assert "ALIVE" not in r.stdout, r.stdout


def test_the_probe_cache_is_relocated_away_from_the_real_home():
    """The autouse isolation fixture must actually be in force.

    Without it, every test here that builds an environment with `_inherited_env`
    points `probe-python.sh` at the developer's own `~/.cache/cla/pyexe` and
    writes it — one shared mutable file across xdist workers. That was measured,
    not supposed: deleting the file and running this module recreated it.

    Pinned as a test rather than left to the fixture, because a fixture that
    stops working is invisible. Everything downstream keeps passing; it just
    starts passing against the real home again.
    """
    import os
    relocated = os.environ.get("CLA_PROBE_CACHE")
    assert relocated, (
        "CLA_PROBE_CACHE is unset, so the probe resolves its cache under the real "
        "HOME — the autouse fixture in conftest.py is not in force"
    )
    real = (Path.home() / ".cache" / "cla" / "pyexe").resolve()
    assert Path(relocated).resolve() != real, relocated


def test_the_relocation_actually_reaches_the_probe_environment():
    """Non-vacuity partner: relocating the variable is useless if the helper that
    builds test environments does not carry it.

    `_inherited_env` copies `os.environ`, so this holds today — and would stop
    holding the moment it switched to an allowlist, silently, with the test above
    still green.
    """
    env = _inherited_env()
    assert env.get("CLA_PROBE_CACHE"), (
        "_inherited_env dropped CLA_PROBE_CACHE, so the isolation never reaches "
        "the shell the probe runs in"
    )
    real = str((Path.home() / ".cache" / "cla").resolve())
    assert real not in env["CLA_PROBE_CACHE"]


def test_an_empty_relocation_is_the_documented_opt_out():
    """`CLA_PROBE_CACHE=""` must fall back to HOME, not to a literal empty path.

    Two tests in this file rely on it to exercise the real cache mechanism. If
    the probe ever used `${CLA_PROBE_CACHE-...}` instead of `${CLA_PROBE_CACHE:-...}`,
    empty would stop meaning "unset", those two would silently stop testing the
    cache, and nothing else would notice.
    """
    src = _probe_source()
    assert "${CLA_PROBE_CACHE:-" in src, (
        "the probe no longer treats an empty CLA_PROBE_CACHE as unset; the "
        "opt-out used by the two cache tests is broken"
    )


# --------------------------------------------------------------------------- #
# The start stamp: CLA_HOOK_T0
# --------------------------------------------------------------------------- #

_READ_T0 = (
    '; "$PYEXE" -c \'import os, sys, time; v = os.environ.get("CLA_HOOK_T0"); '
    'sys.stdout.write(repr(v) + " " + repr(time.time()))\''
)


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
def test_the_probe_exports_a_fresh_start_stamp_or_an_empty_one(shell):
    """Every shell gets a value the hook can trust: bash a fresh `$EPOCHREALTIME`,
    a shell without it the empty string. Never the stale value inherited from
    the environment, which belongs to some other call."""
    r = _sp.run([shell, "-c", _probe_prefix() + _READ_T0],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLA_HOOK_T0="12345.5"))
    assert r.returncode == 0, r.stderr
    value, now = r.stdout.rsplit(" ", 1)
    value = ast.literal_eval(value)
    assert value != "12345.5", f"{shell} kept the inherited stamp"
    probe = _sp.run([shell, "-c", 'printf %s "${EPOCHREALTIME:-}"'], capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    if probe.stdout:
        stamp = float(value.replace(",", "."))
        assert 0.0 <= float(now) - stamp < 10.0, (value, now)
    else:
        assert value == "", f"{shell} has no EPOCHREALTIME but exported {value!r}"


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
@pytest.mark.parametrize("delay", ["0", "4.5"], ids=["quiet", "loaded"])
def test_the_stamp_reaches_the_dispatcher_deadline(delay):
    """End to end: under bash the dispatcher's Deadline is a measured one.

    The budget is `15 - (time since the stamp) - 1`, and how long bash and python
    take to start is the machine's business: under a loaded parallel run it was
    8.5s remaining, so a fixed floor on `remaining` failed a correct stamp. This
    asserts the relation instead: `remaining` equals 14 minus the wall time that
    really passed between the stamp the shell exported and the moment the child
    looked, whatever that was. An unmeasured Deadline (no stamp reached it) is a
    constant 12.0 and fails this unless the elapsed time happened to be exactly 2s.
    The `loaded` case sleeps 4.5s after the stamp, past the 4s the old floor
    tolerated.
    """
    script = (
        f'; sleep {delay}; "$PYEXE" -c \'import os, sys, time; sys.path.insert(0, sys.argv[1]); '
        'import _dispatch_lib as l; d = l.Deadline(); rem = d.remaining(); now = time.time(); '
        'sys.stdout.write(" ".join(map(str, [d.measured, rem, now, os.environ.get("CLA_HOOK_T0", "")])))\' '
        '"$CLAUDE_PLUGIN_ROOT/hooks"'
    )
    r = _sp.run([_BASH, "-c", _probe_prefix() + script],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env())
    assert r.returncode == 0, r.stderr
    measured, remaining, now, t0 = r.stdout.split()
    assert measured == "True", r.stdout
    elapsed = float(now) - float(t0.replace(",", "."))
    assert elapsed >= float(delay), r.stdout
    # Deadline read the clock no later than `now`, so it saw at most `elapsed`.
    expected = 14.0 - elapsed
    assert expected - 0.25 <= float(remaining) <= expected + 1.0, r.stdout
