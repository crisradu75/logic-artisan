"""Mutant batch for the hook wiring tests, `tests/hooks/test_hooks_wiring_*.py`.

Run: python3 plugin-tests/mutate.py plugin-tests/mutants/hooks/test_hooks_wiring.py

WHAT IT COVERS. Two things, and the second is why the batch exists at all.

The new half is the top-level key set of `hooks.json` (issue #254). That file
carried a `_comment` array the plugin loader does not recognise, so every session
in every consuming repo printed `unknown key "_comment" ignored` — noise on the
hottest path, unfixable downstream because the install cache is read-only. The
guards all loaded, nothing broke, and nothing pinned the key set, which is how it
survived three releases. The mutants below re-create both ways it comes back: a
recognised key RENAMED to an unrecognised one, and an unrecognised key ADDED
beside a correct `description`. The second is the one that isolates the key-set
assertion, because the description guard still passes on it.

The old half is one entry re-breaking a regression this module's own docstring
records: `exit 1` deleted from ONE of the five otherwise-identical wiring
prologues. That survived a mutation run once, because the only executed test read
`hooks.PreToolUse[0]` and the only text test asserted a substring the other four
copies still satisfied.

WHAT IT DOES NOT COVER, stated so this batch existing does not read as the area
being finished. `tests/hooks/test_hooks_wiring_config.py` also
polices the handler-timeout budget, and its own comments say what that budget
cannot check: whether a `HOOK_WORST_CASE_SECONDS` entry matches the hook's REAL
cost. No mutant can close that — the table is the only statement of the cost
there is, so mutating it only proves the arithmetic reacts to its own inputs.
That gap is unchanged by this batch and is the reason the adoption note for this
file said "pin the gap rather than imply it is closed".

ANCHORS ARE SINGLE-LINE AND CARRY NO `\\n`. `hooks.json`'s five wiring prologues
are byte-identical by design (one test asserts exactly that), so every anchor
that touches a prologue has to reach past it to the dispatcher name to be unique.
`mutate.py` refuses an ambiguous anchor before touching anything, which is what
makes that constraint visible rather than silent.
"""

from pathlib import Path

DEV = Path(__file__).resolve().parents[2]
PLUGIN = DEV.parent / ".claude" / "plugins" / "cla"
HOOKS_JSON = PLUGIN / "hooks" / "hooks.json"
# `test_hooks_wiring.py` was split by rule family. GUARD is the file that holds the
# constants the mutants below edit; TARGETS runs all three.
GUARD = DEV / "tests" / "hooks" / "test_hooks_wiring_config.py"
LIB = PLUGIN / "hooks" / "_dispatch_lib.py"
BASH_DISPATCHER = PLUGIN / "hooks" / "dispatch-bash-pretooluse.py"
TARGETS = [
    GUARD,
    DEV / "tests" / "hooks" / "test_hooks_wiring_probe_source.py",
    DEV / "tests" / "hooks" / "test_hooks_wiring_probe_run.py",
]

MUTANTS = [
    (
        "the loader-recognised `description` is renamed back to `_comment`, "
        "which is the defect issue #254 fixed: the loader warns once per session "
        "in every consuming repo and drops the text entirely",
        HOOKS_JSON,
        '"description":',
        '"_comment":',
        TARGETS,
    ),
    (
        # Kills on the key-set assertion ALONE, and that is MEASURED rather than
        # reasoned: the same edit run with the target narrowed to
        # `test_hooks_wiring_config.py::test_the_hooks_json_description_points_at_the_
        # probe` reports SURVIVED, because `description` is still present and
        # still names the probe. Re-derive by copying this entry into a throwaway
        # batch with that `::`-qualified node as its only target. That is the
        # attribution the mutant above cannot give, since renaming the key fails
        # both guards at once — `mutate.py` runs `pytest -x` and reports one
        # verdict per mutant, so a batch can never say WHICH assertion fired.
        "a second unrecognised key appears beside a correct `description` — the "
        "same warning, from a key nobody removed",
        HOOKS_JSON,
        '"description": "Guard-hook',
        '"_pyexe": "stale", "description": "Guard-hook',
        TARGETS,
    ),
    (
        # Re-breaks the regression `test_every_wiring_is_byte_identical_up_to_
        # its_hook` was written for. Anchored through to the dispatcher name
        # because the prologue itself appears five times, identically.
        "ONE wiring loses `exit 1` from its postcondition clause, so an unusable "
        "probe lets that tool call proceed unguarded while the other four refuse",
        HOOKS_JSON,
        'exit 1; }; \\"$PYEXE\\" \\"${CLAUDE_PLUGIN_ROOT}/hooks/dispatch-edit-write-pretooluse.py\\"',
        '}; \\"$PYEXE\\" \\"${CLAUDE_PLUGIN_ROOT}/hooks/dispatch-edit-write-pretooluse.py\\"',
        TARGETS,
    ),
    (
        # THE REVIEW FINDING, re-broken. The first version of this guard hard-coded
        # `{"description", "hooks"}` from an unmeasured claim about the official
        # plugin catalog, and the loader's real set is five keys — `$schema` among
        # them, supported on purpose. A consuming repo adding `$schema` for editor
        # validation would have gone red against a contract that does not exist.
        #
        # THIS MUTANT ONLY DIES BECAUSE THE SYNTHETIC TESTS EXIST, and that is the
        # entry's whole point. The real `hooks.json` declares neither `$schema`
        # nor `modules` nor `surface`, so the narrow set and the correct one agree
        # on it exactly — every assertion that reads the file passes either way.
        # `test_a_loader_recognised_optional_key_is_accepted` is what
        # discriminates, which is why `classify_keys` was split out as a pure
        # function rather than left inline.
        "the loader key set narrows back to the two-key contract the review "
        "found wrong, forbidding a `$schema` the loader supports deliberately",
        GUARD,
        '{"$schema", "description", "hooks", "modules", "surface"}',
        '{"description", "hooks"}',
        TARGETS,
    ),
    (
        # The other direction, and the one containment alone cannot see. With no
        # required key, a `hooks.json` that has lost its `hooks` map declares
        # nothing unknown and is simply inert — every other assertion in the
        # module passes on it.
        "the required half empties, so a hooks.json with no `hooks` key passes",
        GUARD,
        '_REQUIRED_TOP_LEVEL_KEYS = frozenset({"hooks"})',
        "_REQUIRED_TOP_LEVEL_KEYS = frozenset()",
        TARGETS,
    ),
    (
        # The group-level check. Unlike the top-level set this one IS observable
        # against the real file — every matcher group declares `matcher`, so
        # dropping it from the recognised set reports all five groups at once.
        "the group-level key set loses `matcher`, the level where the identical "
        "warning is spelled `\"<key>\" in hooks.<Event>[<i>]`",
        GUARD,
        '_LOADER_GROUP_KEYS = frozenset({"matcher", "hooks"})',
        '_LOADER_GROUP_KEYS = frozenset({"hooks"})',
        TARGETS,
    ),
    # --- The per-part budget ---------------------------------------------------
    # `test_enforcing_hooks_fit_inside_the_handler_budget` counts each hook once,
    # so both of these still fit its sum (6 + 3 and 6 + 6, against 12): only
    # `test_per_part_enforcing_hooks_spawn_nothing` sees that the hook now runs
    # once per wrapper part with no cap on the part count.
    (
        "an enforcing hook that runs per part gains a subprocess",
        PLUGIN / "hooks" / "block-unsafe-recursive-delete.py",
        "HOOK_WORST_CASE_SECONDS = 0.0",
        "HOOK_WORST_CASE_SECONDS = 3.0",
        TARGETS,
    ),
    (
        "the git-probing enforcing hook is read per part as well",
        PLUGIN / "hooks" / "ask-destructive-git.py",
        "HOOK_READS_COMMAND_ONLY = True",
        "HOOK_READS_COMMAND_ONLY = False",
        TARGETS,
    ),
]
