#!/usr/bin/env python3
"""Record, and compare, the plugin version that last set a repo up: ``cla.io/setup-stamp.json``.

    python3 "${CLAUDE_PLUGIN_ROOT}/skills/cla-setup/scripts/setup_stamp.py" write --root "$ROOT"
    python3 "${CLAUDE_PLUGIN_ROOT}/skills/cla-setup/scripts/setup_stamp.py" check --root "$ROOT"

``write`` is /cla:cla-setup item 7b, run after item 7a. It writes only when the repo's
``.claude/rules/cla-economy.md`` and ``.claude/cla-orchestration.md`` both hold the running
plugin's text (``render_economy_rules.FILES``, carriage returns dropped), so a run whose item 7a
printed ``NOT written`` leaves an old stamp old and the chains keep warning. ``check`` is run by the chains' shared Bootstrap and by spec-to-pr's
start step, which warn on exit 1 and never stop the run. With a stamp that is current or ahead,
``check`` also exits 1 (``setup incomplete``) when either rules file is missing: it reads their
presence only, never their text, so it needs no other script.

THE RUNNING VERSION is the ``version`` of ``.claude-plugin/plugin.json`` in this script's own
plugin tree, found from the script's path, so it is never typed. It must be dot-separated
numbers (``2.7.0``); anything else, or a manifest that cannot be read, means nothing can be
compared: ``check`` exits 2 and ``write`` writes nothing (exit 1).

THE STAMP holds fixed bytes, LF endings and no time, so a re-run on the same version leaves it
byte-identical::

    {
      "written_by": "/cla:cla-setup",
      "plugin_version": "2.7.0"
    }

A copy that differs only by carriage returns (a CRLF checkout) counts as unchanged.

STALE means missing, unreadable (not a regular file, a symbolic link, a ``cla.io/`` that resolves
outside the repo, not JSON, or no dot-separated ``plugin_version``) or older than the running version. Versions compare number by
number, a missing part counting as 0 (``2.7`` equals ``2.7.0``). A newer stamp is ``ahead``: not
stale, because a newer plugin wrote the copies; ``write`` still replaces it with the running
version, because this run's copies are the running plugin's.

SYMBOLIC LINKS. A link at ``cla.io/`` or at the stamp is refused by ``write`` and nothing is
written through or over it, as ``render_economy_rules.py`` does for ``.claude/``; ``check`` reads
a linked stamp as unreadable, so the warning names it. A ``cla.io/`` that resolves anywhere but
inside the repo (a Windows junction, which is not a symbolic link to ``os.lstat``) is treated the
same way by both.

THE WRITE goes to a new, uniquely named temporary file in ``cla.io/``, which then replaces the
stamp in one step (``os.replace``); on any failure the temporary file is removed, or the report
names it when it cannot be, and an existing stamp is left whole. ``cla.io/`` is created when
absent (item 1 normally made it).

OUTPUT, one line on stdout.
  check:  ``setup stamp current: ...`` | ``setup stamp ahead: ...`` (exit 0)
          ``setup stamp stale: ...; run /cla:cla-setup`` | ``setup stamp missing: ...; run
          /cla:cla-setup`` | ``setup stamp unreadable: ...; run /cla:cla-setup`` (exit 1; for a
          link or junction ``write`` refuses, ``...; remove the link at <path> first, then run
          /cla:cla-setup``)
          ``setup incomplete: <rules file> missing or empty, ...; run /cla:cla-setup`` (exit 1,
          with a stamp that is current or ahead)
          ``setup stamp not checked: <reason>`` (exit 2)
  write:  ``cla.io/setup-stamp.json: created ...`` | ``unchanged ...`` | ``refreshed ...`` (it was
          stale, naming the old state and the new version) | ``replaced ...`` (it was newer, or
          hand-edited) (exit 0); ``cla.io/setup-stamp.json: NOT written, <reason>`` (exit 1)

EXIT CODES: 0 as above; 1 = stale (check) or NOT written (write); 2 = could not check (check) or
usage (a bad or missing argument).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

# The sibling render_economy_rules.py is loaded by path, so `python -I` works; it is only read for
# its render, and no bytecode lands in the installed plugin.
sys.dont_write_bytecode = True
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
# Imported when `write` needs it, so a missing or broken sibling cannot crash `check`.
render_economy_rules = None

PLUGIN_JSON = Path(__file__).resolve().parents[3] / ".claude-plugin" / "plugin.json"
STAMP = Path("cla.io") / "setup-stamp.json"
LABEL = "cla.io/setup-stamp.json"
_VERSION = re.compile(r"\d+(\.\d+)*")
_RERUN = "run /cla:cla-setup"
# The two files item 7a writes, as `render_economy_rules.py` names them. Spelled here so that
# `check` needs no import of that script, which a broken install may lack.
_RULES_FILES = (".claude/rules/cla-economy.md", ".claude/cla-orchestration.md")


class Problem(Exception):
    pass


def _parse(text: object) -> tuple[int, ...] | None:
    if not isinstance(text, str) or len(text) > 64 or not _VERSION.fullmatch(text):
        return None
    return tuple(int(p) for p in text.split("."))


def _cmp(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    n = max(len(a), len(b))
    a, b = a + (0,) * (n - len(a)), b + (0,) * (n - len(b))
    return (a > b) - (a < b)


def running_version(manifest: Path | None = None) -> tuple[str, tuple[int, ...]]:
    """The running plugin's version. Raises Problem when it cannot be read."""
    path = PLUGIN_JSON if manifest is None else manifest
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Problem(f"the plugin manifest {path.as_posix()} is missing") from None
    except (OSError, ValueError, RecursionError) as exc:  # decode errors are ValueErrors
        raise Problem(f"the plugin manifest {path.as_posix()} cannot be read ({exc})") from None
    version = data.get("version") if isinstance(data, dict) else None
    parsed = _parse(version)
    if parsed is None:
        raise Problem(f"the plugin manifest {path.as_posix()} has no dot-separated version (found {version!r})")
    return version, parsed


def render(version: str) -> bytes:
    return (json.dumps({"written_by": "/cla:cla-setup", "plugin_version": version}, indent=2) + "\n").encode("utf-8")


_OUTSIDE = "cla.io/ resolves outside the repo (a link or junction)"
_FOLDER_LINK = "cla.io/ is a symbolic link"
_STAMP_LINK = "it is a symbolic link"
# `write` refuses each of these, so a bare "run /cla:cla-setup" would fail: name the link to remove.
_REMOVE_FIRST = {
    _OUTSIDE: f"remove the link at cla.io/ first, then {_RERUN}",
    _FOLDER_LINK: f"remove the link at cla.io/ first, then {_RERUN}",
    _STAMP_LINK: f"remove the link at {LABEL} first, then {_RERUN}",
}


def _folder_resolves_outside(root: Path) -> bool:
    """True when an existing ``cla.io/`` resolves anywhere but ``<repo>/cla.io``.

    A Windows junction is not a symbolic link to ``os.lstat``/``is_symlink()``, so only the
    resolved path catches it.
    """
    expected = os.path.normcase(os.path.join(os.path.realpath(root), STAMP.parent.name))
    return os.path.normcase(os.path.realpath(root / STAMP.parent)) != expected


def read_stamp(root: Path) -> tuple[str, str | None, tuple[int, ...] | None, bytes | None]:
    """(state, version text, parsed version, raw bytes); state is ``missing``, ``unreadable: <why>`` or ``ok``."""
    target = root / STAMP
    # os.lstat, not Path.exists/is_symlink: those return False on a permission error, which would
    # report a stamp that cannot be looked at as missing.
    try:
        if stat.S_ISLNK(os.lstat(root / STAMP.parent).st_mode):
            return f"unreadable: {_FOLDER_LINK}", None, None, None
        if _folder_resolves_outside(root):
            return f"unreadable: {_OUTSIDE}", None, None, None
        mode = os.lstat(target).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return "missing", None, None, None
    except OSError as exc:
        return f"unreadable: {exc}", None, None, None
    if stat.S_ISLNK(mode):
        return f"unreadable: {_STAMP_LINK}", None, None, None
    if not stat.S_ISREG(mode):
        return "unreadable: it is not a regular file", None, None, None
    try:
        raw = target.read_bytes()
    except OSError as exc:
        return f"unreadable: {exc}", None, None, None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):  # JSONDecodeError is a ValueError; deep nesting recurses
        return "unreadable: it is not JSON", None, None, raw
    version = data.get("plugin_version") if isinstance(data, dict) else None
    parsed = _parse(version)
    if parsed is None:
        return "unreadable: it has no dot-separated plugin_version", None, None, raw
    return "ok", version, parsed, raw


def _has_text(path: Path) -> bool:
    """A regular file with something in it; a folder, a dangling link or an empty file is not one."""
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def check(root: Path, manifest: Path | None = None) -> tuple[int, str]:
    if not root.is_dir():
        return 2, f"setup stamp not checked: {root.as_posix()} is not a directory"
    try:
        run_text, run = running_version(manifest)
    except Problem as exc:
        return 2, f"setup stamp not checked: {exc}"
    state, text, parsed, _ = read_stamp(root)
    if state == "missing":
        return 1, (f"setup stamp missing: no {LABEL}, so nothing records which plugin version set this repo up "
                   f"(the running plugin is {run_text}); {_RERUN}")
    if parsed is None:
        why = state.split(": ", 1)[1]
        return 1, f"setup stamp unreadable: {LABEL}: {why}; {_REMOVE_FIRST.get(why, _RERUN)}"
    order = _cmp(parsed, run)
    if order < 0:
        return 1, f"setup stamp stale: {LABEL} records plugin {text}, older than the running plugin {run_text}; {_RERUN}"
    # A stamp says setup ran, not that its files are still there: the short rules file points
    # at the second one, and a clone of a repo that ignores it, or a deleted copy, has a pointer
    # to nothing. Presence is all this reads; `write` is what compares the text.
    missing = [label for label in _RULES_FILES if not _has_text(root / label)]
    if missing:
        return 1, (f"setup incomplete: {' and '.join(missing)} missing or empty, though {LABEL} records plugin {text} "
                   f"(if git ignores the file, un-ignore it and commit it); {_RERUN}")
    if order > 0:
        return 0, f"setup stamp ahead: {LABEL} records plugin {text}, newer than the running plugin {run_text}"
    return 0, f"setup stamp current: {LABEL} records plugin {text}"


def _mode_for(path: Path) -> int:
    try:
        return path.stat().st_mode & 0o7777
    except FileNotFoundError:
        umask = os.umask(0)
        os.umask(umask)
        return 0o666 & ~umask


def _replace(target: Path, data: bytes) -> None:
    mode = _mode_for(target)
    try:
        fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix="." + target.name + ".", suffix=".tmp")
    except OSError as exc:
        raise Problem(f"cannot write a temporary file in {target.parent.as_posix()} ({exc})") from None
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.chmod(tmp, mode)
        os.replace(tmp, str(target))
    except BaseException as exc:
        left = ""
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        except OSError as unlink_exc:  # report the original error, and say the temp file stayed
            left = f"; the temporary file {Path(tmp).as_posix()} could not be removed ({unlink_exc})"
        if isinstance(exc, OSError):
            raise Problem(f"cannot move the new stamp into place ({exc}){left}") from None
        if left:
            print(f"{LABEL}: {left[2:]}", file=sys.stderr)
        raise


def _rules_files_are_current(root: Path) -> None:
    """Raise Problem unless both economy rules files hold the running plugin's text (item 7a wrote them)."""
    global render_economy_rules
    if render_economy_rules is None:
        try:
            import render_economy_rules as module
        except Exception as exc:  # noqa: BLE001 - any import failure means nothing was compared
            raise Problem(f"render_economy_rules.py cannot be loaded ({type(exc).__name__}: {exc}); "
                          "the stamp is left as it was") from None
        render_economy_rules = module
    try:
        files = [(label, root / rel, make()) for rel, label, make in render_economy_rules.FILES]
    except Exception as exc:  # noqa: BLE001 - its NotWritten, a missing name or a crash: nothing was compared
        raise Problem(f"the economy rules text cannot be rendered ({type(exc).__name__}: {exc}); "
                      "the stamp is left as it was") from None
    for label, target, fresh in files:
        try:
            current = None if target.is_symlink() or not target.is_file() else target.read_bytes()
        except OSError as exc:
            raise Problem(f"{label} cannot be read ({exc}); the stamp is left as it was") from None
        if current is None:
            raise Problem(f"{label} is missing or is not a regular file, so item 7a did not write it; "
                          "the stamp is left as it was")
        if current.replace(b"\r", b"") != fresh:
            raise Problem(f"{label} is not the running plugin's text, so item 7a did not write it; "
                          "the stamp is left as it was")


def write(root: Path, manifest: Path | None = None) -> str:
    """Write the stamp; return the line to print. Raises Problem (NOT written)."""
    if not root.is_dir():
        raise Problem(f"{root.as_posix()} is not a directory")
    run_text, run = running_version(manifest)
    _rules_files_are_current(root)
    folder, target = root / STAMP.parent, root / STAMP
    if folder.is_symlink():
        raise Problem("cla.io/ is a symbolic link; left as it is")
    # Refuse any cla.io/ that resolves anywhere but inside the repo (a Windows junction), so
    # nothing is written through it.
    if folder.exists() and _folder_resolves_outside(root):
        raise Problem(f"{_OUTSIDE}; left as it is")
    if target.is_symlink():
        raise Problem(f"{LABEL} is a symbolic link; left as it is")
    if target.exists() and not target.is_file():
        raise Problem(f"{LABEL} is not a regular file; left as it is")
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise Problem(f"cannot create cla.io/ ({exc})") from None
    state, text, parsed, raw = read_stamp(root)
    data = render(run_text)
    if raw is not None and raw.replace(b"\r", b"") == data:
        return f"{LABEL}: unchanged (plugin {run_text})"
    _replace(target, data)
    if state == "missing":
        return f"{LABEL}: created (plugin {run_text})"
    if parsed is None:
        return f"{LABEL}: refreshed (it was {state}; now plugin {run_text})"
    order = _cmp(parsed, run)
    if order < 0:
        return f"{LABEL}: refreshed (it was stale: plugin {text}; now plugin {run_text})"
    if order > 0:
        return (f"{LABEL}: replaced (it recorded plugin {text}, newer than the running plugin {run_text}, "
                f"which wrote this run's copies)")
    return f"{LABEL}: replaced (plugin {run_text}; the file had been edited)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write or check cla.io/setup-stamp.json in a repo.")
    parser.add_argument("command", choices=("check", "write"))
    parser.add_argument("--root", required=True, help="the repo root (cla-setup's $ROOT)")
    args = parser.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")  # a path the console cannot encode must not crash the report
    except (AttributeError, ValueError):
        pass
    root = Path(args.root)
    if args.command == "check":
        try:
            code, line = check(root)
        except Exception as exc:  # noqa: BLE001 - a crash must read as "not checked", never as stale or current
            code, line = 2, f"setup stamp not checked: unexpected {type(exc).__name__}: {exc}"
        print(line)
        return code
    try:
        line = write(root)
    except Problem as exc:
        print(f"{LABEL}: NOT written, {exc}")
        return 1
    except (OSError, ValueError, RecursionError) as exc:
        print(f"{LABEL}: NOT written, {type(exc).__name__}: {exc}")
        return 1
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
