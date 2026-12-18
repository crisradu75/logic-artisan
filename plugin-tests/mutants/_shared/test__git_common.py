"""Mutation batch for test__git_common.py.

`_git_common.py` is two things `probe_state.py` cannot work without: the repo
root, and the `branch-prefix.local.md` overlay contract. Both fail the same
quiet way — the wrong answer is a perfectly ordinary-looking one. A repo on
`claude/feature/` that silently gets `feature/` makes `probe_state` report
finished work as not started, and the orchestrator then redoes it.

**One fact decides several kills.** This repo carries a real
`cla.io/overlays/branch-prefix.local.md` whose value is `feature/`, the default,
so a test reading it cannot tell a working overlay reader from a broken one.
Only `test_a_present_overlay_is_actually_read_end_to_end` unsets the env var,
writes an overlay saying something DIFFERENT in its own folder, and passes that
folder as the root. That test's own docstring records mutant 1 having survived
once, which is why it exists.

**Mutant 3 brings back the fallback this module dropped:** the start directory
returned as the root when git cannot name one. The raising test and the nested
resolve test both kill it.

**Mutant 4 is about the DIAGNOSTIC, not the return value**: it makes the two
frontmatter degradations indistinguishable, so whoever has to fix the overlay is
told the wrong thing about it.

**DELIBERATELY NOT MUTANTS, each unkillable in a correct tree:**

  * `if env:` -> `if env is not None:`. `CLA_BRANCH_PREFIX=""` is never exercised;
    every test either sets a non-empty value or deletes the variable.
  * changing `ROOT_TIMEOUT_SECONDS`. No test makes git hang for real; the
    timeout arm is covered by faking `subprocess.TimeoutExpired`.

Run: python3 plugin-tests/mutate.py plugin-tests/mutants/_shared/test__git_common.py
"""

from pathlib import Path

DEV = Path(__file__).resolve().parents[2]
PLUGIN = DEV.parent / ".claude" / "plugins" / "cla"

SCRIPT = PLUGIN / "skills" / "_shared" / "scripts" / "_git_common.py"

TARGETS = [DEV / "tests" / "skills" / "_shared" / "test__git_common.py"]

MUTANTS = [
    (
        # The one the killing test's docstring was written about.
        "the overlay is read and then thrown away, so a repo configured for "
        "`claude/feature/` silently gets `feature/` and its work reads as not started",
        SCRIPT,
        "    return prefix_from_text(text) or DEFAULT_BRANCH_PREFIX",
        "    return DEFAULT_BRANCH_PREFIX",
        TARGETS,
    ),
    (
        "the overlay is looked for outside `cla.io/`, so every repo reads as "
        "un-configured and the silence is indistinguishable from having no overlay",
        SCRIPT,
        '    return root / "cla.io" / "overlays" / _BRANCH_PREFIX_OVERLAY',
        '    return root / "overlays" / _BRANCH_PREFIX_OVERLAY',
        TARGETS,
    ),
    (
        "the start directory is returned as the root, so the probe reads the wrong "
        "tree whenever git cannot name the repository",
        SCRIPT,
        "    return _proc.toplevel(start, timeout=ROOT_TIMEOUT_SECONDS)",
        "    return start",
        TARGETS,
    ),
    (
        "the two frontmatter degradations become indistinguishable, so a "
        "fence-less overlay is misdiagnosed as an unclosed fence",
        SCRIPT,
        '    if not lines or lines[0].strip() != "---":',
        "    if not lines:",
        TARGETS,
    ),
    (
        # The env-var twin does NOT kill this — it short-circuits before
        # `prefix_from_text` — so the two halves of the "they must agree" rule
        # are pinned by different tests and only this one is load-bearing here.
        "the prefix stops being verbatim and a trailing slash is forced back on, "
        "so a repo that configured `wip-` gets `wip-/`",
        SCRIPT,
        "                return value",
        '                return value if value.endswith("/") else value + "/"',
        TARGETS,
    ),
]
