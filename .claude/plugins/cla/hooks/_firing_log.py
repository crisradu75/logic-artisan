#!/usr/bin/env python3
"""A local count of guard asks and warnings: one line per firing, the time and the rule's name.

The transcript records a block but not an ask or a warning, so without this nobody can say how often
a guard fires. No command text, path or reason is written.

Where: `<CLAUDE_PROJECT_DIR>/cla.io/guard-log/firings.log`, only in a repo that already has
`cla.io/`. The folder carries its own `.gitignore` holding `*`, so nothing in it is committed. With
no `CLAUDE_PROJECT_DIR` nothing is written.

`log_firing` returns nothing, prints nothing and raises nothing: no guard decision depends on it.
"""

from __future__ import annotations

import os
import time


def log_firing(hook_file: str) -> None:
    """Append `<UTC time> <rule>` for one hook that asked or warned. Silent on any failure."""
    try:
        root = os.environ.get("CLAUDE_PROJECT_DIR")
        if not root or not os.path.isdir(os.path.join(root, "cla.io")):
            return
        folder = os.path.join(root, "cla.io", "guard-log")
        os.makedirs(folder, exist_ok=True)
        ignore = os.path.join(folder, ".gitignore")
        # Written before the log, so a log is not left where git would pick it up.
        if not os.path.isfile(ignore) or os.path.getsize(ignore) == 0:
            with open(ignore, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("*\n")
        log = os.path.join(folder, "firings.log")
        # A pipe at that name would block the open, and with it the hook; a link would
        # write somewhere else.
        if os.path.lexists(log) and (os.path.islink(log) or not os.path.isfile(log)):
            return
        rule = os.path.splitext(os.path.basename(hook_file))[0]
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with open(log, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"{stamp} {rule}\n")
    except Exception:  # noqa: BLE001 -- see the module docstring
        return
