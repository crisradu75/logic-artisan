"""This repo must actually have a curated token list for the conformance guard.

The guard (`plugin-tests/scripts/check_no_project_tokens.py`) treats an absent
`project-tokens.local.md` as a trivial pass. Its whole job is to stop a project
token reaching every destination, and it does nothing at all when it cannot find
the list — so a path typo, a rename or a move turns the guard off with a green
suite and no signal.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_GUARD = Path(__file__).resolve().parents[2] / "scripts" / "check_no_project_tokens.py"


def _load_guard():
    """Load the guard module for its own path resolution.

    Everything below comes from the guard — the relative path AND the root it
    resolves against. Recomputing either here would check that the file exists
    where THIS test looks, which is not the question; the question is whether
    the GUARD finds it. Measured: a version of this check that computed its own
    repo root passed happily while the guard's anchor was off by one level and
    the guard skipped.

    Loaded by explicit file path rather than by bare module name, which keeps
    this test pointed at the implementation rather than at wherever a module of
    that name happens to be found.
    """
    spec = importlib.util.spec_from_file_location("_cc_check_no_project_tokens", _GUARD)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise RuntimeError(f"cannot load the guard at {_GUARD}")
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    return guard


def test_the_conformance_guard_is_not_silently_disabled_in_this_repo():
    guard = _load_guard()
    resolved_root = guard._repo_root()
    token_path = resolved_root / guard.TOKEN_LIST_RELPATH
    assert token_path.is_file(), (
        f"{guard.TOKEN_LIST_RELPATH.as_posix()} is missing, so the conformance "
        f"guard skips and every project token reaches consuming repos unchecked. "
        f"The guard resolved the repo root to {resolved_root}."
    )
    tokens = guard.load_tokens(token_path)
    assert tokens, (
        f"{guard.TOKEN_LIST_RELPATH.as_posix()} exists but parses to zero tokens "
        "— the guard would run against an empty list, which passes everything."
    )
