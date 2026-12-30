#!/usr/bin/env python3
r"""The push rules of `ask-destructive-git.py`: a forced push, a push that skips
the `pre-push` guard, and a mirror push.

Patterns only, read by that hook's `_reasons` on the tail of each `git push`
that `_shell_read._PUSH` finds. Its module docstring states the scope.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Loaded by path, like every hook: the sibling imports below are made explicit
# rather than left to how the process happened to start.
_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _destructive_git_common import _END, _SHORT_END  # noqa: E402
from _shell_read import _abbrev  # noqa: E402

# Two shapes force a push. The long flag, where the terminator is what spares
# `--force-with-lease` / `--force-if-includes` (both are followed by `-`, which
# the boundary rejects); and a bundled short cluster containing `f`. The
# `-[A-Za-z]*f[A-Za-z]*` arm cannot reach into `--force-with-lease`, because the
# character after the leading `-` there is another `-`, not a letter.
#
# `--force` stays spelled OUT here, and that is a measured exception rather than
# an oversight: `git push` also has `--follow-tags`, `--force-with-lease` and
# `--force-if-includes`, so `--f`, `--fo`, `--for` and `--forc` are all
# ambiguous and git refuses them. There is no shorter spelling to miss.
_FORCE_FLAG = re.compile(
    r"(?:^|\s)(?:--force" + _END + r"|-[A-Za-z]*f[A-Za-z]*" + _SHORT_END + ")"
)
# `git push origin +feat:feat` — force expressed in the refspec, no flag at all.
_FORCE_REFSPEC = re.compile(r"(?:^|\s)\+\S+")
# The three ways a push skips the `pre-push` guard: git's own `--no-verify`
# (abbreviable down to `--no-veri`; `--no-ver` is ambiguous with `--no-verbose`), a
# `core.hooksPath` pointed elsewhere for this one command, and one of the hook's own
# overrides typed inline: `ALLOW_PUSH_TO_MAIN=1` (a push to the default branch) or
# `ALLOW_TAG_REWRITE=1` (deleting or moving a remote tag).
_NO_VERIFY = re.compile(r"(?:^|\s)--" + _abbrev("no-verify", 7) + _END)
# Read on the RAW command, not the quote-stripped one: `-c "core.hooksPath=/x"`,
# `GIT_CONFIG_KEY_0=core.hooksPath`, `GIT_CONFIG_PARAMETERS="'core.hooksPath=/x'"`
# and a `git config core.hooksPath /x && git push` all point the hooks elsewhere,
# and quoting is what hides them from the stripped text. Prose naming the setting
# beside a push asks too, which fails in the safe direction.
_HOOKS_PATH = re.compile(r"(?i)\bcore\.hookspath\b")
# On the stripped text, where a quoted `"1"` reads `"#"`; the value may be followed
# by any separator (`export ALLOW_PUSH_TO_MAIN=1;git push`). PowerShell sets one as
# `$env:ALLOW_PUSH_TO_MAIN=1` or `$env:ALLOW_TAG_REWRITE = '1'`, with spaces allowed
# around the `=` and the name in any case, as PowerShell reads it.
_ALLOW_PUSH_TO_MAIN = re.compile(
    r"(?:(?:^|[\s;&|({])ALLOW_(?:PUSH_TO_MAIN|TAG_REWRITE)="
    r"|(?i:\$env:ALLOW_(?:PUSH_TO_MAIN|TAG_REWRITE))[ \t]*=[ \t]*)"
    r"(?:1|\"#\"|'#')(?=[\s;&|)]|$)"
)

# `git push --mirror` makes the remote's refs match this repository's: every
# remote branch and tag this clone lacks is DELETED, the default branch included,
# and git does not hand those deletions to the `pre-push` guard, so nothing else
# stands in front of them. `--mirror` is push's only `--m*` option, so `--m`
# resolves (measured). Named miss: a remote configured to mirror
# (`git remote add --mirror=push`) mirrors on a plain `git push`, which no flag
# in the command shows.
_MIRROR_FLAG = re.compile(r"(?:^|\s)--" + _abbrev("mirror", 1) + _END)
