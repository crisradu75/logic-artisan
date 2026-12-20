"""Run git or gh for the plugin's shipped scripts: the one place that starts them.

Every shipped script other than the guard hooks starts git and gh through `run()` here, so the
choices that used to differ per script are made once:

- **A timeout is required.** There is no default, so each call site states its bound, and a hung
  git or gh (a credential prompt nobody answers, a stalled remote) ends with
  `subprocess.TimeoutExpired` instead of leaving the calling skill waiting.
- **The directory is required.** `cwd` has no default and an empty value is refused, so no call
  quietly runs in whatever directory the process happens to be in. A caller whose repo is the
  process working directory by design passes `Path.cwd()` itself.
- **Output is captured and decoded as UTF-8 with `errors="replace"`,** never with the ambient
  locale, which on Windows raises in subprocess's reader thread and leaves `stdout` as None.
- **No program is looked up in the working directory.** On Windows both a bare-name start and
  `shutil.which` search the working directory before PATH, so a `git.exe`, `gh.cmd` or
  `openspec.cmd` committed at a repo's root would run in place of the real tool. Importing this
  module sets `NoDefaultCurrentDirectoryInExePath=1` in the process environment, which stops
  Windows doing that for every bare-name start in the process, `run()`'s and the caller's own,
  and the programs started inherit it. It does not cover a relative entry in PATH itself (`.`
  or an empty entry), which a bare-name start still searches.
  `shutil.which` honours that variable only from Python 3.12, so a script that needs a full path
  calls `find_program`, which reads PATH's absolute entries only, on every version.
- **git starts by its bare name; gh is looked up with `find_program`.** git keeps its bare name,
  which finds only a `git.exe` and never a `git.cmd`, as every git call did before this module.
  gh is often a `.cmd` shim, which a bare name does not find, so `_find_gh` takes its full path
  from `find_program`, which applies PATHEXT itself.

`run()` does not decide what a failure means. `OSError` (git or gh missing, an unusable directory,
an argument a `gh.cmd` shim would hand to cmd.exe as syntax: `cmd_shim_refusal`)
and `subprocess.TimeoutExpired` propagate unchanged, and each script maps them to its own exit code
and message. A programming mistake (an unknown tool, no directory, no positive timeout) raises
`ValueError`.

Load it by path: a script in another skill puts this folder on `sys.path` from its own
`__file__`, with bytecode writing off, so it works under `python -I` and writes nothing into an
installed plugin. Standard library only.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Mapping, Sequence

TOOLS = ("git", "gh")

# Windows reads this from the starting process's own environment, not from a child's `env=`, so
# setting it here covers every start in the process. "1", not "": Python drops an empty value.
if os.name == "nt":
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"


class RootNotFound(RuntimeError):
    """git could not name the repository root; the message carries git's reason."""


def find_program(name: str) -> str | None:
    """`name`'s full path from PATH's absolute entries, with PATHEXT on Windows, or None.

    Not `shutil.which`, which on Windows before Python 3.12 looks in the working directory before
    PATH whatever the environment says. Relative PATH entries are skipped for the same reason.
    """
    exts = [""]
    if os.name == "nt":
        exts = [e for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        entry = entry.strip('"')
        if not os.path.isabs(entry):
            continue
        for ext in exts:
            candidate = os.path.join(entry, name + ext)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None


# Windows starts a `.cmd` or `.bat` file through cmd.exe, which reads these characters in an
# argument as its own syntax even where Python quoted it: `x&calc` runs calc. A branch name may
# hold most of them, and some arguments come from GitHub (another person's branch).
_CMD_SYNTAX = frozenset('&|<>^%!"\r\n')


def cmd_shim_refusal(program: str, args: Sequence[str]) -> str | None:
    """Why `program` must not start with `args`, or None when it may.

    Refuses when `program` is a `.cmd` or `.bat` file and an argument holds a character cmd.exe
    reads as syntax. The caller reports the refusal as a call that could not run, never as success.
    """
    if os.path.splitext(str(program))[1].lower() not in (".cmd", ".bat"):
        return None
    for arg in args:
        found = _CMD_SYNTAX.intersection(str(arg))
        if found:
            return (f"refused to start {os.path.basename(str(program))}: the argument {str(arg)!r} holds "
                    f"{''.join(sorted(found))!r}, which cmd.exe would run as a command, not pass as text")
    return None


def _find_gh() -> str:
    """gh's full path from `find_program`. Raises `FileNotFoundError` when PATH has none."""
    found = find_program("gh")
    if found is None:
        raise FileNotFoundError("gh was not found in any absolute directory on PATH")
    return found


def run(
    tool: str,
    args: Sequence[str],
    *,
    cwd: Path | str,
    timeout: float,
    via_c_flag: bool = False,
    env: Mapping[str, str] | None = None,
    input: str | None = None,  # noqa: A002 - subprocess's own name for it
) -> subprocess.CompletedProcess[str]:
    """Run `tool args` in `cwd` and return the finished process with its output captured.

    `via_c_flag=True` (git only) hands `cwd` to git as `-C <cwd>` instead of starting the child
    there, so a directory that does not exist comes back as git's own non-zero exit rather than
    an `OSError`. The child then keeps this process's working directory, which git ignores.

    Raises `ValueError` on misuse, and lets `OSError` and `subprocess.TimeoutExpired` through.
    """
    if tool not in TOOLS:
        raise ValueError(f"_proc.run: {tool!r} is not one of {', '.join(TOOLS)}")
    if cwd is None or str(cwd) == "":
        raise ValueError(f"_proc.run: no directory given for '{tool} {' '.join(args)}'; "
                         "pass the repo root, never rely on the working directory")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not timeout > 0:
        raise ValueError(f"_proc.run: timeout must be a positive number of seconds, got {timeout!r}")
    if via_c_flag and tool != "git":
        raise ValueError("_proc.run: via_c_flag is for git only")
    argv = [_find_gh() if tool == "gh" else tool]
    if via_c_flag:
        argv += ["-C", str(cwd)]
    argv += list(args)
    refused = cmd_shim_refusal(argv[0], argv[1:])
    if refused:
        raise OSError(refused)
    return subprocess.run(
        argv,
        cwd=None if via_c_flag else cwd,
        input=input,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=None if env is None else dict(env),
    )


def toplevel(start: Path | str, *, timeout: float) -> Path:
    """The root of the repository `start` is in, from `git rev-parse --show-toplevel`.

    Raises `RootNotFound`, naming `start` and git's reason, when git cannot answer: not a
    repository, dubious ownership, git missing, or no answer within `timeout`. It never returns
    `start` or the working directory as a guess.
    """
    where = os.path.abspath(str(start)) if str(start) else str(start)
    try:
        out = run("git", ["rev-parse", "--show-toplevel"], cwd=start, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RootNotFound(f"git rev-parse --show-toplevel did not finish in {timeout}s in {where}") from None
    except OSError as exc:
        raise RootNotFound(f"git rev-parse --show-toplevel could not run in {where} ({exc})") from None
    root = out.stdout.strip()
    if out.returncode == 0 and root:
        return Path(root)
    said = " ".join(out.stderr.split())
    raise RootNotFound(
        f"git could not find the repository root from {where} (exit {out.returncode})"
        + (f": {said}" if said else "")
    )
