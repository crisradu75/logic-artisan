#!/usr/bin/env python3
"""A local count of guard asks and warnings: one line per firing, the time and the rule's name.

The transcript records a block but not an ask or a warning, so without this nobody can say how often
a guard fires. No command text, path or reason is written.

Where: `<CLAUDE_PROJECT_DIR>/cla.io/guard-log/firings.log`, only in a repo that already has
`cla.io/`. The folder carries its own `.gitignore` holding `*`, so nothing in it is committed. With
no `CLAUDE_PROJECT_DIR` nothing is written, and nothing is written through a linked `cla.io` or
`guard-log`. A log past `_MAX_LOG_BYTES` is renamed `firings.log.1` and a new one started.

`log_firing` returns nothing, prints nothing and raises nothing: no guard decision depends on it.
A write that stalls is given up on, because a hook that outlives its timeout loses its answer and the
tool call goes through.
"""

from __future__ import annotations

import os
import stat
import sys
import threading
import time

_WAIT_SECONDS = 0.2
# About 35,000 firings. Past it the log is set aside as `firings.log.1`, replacing the
# one before, so the folder never holds more than twice this.
_MAX_LOG_BYTES = 1_000_000


def log_firing(hook_file: str) -> None:
    """Append `<UTC time> <rule>` for one hook that asked or warned. Silent on any failure."""
    # The hook's answer leaves the buffer first, whatever happens to the write.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except Exception:  # noqa: BLE001
            pass
    try:
        # A daemon thread, so a write that never returns does not keep the hook alive.
        writer = threading.Thread(target=_append, args=(hook_file,), daemon=True)
        writer.start()
        writer.join(_WAIT_SECONDS)
    except Exception:  # noqa: BLE001
        return


def _not_a_plain_file(path: str) -> bool:
    """Something is at `path` that a write would block on (a pipe) or follow elsewhere (a link)."""
    return os.path.lexists(path) and (os.path.islink(path) or not os.path.isfile(path))


def _is_link(path: str) -> bool:
    """A symlink, or on Windows any reparse point: `islink` does not see a junction."""
    if os.path.islink(path):
        return True
    try:
        attributes = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return False  # nothing there yet
    return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _append(hook_file: str) -> None:
    try:
        root = os.environ.get("CLAUDE_PROJECT_DIR")
        if not root or not os.path.isdir(os.path.join(root, "cla.io")):
            return
        folder = os.path.join(root, "cla.io", "guard-log")
        # A linked `cla.io` or `guard-log` would send the write to wherever it points.
        if _is_link(os.path.join(root, "cla.io")) or _is_link(folder):
            return
        os.makedirs(folder, exist_ok=True)
        ignore = os.path.join(folder, ".gitignore")
        log = os.path.join(folder, "firings.log")
        if _not_a_plain_file(ignore) or _not_a_plain_file(log):
            return
        # Written before the log, so a log is not left where git would pick it up.
        if not os.path.isfile(ignore) or os.path.getsize(ignore) == 0:
            with open(ignore, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("*\n")
        if os.path.isfile(log) and os.path.getsize(log) > _MAX_LOG_BYTES:
            older = log + ".1"
            if _not_a_plain_file(older):
                return
            os.replace(log, older)
        rule = os.path.splitext(os.path.basename(hook_file))[0]
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with open(log, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"{stamp} {rule}\n")
    except Exception:  # noqa: BLE001 -- see the module docstring
        return
