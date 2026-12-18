"""Repo-root and branch-name resolution for spec-to-pr's resume probe.

`probe_state.py` is the one consumer. It lived in spec-to-pr's own `scripts/`
until the shared git runner, `_proc.py`, landed here; it moved beside it so no
skill holds another's helper.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import _proc

ROOT_TIMEOUT_SECONDS = 10


def repo_root(start: Path) -> Path:
    """The root of the repository `start` is in, via git.

    Raises `_proc.RootNotFound`, with git's reason, when git cannot answer. It
    used to fall back to the working directory with a warning; the probe then
    read OpenSpec artifacts from the wrong tree and reported plausible-looking
    negatives, so a run redid finished work. The caller now stops instead.
    """
    return _proc.toplevel(start, timeout=ROOT_TIMEOUT_SECONDS)


# --------------------------------------------------------------------------- #
# Branch naming
#
# `feature/<change-name>` was hardcoded in the script that CREATED the branch
# (since deleted — Ship now runs plain git) and three times in `probe_state.py`
# (which LOOKS IT UP). `feature/` is a default, not a universal.
#
# What makes that worse than a naming mismatch is HOW it fails. All three probes
# use `git rev-parse --verify --quiet`, which on a miss exits 1 with EMPTY
# stderr -- and the `--quiet` is deliberate, so the "any output means anomaly"
# gate never fires. A repo on any other convention therefore reports
# `branch: false, pr: {open: false}, fix_rounds_applied: 0`: indistinguishable
# from "nothing has been done yet". The orchestrator acts on that by redoing
# completed work, and can open a duplicate branch and PR.
#
# Two live triggers, not hypotheticals: `_shared/references/ship.md` explicitly permits shortening
# a verbose change name, and a convention that varies its middle segment
# (`claude/fix/x` vs `claude/feature/x`) cannot be expressed by one prefix at
# all.
#
# The same sync that generalized `master` -> `<base-branch>` fixed this exact
# hardcoding in the hook MESSAGES and stopped there, leaving the scripts that
# actually create and find the branch.
# --------------------------------------------------------------------------- #

_BRANCH_PREFIX_OVERLAY = "branch-prefix.local.md"
_BRANCH_PREFIX_KEY = "branch_prefix"
DEFAULT_BRANCH_PREFIX = "feature/"


def _warn(message: str) -> None:
    print(f"[_git_common] {message}", file=sys.stderr)


def prefix_from_text(text: str) -> str | None:
    """Parse the overlay's flat `key: value` frontmatter, or None if unusable.

    FORMAT. Flat `key: value` between `---` fences. This one originally read
    "the first non-comment line", a second syntax for no reason, which gave the
    value no name at the point of use. The two hook overlays that set the
    precedent were deleted with their hooks, so this is now the only overlay of
    this shape — keep the format anyway; a lone exception is worse than a
    convention with one member.

    DIAGNOSTICS. Every degraded case says so. The split that matters is
    absent-vs-broken: a missing overlay is the ordinary un-configured state and
    is silent (handled by the caller), while an overlay that EXISTS and cannot
    be used is a typo someone needs to hear about. Falling back silently there
    made a misconfiguration indistinguishable from never having opted in — the
    exact distinction the two hook overlays already draw correctly.

    Split out from file reading so it is testable without a real file at a
    `__file__`-relative path.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        _warn(f"{_BRANCH_PREFIX_OVERLAY} does not start with a `---` frontmatter "
              "line; ignoring it and using the default branch prefix")
        return None
    body: list[str] | None = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            body = lines[1:i]
            break
    if body is None:
        _warn(f"{_BRANCH_PREFIX_OVERLAY} frontmatter has no closing `---` line; "
              "ignoring it and using the default branch prefix")
        return None
    for line in body:
        key, sep, value = line.partition(":")
        if sep and key.strip() == _BRANCH_PREFIX_KEY:
            value = value.strip()
            if value:
                return value
            break
    _warn(f"{_BRANCH_PREFIX_OVERLAY} has no usable `{_BRANCH_PREFIX_KEY}:` value; "
          "using the default branch prefix")
    return None


def overlay_path(root: Path) -> Path:
    """Where `branch_prefix()` looks for the overlay in the repo at `root`.

    Split out so the path is testable on its own. It has to be: an overlay this
    function cannot find is not an error, it is the ordinary un-configured state,
    so a wrong path here returns `feature/` for every repo and says nothing.
    Mutation confirmed no test noticed the path being broken until a check
    asserted on this function directly.
    """
    return root / "cla.io" / "overlays" / _BRANCH_PREFIX_OVERLAY


def branch_prefix(root: Path) -> str:
    """This repo's branch prefix: env override, else overlay, else the default.

    The overlay lives in the REPO (`cla.io/overlays/`), not in the plugin. Under
    a marketplace install the plugin tree is a read-only cache that no repo can
    write to, so a per-repo fact stored beside the code that reads it would be
    unreachable — and, worse, silently unreachable: a missing overlay is the
    ordinary un-configured state, so the repo would just get `feature/` back.

    The value is used VERBATIM — no trailing `/` is appended. Forcing one ruled
    out a flat prefix like `wip-`, which a repo may legitimately want, and the
    default (`feature/`) carries its own slash, so nothing is lost by leaving
    the choice to whoever writes the overlay.
    """
    env = os.environ.get("CLA_BRANCH_PREFIX")
    if env:
        return env
    overlay = overlay_path(root)
    if not overlay.is_file():
        # The ONLY legitimately silent case: no overlay means not configured,
        # which is the ordinary state of every repo on the default convention.
        return DEFAULT_BRANCH_PREFIX
    try:
        text = overlay.read_text(encoding="utf-8")
    except OSError as exc:
        _warn(f"{_BRANCH_PREFIX_OVERLAY} exists but could not be read ({exc}); "
              "using the default branch prefix")
        return DEFAULT_BRANCH_PREFIX
    return prefix_from_text(text) or DEFAULT_BRANCH_PREFIX


def branch_name(change_name: str, root: Path) -> str:
    return f"{branch_prefix(root)}{change_name}"
