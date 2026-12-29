"""Tests for the block-unsafe-recursive-delete PreToolUse hook.

Unit-tests the pure detection/path logic, and end-to-end-tests `main()` via
subprocess for the ONE trigger condition -- the delete target is itself a
symlink or junction -- plus the allow cases.

Two triggers and an escape hatch were removed. Their tests did not simply go
with them: the two removed triggers are pinned here as ALLOWs, and the absent
hatch is pinned as a BLOCK, so re-adding any of the three is a visible
decision rather than a quiet one. See the hook's module docstring for why.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from time_budget import budget

_HOOK = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks" / "block-unsafe-recursive-delete.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("block_unsafe_recursive_delete", _HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hook = _load_module()


def _run(payload: dict, cwd: Path, env_extra: dict | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "ALLOW_UNSAFE_RM": ""}
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(_HOOK)],
        input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(cwd), env=env,
    )


# --------------------------------------------------------------------------- #
# Pure detection logic
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("command", [
    "rm -rf some/dir",
    "rm -fr some/dir",
    "rm -Rf some/dir",
    "rm -r -f some/dir",
    "rm --recursive --force some/dir",
    "rm -r --force some/dir",
    "cmd1 && rm -rf some/dir && cmd2",
    "Remove-Item -Recurse -Force some/dir",
    "Remove-Item some/dir -Recurse -Force",
    "ri -Recurse -Force some/dir",
])
def test_detects_recursive_force_delete(command):
    assert hook._extract_target_paths(command) == ["some/dir"] or "some/dir" in hook._extract_target_paths(command)


@pytest.mark.parametrize("command", [
    "rm some/dir",              # no flags at all
    "rm -r some/dir",           # recursive only, no force
    "rm -f some/file",          # force only, no recursive
    "Remove-Item -Recurse some/dir",   # recurse only
    "Remove-Item -Force some/file",    # force only
    "ls -rf",                   # not an rm/Remove-Item invocation
    "git commit -m 'rm -rf in a message'",
])
def test_does_not_detect_non_matching_commands(command):
    assert hook._extract_target_paths(command) == []


def test_detects_windows_backslash_path():
    # The literal backslash separator must survive -- posix-mode shlex would
    # otherwise treat '\' as an escape char and eat the whole path apart.
    paths = hook._extract_target_paths(r"rm -rf C:\Code\some-repo\.claude\worktrees\x")  # path-fixture-ok
    assert r"C:\Code\some-repo\.claude\worktrees\x" in paths  # path-fixture-ok


def test_detects_posix_escaped_space_path():
    # The macOS/Linux convention of backslash-escaping a space in a path must
    # still resolve to one token, not two.
    paths = hook._extract_target_paths(r"rm -rf /Users/me/My\ Docs")
    assert "/Users/me/My Docs" in paths


# --------------------------------------------------------------------------- #
# End-to-end via subprocess
# --------------------------------------------------------------------------- #

def test_a_directory_merely_CONTAINING_a_link_is_allowed(tmp_path, make_dir_alias):
    """The removed trigger 2, pinned as an ALLOW so the removal is deliberate.

    This used to block. The walk that found the link cost a scan budget, a
    fail-open exhaustion path, and a bind-mount blind spot (#221), and the
    guard's measured firing record did not support that surface. It is gone,
    and this test exists so re-adding it is a visible decision rather than a
    quiet one.

    The link's own far side is NOT protected by this hook any more. That is the
    accepted cost of the narrowing, stated here rather than left implicit.
    """
    target = tmp_path / "some-dir"
    target.mkdir()
    real = tmp_path / "real-content"
    real.mkdir()
    (real / "important.txt").write_text("do not delete me", encoding="utf-8")
    make_dir_alias(target / "linked", real)

    r = _run({"tool_input": {"command": f"rm -rf {target}"}}, cwd=tmp_path)
    assert r.returncode == 0, r.stderr


def test_a_worktree_path_is_not_blocked_for_being_one(tmp_path):
    """The removed trigger 1, pinned as an ALLOW for the same reason.

    A path under `.claude/worktrees/` used to block unconditionally. That rule
    read the RESOLVED path, so aliasing the worktrees directory bypassed it
    anyway (#218), and its block message recommended `git worktree remove`,
    which cannot clear an orphaned worktree — leaving no sanctioned path at
    all (#220). Removing the trigger retires both.
    """
    target = tmp_path / ".claude" / "worktrees" / "some-change"
    target.mkdir(parents=True)
    r = _run({"tool_input": {"command": f"rm -rf {target}"}}, cwd=tmp_path)
    assert r.returncode == 0, r.stderr


# requirement: guard-hooks / A recursive delete through a link is blocked
def test_a_worktree_path_that_IS_a_link_still_blocks(tmp_path, make_dir_alias):
    """The half of the worktree case that must survive the narrowing.

    Removing trigger 1 must not remove coverage of the incident shape merely
    because the target happens to sit under `.claude/worktrees/`. The one
    trigger left is keyed on the target's own link-ness, which is orthogonal to
    where it lives — and this is the exact 2026-07-19 arrangement: a junction
    inside a worktree, pointing back into the primary clone.
    """
    real = tmp_path / "primary-clone-content"
    real.mkdir()
    (real / "important.txt").write_text("do not delete me", encoding="utf-8")
    target = tmp_path / ".claude" / "worktrees" / "linked-change"
    target.parent.mkdir(parents=True)
    make_dir_alias(target, real)

    r = _run({"tool_input": {"command": f"rm -rf {target}"}}, cwd=tmp_path)
    assert r.returncode == 2, r.stderr
    assert "symlink" in r.stderr or "junction" in r.stderr


# requirement: guard-hooks / A recursive delete through a link is blocked
def test_allows_a_clean_recursive_delete(tmp_path):
    target = tmp_path / "build-output"
    target.mkdir()
    (target / "artifact.txt").write_text("x", encoding="utf-8")
    r = _run({"tool_input": {"command": f"rm -rf {target}"}}, cwd=tmp_path)
    assert r.returncode == 0
    assert r.stderr.strip() == ""


def test_second_target_still_checked_after_an_earlier_allowed_one(tmp_path, make_dir_alias):
    # A command with two separate rm -rf invocations: the first targets an
    # ordinary directory (allowed), the second a link (blocked).
    # Guards that resolving/checking the first candidate can't short-circuit
    # the loop before the second, genuinely dangerous one is ever reached.
    #
    # The second target was a worktree path while that trigger existed; a link
    # is the shape the one remaining trigger fires on.
    ordinary = tmp_path / "build-output"
    ordinary.mkdir()
    real = tmp_path / "real-content"
    real.mkdir()
    target = tmp_path / "the-link"
    make_dir_alias(target, real)
    command = f"rm -rf {ordinary} && rm -rf {target}"
    r = _run({"tool_input": {"command": command}}, cwd=tmp_path)
    assert r.returncode == 2
    assert "block-unsafe-recursive-delete.py" in r.stderr


def test_allows_when_target_does_not_exist(tmp_path):
    target = tmp_path / "never-existed"
    r = _run({"tool_input": {"command": f"rm -rf {target}"}}, cwd=tmp_path)
    assert r.returncode == 0


def test_allows_a_commit_message_mentioning_rm_rf_as_prose(tmp_path):
    # Regression: this exact shape (a heredoc-wrapped commit message
    # describing this hook's own purpose) tripped the hook against itself --
    # "Remove-Item -Recurse" / "-Force" split across a line break inside the
    # heredoc body was misread as a real invocation, resolving to "/" and
    # blocking on the drive root's own junctions.
    command = """git commit -m "$(cat <<'EOF'
feat(hooks): block unsafe recursive+force delete

Prevents rm -rf / Remove-Item -Recurse
-Force from silently destroying files outside the intended target.
EOF
)\""""
    assert hook._extract_target_paths(command) == []
    r = _run({"tool_input": {"command": command}}, cwd=tmp_path)
    assert r.returncode == 0
    assert r.stderr.strip() == ""


def test_allows_non_destructive_command(tmp_path):
    r = _run({"tool_input": {"command": "git status"}}, cwd=tmp_path)
    assert r.returncode == 0
    assert r.stderr.strip() == ""


def test_there_is_no_escape_hatch(tmp_path, make_dir_alias):
    """`ALLOW_UNSAFE_RM` is gone, and nothing may resurrect it accidentally.

    The hatch was removed with the two broad triggers. It was unreachable in
    the position callers naturally used — a hook runs as its own process before
    the command's shell exists, so an inline `VAR=1 cmd` prefix never reached
    `os.environ` — and the attempt to make that spelling work opened five new
    destructive-allow paths, two critical (PR #231, closed).

    No hatch is needed now, PROVIDED the block message names a remedy that runs
    on the caller's platform. That proviso is load-bearing and was wrong in the
    first version of this change: "a plain non-recursive rm/Remove-Item" is
    correct for `rm` and fails under Windows PowerShell 5.1, where a bare
    `Remove-Item <junction>` prompts and the `-NonInteractive` PowerShell tool
    removes nothing. With no override, a caller who follows a broken remedy has
    nowhere to go -- which is issue #220's pathology.
    `test_the_block_message_names_a_remedy_that_works` is the counterpart that
    pins the remedy; this one pins only the hatch's absence, because an env-read
    hatch is exactly the kind of thing that gets added back "for convenience".

    Both the environment form and the inline-prefix form are checked.
    """
    real = tmp_path / "real-content"
    real.mkdir()
    target = tmp_path / "the-link"
    make_dir_alias(target, real)

    r = _run(
        {"tool_input": {"command": f"rm -rf {target}"}},
        cwd=tmp_path,
        env_extra={"ALLOW_UNSAFE_RM": "1"},
    )
    assert r.returncode == 2, "an exported ALLOW_UNSAFE_RM must no longer disarm the guard"

    r = _run(
        {"tool_input": {"command": f"ALLOW_UNSAFE_RM=1 rm -rf {target}"}},
        cwd=tmp_path,
    )
    assert r.returncode == 2, "an inline ALLOW_UNSAFE_RM prefix must not disarm the guard"

    assert "ALLOW_UNSAFE_RM" not in r.stderr, (
        "the block message must not advertise a hatch that no longer exists"
    )


def test_the_remedy_follows_the_callers_tool_not_the_platform(tmp_path, make_dir_alias):
    """A git-bash caller must be told `rm`, not `Remove-Item`. Issue #236.

    `sys.platform` is `win32` for this hook process whichever tool invoked it,
    and `hooks.json` routes BOTH its `Bash` and `PowerShell` matchers to the
    dispatcher that runs this hook. Branching the remedy on the platform
    therefore handed a git-bash caller who typed `rm -rf <link>` a
    `Remove-Item` command their shell does not have, and never named `rm
    <link>`, which works.

    Measured 2026-09-12 against a real `mklink /J` junction with a canary on
    the far side -- git-bash, GNU coreutils 8.32 on MINGW64_NT-10.0-26100,
    `sh .../bash_remedies.sh`:

        rm <j>              rc=0   link REMOVED       far side intact
        rmdir <j>           rc=1   link still there   far side intact
        cmd /c rmdir <j>    rc=0   link REMOVED       far side intact

    This asserts the ROUTING -- that each tool gets the text measured for its
    shell. `test_the_block_message_names_a_remedy_that_works` pins what those
    texts say. Both are needed: routing the right tool to wrong text, or the
    right text to the wrong tool, each leaves a caller stuck.
    """
    real = tmp_path / "real-content"
    real.mkdir()
    target = tmp_path / "the-link"
    make_dir_alias(target, real)
    command = f"rm -rf {target}"

    bash = _run({"tool_name": "Bash", "tool_input": {"command": command}}, cwd=tmp_path)
    assert bash.returncode == 2, bash.stderr
    assert "rm <link>" in bash.stderr, (
        f"the Bash tool must be told the remedy its shell has: {bash.stderr}"
    )
    assert "Remove-Item" not in bash.stderr, (
        "a git-bash caller must not be prescribed a PowerShell cmdlet"
    )

    ps = _run({"tool_name": "PowerShell", "tool_input": {"command": command}}, cwd=tmp_path)
    assert ps.returncode == 2, ps.stderr
    assert "Remove-Item -Recurse <link>" in ps.stderr, (
        f"the PowerShell tool must be told the unforced -Recurse form: {ps.stderr}"
    )
    assert "cmd /c rmdir <link>" in ps.stderr, "name the fallback that always works"

    # A redundant belt, kept deliberately -- the assertions above are the brace.
    #
    # This comment used to claim a collapse of both arms "would satisfy every
    # assertion above". That was reasoned, not run, and it is wrong. Measured by
    # collapsing `_remedy` each way against this test (`collapse.py`: patch the
    # hook, run this node, restore and verify sha256):
    #
    #   both arms -> _PS_REMEDY   caught by "rm <link>" in bash.stderr
    #   both arms -> _RM_REMEDY   caught by "Remove-Item -Recurse <link>" in ps.stderr
    #
    # Neither reaches this line, and the Bash arm's "Remove-Item" not-in check
    # catches the first collapse independently too. So this assertion has not
    # been shown to catch anything the others miss. It stays because a second
    # belt costs one line and the mutants it would catch are the ones nobody
    # thought of -- but the next reader should know it is redundant defence
    # rather than delete the assertions above believing this one covers them.
    assert bash.stderr != ps.stderr, (
        "the remedy must depend on the tool; identical text means it does not"
    )


def test_an_unknown_tool_falls_back_to_the_platform_remedy(tmp_path, make_dir_alias):
    """Absent or unrecognised `tool_name` reproduces the pre-#236 behaviour.

    Older payload shapes, this file's own other tests, and any future tool land
    here. The fallback must NOT be `rm`: `rm` is an alias for `Remove-Item` in
    PowerShell -- `(Get-Alias rm).Definition` prints `Remove-Item` in 5.1 and
    in pwsh 7 -- so a blind `rm <link>` is the bare `Remove-Item` that fails
    under `-NonInteractive` 5.1. Falling back to the platform reproduces
    behaviour that was never a dead end, because it names `cmd /c rmdir`.
    """
    real = tmp_path / "real-content"
    real.mkdir()
    target = tmp_path / "the-link"
    make_dir_alias(target, real)
    command = f"rm -rf {target}"

    absent = _run({"tool_input": {"command": command}}, cwd=tmp_path)
    unknown = _run(
        {"tool_name": "SomeFutureTool", "tool_input": {"command": command}}, cwd=tmp_path
    )
    for label, r in (("absent", absent), ("unknown", unknown)):
        assert r.returncode == 2, f"{label}: {r.stderr}"

    expected = "Remove-Item -Recurse <link>" if sys.platform == "win32" else "rm <link>"
    for label, r in (("absent", absent), ("unknown", unknown)):
        assert expected in r.stderr, (
            f"{label} tool_name must fall back to this platform's remedy: {r.stderr}"
        )


def test_the_block_message_names_a_remedy_that_works(tmp_path, make_dir_alias):
    """With no escape hatch, a wrong remedy leaves the caller with nowhere to go.

    That is not hypothetical. The first version of this shrink prescribed "a
    plain non-recursive rm/Remove-Item on just that entry" for both platforms.
    Measured `-NonInteractive` against a real junction:

        remedy                      WinPS 5.1   pwsh 7
        Remove-Item <j>             FAILS       works
        Remove-Item -Force <j>      FAILS       works
        Remove-Item -Recurse <j>    works       works
        cmd /c rmdir <j>            works       works

    `hooks.json` wires the `-NonInteractive` PowerShell tool to this hook's
    dispatcher, so the failing rows are a live path, and a blocked caller
    following the message got "Windows PowerShell is in NonInteractive mode"
    instead of a way forward -- issue #220's pathology, reintroduced by the
    change whose own body claimed to retire it.

    WHAT THIS TEST CAN AND CANNOT DO. It pins that the message names the
    remedy known to work on this platform, so deleting or rewording it goes
    red. It CANNOT prove a future wording actually runs -- that needs a real
    junction and a real shell, which is how the defect was found in the first
    place. Anyone editing the remedy re-measures it; this only stops the
    measured answer from silently disappearing.

    IT REACHES THE TEXT THROUGH THE FALLBACK. The payload below carries no
    `tool_name`, so `_remedy` takes its `sys.platform` branch (issue #236).
    That is deliberate -- it keeps this test about WHAT the remedy says, and
    leaves WHICH tool gets which text to
    `test_the_remedy_follows_the_callers_tool_not_the_platform`.
    """
    real = tmp_path / "real-content"
    real.mkdir()
    target = tmp_path / "the-link"
    make_dir_alias(target, real)

    r = _run({"tool_input": {"command": f"rm -rf {target}"}}, cwd=tmp_path)
    assert r.returncode == 2, r.stderr

    if sys.platform == "win32":
        # `-Recurse` WITHOUT `-Force`. Not a contradiction with the trigger:
        # the guard fires on recursive+FORCED, and the unforced form is what
        # drops a junction without prompting.
        assert "Remove-Item -Recurse <link>" in r.stderr, (
            "the PowerShell remedy must be the unforced -Recurse form, which is "
            f"the only Remove-Item spelling that works under 5.1: {r.stderr}"
        )
        # The remedy must not acquire `-Force`, which reintroduces the prompt.
        # Checked as the forced COMMAND rather than by looking for the token
        # near the remedy: the message says "WITHOUT -Force" on purpose, and an
        # earlier version of this assertion failed on that explanation.
        assert "Remove-Item -Recurse -Force <link>" not in r.stderr, (
            "the prescribed remedy must not be the forced form"
        )
        assert "cmd /c rmdir <link>" in r.stderr, "name the fallback that always works"
    else:
        assert "rm <link>" in r.stderr, (
            f"the POSIX remedy must name the plain non-recursive rm: {r.stderr}"
        )

    # Neither platform may be told to use a bare non-recursive Remove-Item,
    # which is the wording that failed.
    assert "non-recursive rm/Remove-Item" not in r.stderr


def test_blocks_a_delete_whose_target_is_itself_a_junction(tmp_path, make_dir_alias):
    """The shape the hook was written for, and the one it used to allow.

    `rm` from git-bash/MSYS recurses THROUGH a directory junction as though it
    were an ordinary directory, so `rm -rf <the junction>` deletes the real
    contents on the far side rather than removing the link. The guard resolved
    the target before looking at it, and `Path.resolve()` follows the reparse
    point — so by the time anything checked, the junction was gone from the path
    and what remained named the destination.

    Measured before the fix: this exact command exited 0. `rm -rf` on the
    junction's PARENT exited 2, because `_contains_symlink` walks inside the
    resolved directory and finds the link there. The guard blocked the distant
    shape and allowed the near one.
    """
    real = tmp_path / "real_payload"
    real.mkdir()
    (real / "work.txt").write_text("irreplaceable\n", encoding="utf-8")
    holder = tmp_path / "holder"
    holder.mkdir()
    link = holder / "alias"
    make_dir_alias(link, real)

    r = _run({"tool_input": {"command": f"rm -rf {link}"}}, cwd=tmp_path)
    assert r.returncode == 2, "deleting the junction itself must be blocked"
    assert "itself a symlink or directory junction" in r.stderr, (
        "the message must name the target-is-a-link case, not the contains-a-link "
        "one — they have different remedies"
    )
    assert real.joinpath("work.txt").exists(), "the fixture's real payload is untouched"


@pytest.mark.parametrize("suffix", ["", "/", "/.", "\\"])
def test_blocks_the_junction_target_however_the_path_is_spelled(tmp_path, suffix, make_dir_alias):
    """Trailing separators, and the reason this is a separate test.

    `os.path.islink` is an lstat, and POSIX lstat RESOLVES a trailing slash — so
    `islink('link/')` is False while `islink('link')` is True. That matters
    because the two spellings behave in opposite directions on POSIX: measured on
    GNU coreutils, `rm -rf link` unlinks the link and the far side survives,
    while `rm -rf link/` leaves the link and DELETES the far side's contents.

    Measured with GNU coreutils 9.7: `link` leaves the far side INTACT, `link/`
    and `link//` DESTROY it, and `link/.` is refused by rm itself ("refusing to
    remove '.' or '..' directory"). So only two of these four spellings are
    actually destructive — the `/.` cases are blocked conservatively, not
    because they would delete anything.

    The first version of this fix tested the unstripped path, so on POSIX it
    blocked the safe spelling and allowed the destructive one — a precise
    inversion, found by a reviewer who ran it under WSL. Windows was never
    affected, because `os.stat(..., follow_symlinks=False)` reads the reparse
    point through a trailing separator; that is exactly why a Windows-only run
    could not see it, and why this test is parametrized rather than written
    against one spelling.
    """
    real = tmp_path / "real_payload"
    real.mkdir()
    (real / "work.txt").write_text("irreplaceable\n", encoding="utf-8")
    holder = tmp_path / "holder"
    holder.mkdir()
    link = holder / "alias"
    make_dir_alias(link, real)

    r = _run({"tool_input": {"command": f'rm -rf "{link}{suffix}"'}}, cwd=tmp_path)
    assert r.returncode == 2, f"spelling {suffix!r} must still be blocked: {r.stderr}"


def test_a_link_that_is_not_a_directory_is_not_blocked(tmp_path):
    """The false positives the first version of this fix introduced.

    A DANGLING link points at nothing and a link to a FILE has no far side to
    recurse into, so neither can produce the incident — and this hook BLOCKS and
    ships to every consuming repo, so blocking them stops real work. Measured by
    a reviewer against the first version: `rm -rf ~/.config/nvim` where that is a
    dotfiles symlink, and `rm -rf node_modules/<pkg>` in a workspace, both hard-
    blocked. `_target_is_link` requires the target to resolve to a directory.
    """
    holder = tmp_path / "holder"
    holder.mkdir()

    # A DANGLING link, made without needing symlink privilege. `mklink /J`
    # against a missing target reports success and produces a junction that
    # resolves nowhere — `make_dir_alias` skips on exactly that condition,
    # because there it is an accident; here it is the fixture. On POSIX a
    # symlink to a missing path does the same thing.
    dangling = holder / "dangling"
    made = False
    try:
        dangling.symlink_to(tmp_path / "gone", target_is_directory=True)
        made = True
    except (OSError, NotImplementedError, AttributeError):
        if os.name == "nt":
            made = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(dangling), str(tmp_path / "gone")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            ).returncode == 0
    if not made:
        pytest.skip("no way to create a dangling link here")

    assert hook._is_link_like(str(dangling)), "the fixture must actually be a link"
    r = _run({"tool_input": {"command": f'rm -rf "{dangling}"'}}, cwd=tmp_path)
    assert r.returncode == 0, f"a dangling link points at nothing: {r.stderr}"

    # A link to a FILE, where the platform permits one. Same argument: no far
    # side to recurse into. Skipped rather than faked where symlink creation is
    # not permitted — `mklink /J` is directories-only, so there is no junction
    # equivalent of this shape.

def test_a_link_to_a_file_is_not_blocked(tmp_path):
    """The other half of the directory requirement, in its OWN test.

    It was a second half of the dangling-link test, after a bare `return` when
    symlink creation is not permitted — so on a default non-admin Windows
    account (`WinError 1314`) it never executed while the test reported PASSED,
    contributing to a "43 passed, 0 skipped" claim in which this case, the one
    the change headlines, had never run anywhere. A `pytest.skip` in the same
    place would have been visible but would also have discarded the dangling
    half's result, since a skip aborts the whole test. Two tests, two honest
    verdicts.

    The two halves also pin DIFFERENT things: the dangling one fails the
    directory check because the target is MISSING, this one because it is a
    FILE. An `os.stat`-based check that only tested existence would pass the
    first and fail this one.
    """
    real_file = tmp_path / "real.txt"
    real_file.write_text("x\n", encoding="utf-8")
    holder = tmp_path / "holder"
    holder.mkdir()
    file_link = holder / "filelink"
    try:
        file_link.symlink_to(real_file)
    except (OSError, NotImplementedError, AttributeError) as exc:
        pytest.skip(f"file symlink creation not permitted here: {exc}")

    assert hook._is_link_like(str(file_link)), "the fixture must actually be a link"
    r = _run({"tool_input": {"command": f'rm -rf "{file_link}"'}}, cwd=tmp_path)
    assert r.returncode == 0, f"a link to a FILE has no far side to recurse into: {r.stderr}"


@pytest.mark.parametrize("spelling", [
    "{p}/", "{p}//", "{p}/.", "{p}\\",
    # Added after review: the `/.` rule and the separator rule used to run
    # in SEQUENCE, so a separator AFTER the dot escaped both -- `link/.`
    # was recognised and `link/./` was not. TWO of these three discriminate
    # the fold: `{p}/./` and `{p}/./.` fail against the old ordering.
    # `{p}//.` passed under it as well (the `/.` strip left `P/`, and the
    # separator loop then ran and stripped it) and is kept as a plain
    # regression cell, not as evidence for the folding.
    "{p}/./", "{p}/./.", "{p}//.",
])
def test_the_trailing_separator_strip_is_what_sees_through_a_slash(tmp_path, spelling, monkeypatch, make_dir_alias):
    """The strip, isolated — and it can only be tested this way.

    On Windows the strip is a NO-OP: `os.stat(..., follow_symlinks=False)` reads
    the reparse point straight through a trailing separator, so
    `_is_link_like('link/')` is already True and removing the strip changes
    nothing. A mutant on it therefore SURVIVES on Windows however many junction
    fixtures you write — measured, on the batch that added it.

    On POSIX the strip is load-bearing, because `lstat` RESOLVES a trailing
    slash: `os.path.islink('link/')` is False while `os.path.islink('link')` is
    True. And `rm -rf link/` is the spelling that reaches through there.

    So this stubs `_is_link_like` with POSIX's slash-sensitive contract — true
    only for the exact path, false for any spelling carrying a trailing
    separator. That is not a mock of convenience: it is the one behaviour that
    differs between the platforms, and stating it explicitly is what lets a
    Windows machine test the POSIX-only code path at all. CLAUDE.md's warning
    that platform-divergent code is only exercised on the machine you are on is
    the reason this exists.
    """
    real = tmp_path / "real_payload"
    real.mkdir()
    holder = tmp_path / "holder"
    holder.mkdir()
    link = holder / "alias"
    make_dir_alias(link, real)

    exact = str(link)
    monkeypatch.setattr(hook, "_is_link_like", lambda p: p == exact)

    spelled = spelling.format(p=exact)
    assert hook._target_is_link(spelled), (
        f"{spelled!r} must still be recognised as targeting the link; without the "
        "trailing-separator strip this is the destructive POSIX spelling going silent"
    )
    # A weak control, and worth labelling as such rather than over-claiming. It
    # feeds a DIFFERENT input, so it catches a stub that answers True for
    # everything -- and nothing else. A reviewer replayed candidate wrong strips
    # against these assertions: front-stripping and off-by-one are caught, but
    # `os.path.dirname` (the textbook over-broad strip) passes this control
    # cleanly. What catches `dirname` is
    # `test_a_target_reached_through_a_link_is_still_allowed`, in the other
    # direction entirely.
    assert not hook._target_is_link(str(holder))


def test_a_path_whose_own_lstat_fails_blocks_rather_than_allowing(tmp_path, monkeypatch):
    """The Critical from round three: an UNREADABLE LINK, not an unreadable far
    side.

    `_is_link_like` used to swallow every probe error into False, so a link whose
    own `lstat` fails scored as "not a link" and `_target_is_link` returned False
    before the conservative far-side gate was ever reached. Measured on both
    platforms against a real junction and a real symlink whose parent denies
    traverse: rc=0, empty stderr — byte-identical to the guard having examined
    the command and approved it. The previous round installed the right policy
    one gate too far downstream to enforce itself.

    BOTH PROBES ARE DENIED, and the assertion is on IDENTITY with the sentinel.
    An earlier version stubbed only `os.lstat` and asserted `is True`, which
    reviewers showed encoded a filesystem state that cannot exist — `lstat`
    failing with EACCES while `stat` answers ENOENT for the same path. Real
    filesystems answer both calls the same way. Under a consistent stub that
    version's routing mutant SURVIVED, because a truthy sentinel falls through to
    `_far_side_is_a_directory`, which reaches the same verdict by another route.

    Asserting identity fixes that without the impossible fixture: with the
    routing branch removed the fall-through returns `_UNDETERMINED_FAR_SIDE_BLOCKS`,
    which is `True` and is NOT the sentinel, so the assertion still fails. With
    the sentinel collapsed to False it returns False. Only routing the
    undetermined verdict returns the sentinel itself.

    The identity also matters to `main`: the sentinel is what selects the
    "could not examine this path" message over the "this is a junction" one, and
    those assert different things.
    """
    def deny(path, *a, **kw):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(hook.os, "lstat", deny)
    monkeypatch.setattr(hook.os, "stat", deny)
    assert hook._target_is_link(str(tmp_path / "gone")) is hook._LINK_UNDETERMINED, (
        "a path whose link-ness cannot be determined must return the sentinel, so "
        "it BLOCKS and says so honestly; False here is the exit-0-with-empty-stderr "
        "that reads as an approval, and True claims a junction nobody confirmed"
    )


def test_an_unreadable_far_side_blocks_rather_than_allowing(tmp_path, monkeypatch):
    """"Could not tell" must not become "allow" — the policy, pinned.

    `os.path.isdir` was the first spelling of this check and it swallows every
    error into False, so "the far side is a file" and "the far side could not be
    read" became the same answer, and the second one silently ALLOWED. A
    reviewer measured the consequence: a symlink to a directory under a mode-000
    parent was BLOCKED before the directory check existed and ALLOWED after it —
    a coverage regression introduced by the check meant to REDUCE false
    positives. A junction into a clone whose far side cannot be stat'd is
    exactly the shape this hook exists for.

    Stubbing `os.stat` rather than chmod-ing a real directory: an unreadable
    directory is trivial to make on POSIX and awkward on Windows (it needs
    `icacls` and an ACL that the test then has to unwind), so a real fixture
    would run on one platform and skip on the other — and this policy is
    platform-independent. The stub raises exactly what an unreadable parent
    raises.
    """
    def deny(path, *a, **kw):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(hook.os, "stat", deny)
    assert hook._far_side_is_a_directory(str(tmp_path)) is True, (
        "an unreadable far side must be treated as a directory and BLOCK; "
        "returning False here is the regression that allows the delete"
    )

    # The control: a MISSING target is a determinate answer, not an undetermined
    # one, and must still allow — a dangling link cannot destroy what is not
    # there. Without this, `return True` unconditionally would pass the
    # assertion above.
    def missing(path, *a, **kw):
        raise FileNotFoundError(2, "No such file or directory", str(path))

    monkeypatch.setattr(hook.os, "stat", missing)
    assert hook._far_side_is_a_directory(str(tmp_path)) is False, (
        "a missing target is a real allow, not an unknown"
    )


@pytest.mark.parametrize("target", ["dist/*", "node_modules/*", "build/*.log", "a?b", "out 2>&1"])
def test_a_glob_or_redirection_token_is_not_treated_as_undetermined(tmp_path, target):
    """The regression the tri-state introduced, and the reason it needs three
    error classes rather than two.

    On Windows `os.lstat` raises `OSError(EINVAL)` for a path containing `*`,
    `?`, `<` or `>`, because those cannot name an NTFS file. The first tri-state
    split routed every non-ENOENT `OSError` to "undetermined", so 7 of 16
    everyday commands began to BLOCK — `rm -rf dist/*` among them — with a
    message asserting the target was a junction. This hook ships to four repos
    and the launcher runs `--permission-mode auto`, where the hooks are the
    safety layer, so that made `rm -rf dist/*` unrunnable.

    A string that cannot NAME a file is a determinate "not a link". Only a read
    failure on a nameable path is an unknown.
    """
    (tmp_path / "dist").mkdir()
    r = _run({"tool_input": {"command": f"rm -rf {tmp_path / target}"}}, cwd=tmp_path)
    assert r.returncode == 0, f"an ordinary command must not block: {r.stderr[:300]}"


def test_an_unreadable_target_says_it_could_not_examine_the_path(tmp_path, monkeypatch, make_dir_alias):
    """The block message must not assert what the code did not determine.

    The undetermined branch reused the confirmed-link text, so a path the hook
    could not READ was told it "is itself a symlink or directory junction" and
    to "remove the link itself instead" — an assertion never made and advice that
    cannot be followed. A correct fail-closed policy explained wrongly is how a
    real block gets dismissed as a known-bogus one, which costs exactly what the
    policy buys.
    """
    real = tmp_path / "real"
    real.mkdir()
    holder = tmp_path / "holder"
    holder.mkdir()
    link = holder / "alias"
    make_dir_alias(link, real)

    confirmed = _run({"tool_input": {"command": f'rm -rf "{link}"'}}, cwd=tmp_path)
    assert confirmed.returncode == 2
    assert "is itself a symlink or directory junction" in confirmed.stderr

    def deny(path, *a, **kw):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(hook.os, "lstat", deny)
    monkeypatch.setattr(hook.os, "stat", deny)
    verdict = hook._target_is_link(str(link))
    assert verdict is hook._LINK_UNDETERMINED, (
        "an unreadable path must be distinguishable from a confirmed link, or the "
        "two cannot carry different messages"
    )


def test_a_decided_block_survives_a_failed_write_to_stderr(tmp_path, monkeypatch, capsys, make_dir_alias):
    """The `_Blocked` refactor, pinned — it had no test.

    The block sites once sat inside `except OSError: continue`, so a
    `BrokenPipeError` writing the message skipped the `return 2`, continued the
    loop, and fell through to `return 0`: a decided BLOCK became a clean ALLOW.
    The commit that fixed it measured the defect by injection and pinned it with
    nothing, so re-nesting the prints passed the whole suite.

    Drives `main()` in-process because the failure is in the write itself, which
    a subprocess harness cannot inject.

    Uses a link as the fixture because that is the only shape that blocks now;
    it was a worktree path while that trigger existed.
    """
    real = tmp_path / "real-content"
    real.mkdir()
    target = tmp_path / "the-link"
    make_dir_alias(target, real)
    payload = json.dumps({"tool_input": {"command": f"rm -rf {target}"}, "cwd": str(tmp_path)})

    class _BrokenStderr:
        def write(self, *_a, **_kw):
            raise BrokenPipeError(32, "Broken pipe")

        def flush(self):
            pass

    monkeypatch.setattr(hook.sys, "stdin", io.StringIO(payload))
    monkeypatch.setattr(hook.sys, "stderr", _BrokenStderr())
    monkeypatch.delenv("ALLOW_UNSAFE_RM", raising=False)

    with pytest.raises(BrokenPipeError):
        hook.main()


def test_an_embedded_null_in_the_path_does_not_crash_the_hook(tmp_path):
    """A regression this fix introduced and a reviewer caught.

    `os.stat` raises `ValueError` — not `OSError` — for an embedded null
    (`stat: embedded null character in path`), and the command arrives as JSON
    on stdin, so a null is trivially reachable. `os.path.islink` catches it
    internally, which is why the old code never met it: the new check was the
    first to hand a raw unresolved path to `os.stat`.

    Measured against the previous commit: `rm -rf <worktree>/x\\0y` went from
    exit 2 (an unconditional block) to exit 1 (an uncaught raise). The
    dispatcher fails that open into `permissionDecision: "ask"`, so it is not a
    silent allow — but a hard block became a prompt, and in an unattended
    multi-lite run nobody is at the prompt.
    """
    target = tmp_path / ".claude" / "worktrees" / "some-change"
    target.mkdir(parents=True)
    r = _run({"tool_input": {"command": f"rm -rf {target}\x00y"}}, cwd=tmp_path)
    assert r.returncode == 2, (
        f"the worktree block must survive a null in the path, not raise: "
        f"rc={r.returncode} stderr={r.stderr[:200]}"
    )


def test_a_target_reached_through_a_link_is_still_allowed(tmp_path, make_dir_alias):
    """The negative case that actually guards trigger 0, replacing a weaker one.

    An earlier version of this test just deleted an ordinary nested directory —
    which `test_allows_a_clean_recursive_delete` already does, more strictly,
    since it also asserts stderr is empty. It claimed to defend against an
    over-broad check invisible to every block-case test; that was not true, and
    the pre-existing test would have caught the same over-broad versions.

    This is the case neither covers: the TARGET is an ordinary directory that
    happens to sit BEHIND a link. Deleting it recurses through nothing — the
    link is above it, not below — so it must pass. macOS `/tmp` being a symlink
    to `/private/tmp` makes this an everyday shape, not a contrived one, and a
    check keyed on any ancestor's link-ness rather than the target's own would
    block every delete under it.
    """
    real = tmp_path / "real_payload"
    (real / "inner").mkdir(parents=True)
    (real / "inner" / "artifact.txt").write_text("x\n", encoding="utf-8")
    holder = tmp_path / "holder"
    holder.mkdir()
    link = holder / "alias"
    make_dir_alias(link, real)

    r = _run({"tool_input": {"command": f'rm -rf "{link}/inner"'}}, cwd=tmp_path)
    assert r.returncode == 0, (
        f"the target is behind the link, not the link itself: {r.stderr}"
    )


def test_malformed_stdin_does_not_block(tmp_path):
    r = subprocess.run(
        [sys.executable, str(_HOOK)],
        input="not json", capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(tmp_path),
    )
    assert r.returncode == 0


# --------------------------------------------------------------------------- #
# Heredoc-body blanking: same result as the single regex it replaced, linear time
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("command, expected", [
    ("cat <<'EOF'\nrm -rf x\nEOF\nls", "cat HEREDOC\nls"),
    # An unterminated operator is skipped; a later terminated one still blanks.
    ("cat <<A\nx\ncat <<B\nrm -rf /\nB", "cat <<A\nx\ncat HEREDOC"),
    # A terminator needs a line break of its own: `<<A\nA` is not a heredoc.
    ("<<A\nA", "<<A\nA"),
    ("<<A\n\nA", "HEREDOC"),
    # ...and the delimiter must open a line: `x A` is not a terminator.
    ("<<A\nx A\nq", "<<A\nx A\nq"),
    # The delimiter must end at a word boundary: `AB` does not terminate `A`.
    ("<<A\nx\nAB\nA\nz", "HEREDOC\nz"),
    ("<<A\nx\nA)\nz", "HEREDOC)\nz"),
    ("<<A\n\n\n  A tail", "HEREDOC tail"),
    ("a <<A\nx\n<<B\ny\nA\nB\nB", "a HEREDOC\nB\nB"),
    ("<<A\r\nx\r\nA\r\nq", "HEREDOC\r\nq"),
    ("<<-A\nx\n\tA\nq", "HEREDOC\nq"),
    ("echo $((1 << n))\nx\nn", "echo $((1 << n))\nx\nn"),
])
def test_heredoc_body_blanking_keeps_its_single_pattern_behaviour(command, expected):
    assert hook._strip_non_command_text(command) == expected


def test_heredoc_body_blanking_and_the_hook_stay_fast_on_hostile_input(tmp_path):
    import time

    # The hook timeout is 15 s and a killed hook lets the command through, so a
    # slow input is a bypass. Measured on main (Windows, Git Bash): 40-50 s.
    for command in (
        "cat <<A\n" * 25000,                                   # 200 KB, unterminated
        ("cat <<A\n" * 60000)[:400000],                        # 400 KB
        "".join(f"cat <<A{i}\n" for i in range(25000)),        # distinct delimiters
        "cat <<A\nx\nA\n" * 30000,                             # all terminated
        "<<A\n" + " " * 100000 + ";",                          # long whitespace run, no word
        "<<A\n" + "\n" * 100000 + ";",
    ):
        started = time.perf_counter()
        hook._strip_non_command_text(command)
        assert time.perf_counter() - started < budget(2.0), len(command)

    started = time.perf_counter()
    r = _run({"tool_input": {"command": "cat <<A\n" * 25000}}, cwd=tmp_path)
    assert time.perf_counter() - started < budget(8.0)
    assert r.returncode == 0


def test_a_delete_after_a_wall_of_unterminated_heredocs_is_still_seen():
    # No cap: a long run of operators must not hide what follows it.
    command = "cat <<A\n" * 5000 + "rm -rf target"
    assert hook._extract_target_paths(command) == ["target"]


# --------------------------------------------------------------------------- #
# Tokenizing: shlex is quadratic in a token's length, so a segment is bounded
# --------------------------------------------------------------------------- #

def test_a_segment_at_the_cap_is_tokenized_exactly_as_shlex_does():
    word = "a" * 60000
    unexamined: list[str] = []
    assert hook._extract_target_paths(f"rm -rf {word}", unexamined) == [word]
    assert unexamined == []


@pytest.mark.parametrize("command", [
    "rm -rf " + "a" * 70000,
    "rm " + "-" + "r" * 70000,
    "Remove-Item -Path " + "a" * 70000 + " -Recurse -Force",
    'r""m -rf ' + "a" * 70000,                    # posix shlex joins this into `rm`
    "r\\m -rf " + "a" * 70000,
    "C:\\bin\\rm -R " + "a" * 70000,
    '"C:\\bin\\rm" -"r"f ' + "a" * 70000,         # each word needs a different reading of the quotes
    "'x\\'r\"m\" -rf " + "a" * 70000,
    "'C:\\bin\\rm' -'r'f " + "a" * 70000,
    "C:\\bin'\\'r\\m -rf " + "a" * 70000,         # a quoted backslash is the path separator
    "rm 'x'-rf " + "a" * 70000,                   # posix=False ends a token at the closing quote
    "C:\\bin\\\\r\"\"m -\"r\"f " + "a" * 70000,       # quotes and a path separator in one token
    "/bin/rm -fr '" + "a b " * 20000 + "'",
], ids=lambda c: f"{c[:14]!r}-{len(c)}")
def test_a_long_segment_that_may_be_a_recursive_delete_blocks(command, tmp_path):
    r = _run({"tool_input": {"command": command}}, cwd=tmp_path)
    assert r.returncode == 2
    assert "block-unsafe-recursive-delete.py" in r.stderr
    assert "over 65536 characters" in r.stderr


def test_the_superset_check_covers_every_spelling_the_tokenizer_acts_on():
    import random

    # Whatever shlex would read as a recursive delete, the linear check must flag,
    # however the quotes and backslashes are spread over the words.
    rng = random.Random(7)
    bases = [["rm", "-rf", "x"], ["rm", "-r", "-f", "x"], ["/bin/rm", "-Rf", "x"], ["C:\\bin\\rm", "-rf", "x"],
             ["Remove-Item", "-Recurse", "-Force", "x"], ["ri", "-Path", "x", "-Recurse", "-Force"],
             ["rmdir", "--recursive", "--force", "x"]]

    def obfuscate(word):
        out = []
        for ch in word:
            roll = rng.random()
            if roll < 0.12:
                out.append(rng.choice(["''", '""']))
            elif roll < 0.2:
                out.append("\\")
            elif roll < 0.26:
                out.append(rng.choice(["'", '"']) + ch + rng.choice(["'", '"']))
                continue
            out.append(ch)
        return "".join(out)

    found = 0
    for _ in range(4000):
        words = [obfuscate(w) if rng.random() < 0.7 else w for w in rng.choice(bases)]
        command = rng.choice([" ", "  ", "\t"]).join(words)
        if hook._extract_target_paths(command):
            found += 1
            assert hook._could_be_recursive_delete(command), command
    assert found > 500  # the generator really does produce deletes


def test_many_short_segments_are_all_examined():
    unexamined: list[str] = []
    targets = hook._extract_target_paths("rm -rf a; " * 40000 + "rm -rf last", unexamined)
    assert unexamined == []
    assert targets == ["a", "last"]


def test_the_squared_length_budget_stops_many_long_segments_adding_up():
    segment = "rm -rf " + "a" * 60000
    unexamined: list[str] = []
    hook._extract_target_paths(";".join([segment] * 6), unexamined)
    assert len(unexamined) == 2


def test_a_short_delete_after_the_budget_is_spent_is_still_examined():
    segment = "rm -rf " + "a" * 60000
    unexamined: list[str] = []
    targets = hook._extract_target_paths(";".join([segment] * 6) + "; rm -rf small", unexamined)
    assert "small" in targets
    assert len(unexamined) == 2


@pytest.mark.parametrize("command", [
    "echo " + "a" * 400000,
    "a" * 400000,
    "git commit -m '" + "word " * 80000 + "'",
    "ls -la " + "-r" * 100000,                    # a dash word with an r, but no rm
    "rm" + "a" * 100000 + " -rf x",               # not an alias word
    "<<" * 200000,
    "a=" * 200000,
    "`" * 400000,
], ids=lambda c: f"{c[:14]!r}-{len(c)}")
def test_a_long_segment_that_is_not_a_delete_is_allowed(command, tmp_path):
    assert hook._could_be_recursive_delete(command) is False
    r = _run({"tool_input": {"command": command}}, cwd=tmp_path)
    assert r.returncode == 0


def test_hostile_long_words_are_fast(tmp_path):
    import time

    # Measured on main (Windows, Git Bash): 22 s for `rm -rf ` plus 800 KB of
    # `a`, 22 s for 400000 `<<`, 4-5 s for a 400 KB word.
    for command in (
        "rm -rf " + "a" * 800000,
        "<<" * 400000,
        "a" * 400000,
        "rm -rf '" + "a b " * 100000 + "'",
        "\\" * 400000,
        "rm -rf " + "a/" * 300000,
    ):
        started = time.perf_counter()
        _run({"tool_input": {"command": command}}, cwd=tmp_path)
        assert time.perf_counter() - started < budget(8.0), command[:30]
