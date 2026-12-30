#!/usr/bin/env python3
r"""What the rule modules of `ask-destructive-git.py` share: where a flag ends,
and which directory a git invocation runs in (its `-C` values, a Git Bash drive
path, a repository only the environment or the shell can name).

No function here runs git, and none reads the filesystem except `_drive_path`
and `_probe_paths`, which ask whether a path exists.

A test that replaces `_WINDOWS` or `os` patches it HERE: `_drive_path`,
`_probe_paths` and `_shell_only` look those names up in this module.
"""

from __future__ import annotations

import functools
import os
import re
import sys
from pathlib import Path

# Loaded by path, like every hook: the sibling import below is made explicit
# rather than left to how the process happened to start.
_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _shell_read import _SEP  # noqa: E402

# The value is the whole shell word, quoted anywhere in it (`"/repo"/sub`).
_DASH_C = re.compile(r"(?<![\w-])-C" + _SEP + r"""((?:"[^"]*"|'[^']*'|\S)+)""")
# Env vars that point git at a repository other than the one at the cwd.
_GIT_ENV_REPO = re.compile(r"(?:^|[\s;&|(])GIT_(?:DIR|WORK_TREE)=")


@functools.lru_cache(maxsize=4)
def _names_a_git_env_repo(scanned: str) -> bool:
    """Whether the command sets `GIT_DIR` or `GIT_WORK_TREE`. Cached: it is asked once
    per git call in the text, and searching each time took a long chain of
    `git checkout -- f` past the hook timeout."""
    return _GIT_ENV_REPO.search(scanned) is not None


# What may follow a flag. `\\` is in the set because the shell strips
# `\`+newline before word-splitting, so `git reset --hard\`+newline+`  HEAD~1`
# is an ordinary hard reset — and a terminator of `(?:\s|=|$)` rejected it,
# because the `\` sits directly against the `d`. That was fixed for
# `git branch -D` and NOT carried to `--force`/`--hard`, which left the two
# oldest and most-cited rules of this guard bypassable by a line continuation
# long after the same bug was closed one rule over. `)` and a backtick end a flag
# too: `echo "$(git reset --hard)"` closes the substitution right against it. So
# does a redirection: `git reset --hard>log`, `--hard&>log`. An `&` here is always part of
# one, because `_TAIL` ends at any other.
_END = r"(?:[\s\\)`<>&]|=|$)"
# The same after a cluster of short flags, which takes no `=`: `git push -f>log`.
_SHORT_END = r"(?:[\s\\)`<>&]|$)"


_WINDOWS = os.name == "nt"  # a test replaces this, not `os.name`, which pathlib reads
_DRIVE_PATH = re.compile(r"(?:/cygdrive)?/([A-Za-z])(/.*)?", re.DOTALL)


def _drive_path(base: str, path: str, file: bool = False) -> str:
    """`path`, a `-C` value or (with `file`) a file operand, as Windows spells it
    when it is a Git Bash or Cygwin drive path (`/c/x`, `/c`, `/cygdrive/c/x`);
    every other path unchanged.

    Windows only, because `/c/x` is an ordinary path elsewhere. The shell turns
    it into `C:/x` before git sees it, but this hook reads the raw text, where
    Windows takes it for a folder `c` on the current drive. Translated only when
    `path` is no directory as given (from `base`) and the translation is one, so
    a path that maps nowhere is still reported as not found. For an operand,
    anything that exists counts, a file as well as a directory.
    """
    m = _DRIVE_PATH.fullmatch(path) if _WINDOWS else None
    there = os.path.lexists if file else os.path.isdir
    if m is None or there(os.path.join(base, path)):
        return path
    native = m.group(1).upper() + ":" + (m.group(2) or "/")
    return native if there(native) else path


def _probe_paths(base: str, operands: list[str]) -> tuple[list[str], list[str]]:
    """`operands` as git is to be asked about them, and the ones to ask the user
    about instead.

    git refuses `/c/x` as outside the repository, and `_holds_work` reads one
    refused path as nothing at stake, while Git Bash hands the real command
    `C:/x`. So a drive path is translated as `_drive_path` says, and one that
    exists neither way is not probed at all but returned second: this hook
    cannot tell what it names. The same for any other path from `/` that is not
    there, such as `/tmp/x`, which Git Bash maps to a folder this hook does not
    know. Every other path stays as it is.
    """
    paths: list[str] = []
    lost: list[str] = []
    for operand in operands:
        path = _drive_path(base, operand, file=True)
        if (
            _WINDOWS and path == operand and path.startswith("/")
            and not os.path.lexists(os.path.join(base, path))
        ):
            lost.append(operand)
        else:
            paths.append(path)
    return paths, lost


class _Unresolved(str):
    """A `-C` target only the shell can work out, as the command spells it.
    `_Probes.git` never runs git there: it answers as for a directory that is
    not found."""


_QUOTED_SPAN = re.compile(r"""\"[^"]*\"|'[^']*'""")
_GLOB = re.compile(r"[*?\[]")
# cmd's `%NAME%`, with its `%NAME:a=b%` and `%NAME(x86)%` forms. A name that
# starts with a digit is left out: `a%20b%20c` is percent-encoded text. Also a `for`
# loop's variable, one letter: `%i`, `%%i` in a batch file, `%~dpi` with modifiers. One with
# a letter, digit or `_` right after it (`%i_x`) is a named miss: it reads like `%aF`.
_CMD_VARIABLE = re.compile(r"%[A-Za-z_][^%]*%|%(?:~[A-Za-z]*)?[A-Za-z](?![A-Za-z0-9_])")


def _shell_only(word: str) -> bool:
    """True when only the shell can work out the directory `word`, one raw `-C`
    value, names: it holds a `$` or a backtick, starts with `~`, holds a glob
    character outside quotes or, on Windows, a cmd `%NAME%` or loop variable (`%i`).

    Quotes exempt only a glob. A single-quoted `$` inside a double-quoted
    wrapper body is still expanded, and cmd expands both inside quotes.
    """
    return (
        "$" in word or "`" in word or word.lstrip("'\"").startswith("~")
        or _GLOB.search(_QUOTED_SPAN.sub("", word)) is not None
        or (_WINDOWS and _CMD_VARIABLE.search(word) is not None)
    )


def _invocation_dir(opts: str, scanned: str, cwd: str) -> str | None:
    """The directory one git invocation runs in, from its raw global options.

    Each `-C <dir>` moves it, relative to the one before, the way git applies
    repeated `-C`, with a Git Bash drive path read as `_drive_path` says. `None`
    when this hook cannot name the repository:
    `--git-dir`/`--work-tree` or a `GIT_DIR=`/`GIT_WORK_TREE=` anywhere in the
    command.

    `_Unresolved` when any `-C` value is one `_shell_only` names, decided on the
    text before any path is joined: `normpath` turns `$REPO/..` into the hook's
    own directory, which exists.
    """
    if re.search(r"--(?:git-dir|work-tree)\b", opts) or _names_a_git_env_repo(scanned):
        return None
    d = cwd
    moves = list(_DASH_C.finditer(opts))
    words = [c.group(1) for c in moves]
    if any(_shell_only(w) for w in words):
        return _Unresolved(" -C ".join(words))
    for w in words:
        # Not `_unquote`, which would eat the backslashes of a Windows path.
        to = _drive_path(d, _QUOTED_SPAN.sub(lambda q: q.group()[1:-1], w).strip("'\""))
        d = os.path.normpath(os.path.join(d, to))
    return d
