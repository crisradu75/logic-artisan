"""Wiring-integrity tests for the cla plugin's hook layer.

The whole point of the extract-cla-plugin move was relocating the hook scripts,
so the failure mode most worth guarding is a *dangling wire*: a `hooks.json`
command (or a dispatcher's `_HOOK_FILES` entry) that names a script which no
longer exists at that path. At runtime such a break is near-silent -- a hook that
fails to run is indistinguishable from one that ran and allowed, and a missing
script just errors into stderr -- so nothing else in the suite would catch it.
(This paragraph used to describe `PYEXE ... || exit 0` guards that "swallow a
missing interpreter". They exited 0 once; they exit 1 now, and the probe's own
comment records why that wording was itself the defect.) These
tests assert every referenced hook script resolves to a real file, and are
deliberately non-vacuous (they fail if the extraction found *no* references,
which would mean the regex/parse silently matched nothing).
"""

from __future__ import annotations

import ast
import functools
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

_HOOKS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla" / "hooks"
_PLUGIN_ROOT = _HOOKS_DIR.parent  # ${CLAUDE_PLUGIN_ROOT} == the plugin dir
_HOOKS_JSON = _HOOKS_DIR / "hooks.json"

# Captures the path after ${CLAUDE_PLUGIN_ROOT}/ in a hook command string,
# stopping at the closing quote / whitespace, e.g.
#   "${CLAUDE_PLUGIN_ROOT}/hooks/guard-worktree-isolation.py" -> hooks/guard-worktree-isolation.py
_PLUGIN_ROOT_REF = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"'\s]+)")

_DISPATCHERS = (
    "dispatch-bash-pretooluse.py",
    "dispatch-edit-write-pretooluse.py",
)


def _load_hooks_json() -> dict:
    return json.loads(_HOOKS_JSON.read_text(encoding="utf-8"))


def _iter_hook_commands(hooks_json: dict):
    """Yield every `command` string across all events/matchers in hooks.json."""
    for _event, groups in hooks_json.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                command = hook.get("command")
                if command:
                    yield command


def _hook_files_list(dispatcher_path: Path) -> list[str]:
    """Extract the `_HOOK_FILES = [...]` string list from a dispatcher, via AST.

    Parsing (not importing) keeps this side-effect-free and independent of
    sys.path -- the dispatcher's own `from _dispatch_lib import ...` never runs.
    """
    tree = ast.parse(dispatcher_path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "_HOOK_FILES" for t in node.targets
        ):
            return [ast.literal_eval(elt) for elt in node.value.elts]
    raise AssertionError(f"_HOOK_FILES not found in {dispatcher_path.name}")


def test_hooks_json_is_valid_json_with_expected_shape():
    data = _load_hooks_json()
    assert isinstance(data.get("hooks"), dict) and data["hooks"], "hooks.json has no hooks"
    for event, groups in data["hooks"].items():
        assert isinstance(groups, list) and groups, f"{event} has no hook groups"
        for group in groups:
            assert isinstance(group.get("hooks"), list) and group["hooks"], (
                f"{event} group missing hooks"
            )


# The keys Claude Code's plugin loader recognises at the top level of a
# `hooks.json`. HAND-WRITTEN, and deliberately so: this is an EXTERNAL contract
# owned by the loader, and nothing in this repo derives it. The house preference
# for a derived check has no source to derive from here — the only honest
# alternatives are this list or no check, and no check is what shipped the defect
# this file's guard exists for.
#
# NOT hand-GUESSED, though, and the first version of this constant was. It said
# `{"description", "hooks"}` and defended itself with "every `hooks.json` in the
# official plugin catalog carries `description` + `hooks` and nothing else" — a
# claim with no command behind it (CLAUDE.md check 3) that was also false. The
# loader is the authority, not the catalog, and it is readable::
#
#     $ grep -ao 'new Set(\["\$schema","description","hooks"[^]]*\])' \
#           "$(command -v claude)"
#     new Set(["$schema","description","hooks","modules","surface"])
#
# Measured against the installed binary, `claude --version` 2.1.276. The loader
# filters `Object.keys(...)` against that set and builds the `unknown key`
# notice from what is left, so every one of the five is accepted. `$schema` is
# there on purpose — the same binary carries the changelog line "Fixed plugins
# with a top-level `$schema` in `hooks/hooks.json` showing an \"unknown key\"
# notice" — which is exactly the key an editor adds for validation, and the key
# a two-element equality assertion would have reddened the suite for.
#
# So the check is SPLIT, and the split is the point:
#   * REQUIRED, by equality on the intersection — `hooks` must be present. A
#     `hooks.json` without it loads clean and fires nothing, which is the failure
#     this whole module exists for, and containment alone would miss it.
#   * OPTIONAL, by permission — the other four may appear and must not fail.
# Anything outside the union is the warning, and that is what fails.
_LOADER_TOP_LEVEL_KEYS = frozenset(
    {"$schema", "description", "hooks", "modules", "surface"}
)
_REQUIRED_TOP_LEVEL_KEYS = frozenset({"hooks"})
# What the loader MUST be allowed to accept, written down independently of the
# set above rather than derived from it. The duplication is the point, and it is
# the same argument `REQUIRED_SUFFIXES` makes in
# `tests/conformance/test_no_hardcoded_plugin_paths.py`.
#
# MEASURED, not assumed: the first version of the optional-key test iterated
# `_LOADER_TOP_LEVEL_KEYS - _REQUIRED_TOP_LEVEL_KEYS`, which is read out of the
# thing under test — narrow the constant and the expectation narrows with it in
# the same edit, so the assertion cannot react. The mutant
# `mutants/hooks/test_hooks_wiring.py` was added to catch exactly the review's
# finding SURVIVED against that version, and dies against this one. An
# expectation read from the thing under test measures nothing.
_MUST_ACCEPT_TOP_LEVEL_KEYS = frozenset({"$schema", "description", "modules", "surface"})
# One level down, same mechanism, same notice — spelled `"<key>" in
# hooks.<Event>[<i>]`. Measured in the same binary with
# `grep -ao 'new Set(\["matcher","hooks"\])' "$(command -v claude)"`. Pinned
# because it is the identical defect one nesting level deeper, and nothing else
# would catch it.
_LOADER_GROUP_KEYS = frozenset({"matcher", "hooks"})


def classify_keys(keys, recognised, required):
    """Partition a declared key set against the loader's contract.

    Returns `(unknown, missing)` — keys the loader would warn about, and required
    keys that are absent.

    A PURE FUNCTION, separated from the file-reading above because the real
    `hooks.json` only ever exhibits the clean branch, so nothing that
    reads it can show that the rule reacts to the cases it exists for. In
    particular, narrowing `_LOADER_TOP_LEVEL_KEYS` back to the two-key set this
    guard shipped with is INVISIBLE against the real file — it declares neither
    `$schema` nor `modules` nor `surface`, so a wrong contract and the right one
    agree on it exactly. The synthetic tests below are what discriminate, and
    without them the constant could silently go wrong again.
    """
    return sorted(set(keys) - set(recognised)), sorted(set(required) - set(keys))


# requirement: guard-hooks / Guard hooks load with the plugin
def test_hooks_json_declares_only_loader_recognised_keys():
    """An unrecognised top-level key is a warning on EVERY session start, in
    EVERY consuming repo, that no consumer can fix.

    Issue #254. `hooks.json` carried a ~37-line `_comment` array holding the
    wiring's rationale. The loader ignores what it does not recognise and says
    so — `cla: hooks.json: unknown key "_comment" ignored` — so the guards all
    loaded and the only cost was noise, on the hottest possible path, in an
    install cache that is read-only. Nothing pinned the key set, so nothing
    objected for three releases.

    The rationale now lives in `hooks/probe-python.sh`'s header, which the token
    scanner was widened to reach in the same change, with a one-line
    `description` here pointing at it.

    Containment against the loader's set, equality on the required half — see
    `_LOADER_TOP_LEVEL_KEYS` for why that shape and for the command that
    established it. Containment alone would catch `_comment` coming back and miss
    `hooks` going away; equality on the whole set would forbid a `$schema` the
    loader deliberately supports.
    """
    keys = set(_load_hooks_json())
    unknown, missing = classify_keys(
        keys, _LOADER_TOP_LEVEL_KEYS, _REQUIRED_TOP_LEVEL_KEYS
    )

    assert not unknown, (
        f"hooks.json declares top-level key(s) the plugin loader does not "
        f"recognise: {unknown}. It accepts "
        f"{sorted(_LOADER_TOP_LEVEL_KEYS)} and warns once per session, in every "
        "repo running this plugin, for anything else — and drops the text a "
        "`_comment`-style key was carrying. Prose belongs in "
        "hooks/probe-python.sh; a pointer belongs in `description`."
    )

    assert not missing, (
        f"hooks.json is missing required top-level key(s): {missing}. A "
        "hooks.json with no `hooks` key loads without error and fires nothing, "
        "which is the silent failure this module exists for."
    )


def test_a_commentary_key_is_reported():
    """The defect itself, on synthetic input — `_comment` is `unknown`."""
    unknown, missing = classify_keys(
        {"_comment", "hooks"}, _LOADER_TOP_LEVEL_KEYS, _REQUIRED_TOP_LEVEL_KEYS
    )
    assert unknown == ["_comment"]
    assert missing == []


def test_a_loader_recognised_optional_key_is_accepted():
    """`$schema` must NOT be reported, and this is the assertion the first version
    of this guard would have failed.

    The loader supports a top-level `$schema` deliberately — its own changelog
    records fixing the "unknown key" notice for it — so an editor-validation key
    is a legitimate thing for a consuming repo to add. An equality assertion
    against a two-key set would have turned that into a red suite with a message
    naming a contract that does not exist.

    The expectation comes from `_MUST_ACCEPT_TOP_LEVEL_KEYS`, an INDEPENDENT
    list, not from `_LOADER_TOP_LEVEL_KEYS` — see that constant for the mutation
    run proving why. Every key on it is checked, not just `$schema`, so narrowing
    the recognised set by any one of them fails here.
    """
    for optional in sorted(_MUST_ACCEPT_TOP_LEVEL_KEYS):
        unknown, missing = classify_keys(
            {optional, "hooks"},
            _LOADER_TOP_LEVEL_KEYS,
            _REQUIRED_TOP_LEVEL_KEYS,
        )
        assert unknown == [], (
            f"{optional!r} is a key the plugin loader accepts, but this guard "
            "reports it as unknown — so a consuming repo adding it goes red "
            "against a contract that does not exist"
        )
        assert missing == []


def test_the_recognised_set_declares_nothing_undeclared():
    """The other direction, silent without this.

    The test above is `MUST_ACCEPT - reported`, so ADDING a key to
    `_LOADER_TOP_LEVEL_KEYS` without adding it to `_MUST_ACCEPT_TOP_LEVEL_KEYS`
    passes: it is accepted, nothing is missing, and it carries exactly the
    protection `$schema` had before the independent list existed — none.
    Containment, so this stays a statement about the two constants rather than
    re-deriving one from the other.
    """
    undeclared = sorted(
        _LOADER_TOP_LEVEL_KEYS
        - _MUST_ACCEPT_TOP_LEVEL_KEYS
        - _REQUIRED_TOP_LEVEL_KEYS
    )
    assert not undeclared, (
        f"key(s) accepted but not independently declared: {undeclared}. Add them "
        "to _MUST_ACCEPT_TOP_LEVEL_KEYS, or nothing will notice them being "
        "removed again."
    )


def test_a_missing_required_key_is_reported():
    """The direction containment alone cannot see. A `hooks.json` whose `hooks`
    key is gone declares nothing unknown — it is simply inert, and every guard in
    this module would pass on it."""
    unknown, missing = classify_keys(
        {"description"}, _LOADER_TOP_LEVEL_KEYS, _REQUIRED_TOP_LEVEL_KEYS
    )
    assert unknown == []
    assert missing == ["hooks"]


def test_hook_groups_declare_only_loader_recognised_keys():
    """The same warning one nesting level down, and nothing else would see it.

    The loader validates each matcher group against its own set and reports a
    stray key as `"<key>" in hooks.<Event>[<i>]`. Our groups use only `matcher`
    and `hooks` today; this stops a `comment`, a `description` or a `_note` being
    added to one and reintroducing issue #254's noise somewhere the top-level
    check cannot look.
    """
    stray: list[str] = []
    for event, groups in _load_hooks_json()["hooks"].items():
        for index, group in enumerate(groups):
            for key in sorted(set(group) - _LOADER_GROUP_KEYS):
                stray.append(f'"{key}" in hooks.{event}[{index}]')
    assert not stray, (
        f"hook group(s) declare key(s) the loader does not recognise: {stray}. "
        f"It accepts {sorted(_LOADER_GROUP_KEYS)} per group and warns for "
        "anything else, in the same once-per-session way the top-level check "
        "covers."
    )


def test_the_hooks_json_description_points_at_the_probe():
    """A `description` that does not name the file holding the rationale is a
    pointer to nowhere — which is what the `_comment` array was replaced with, so
    it has to actually point."""
    description = _load_hooks_json().get("description", "")
    assert isinstance(description, str) and description.strip(), (
        "hooks.json has no `description`; the loader accepts one and it is the "
        "only place left to say what the wiring does"
    )
    assert "probe-python.sh" in description, (
        "hooks.json's `description` must name hooks/probe-python.sh, which is "
        f"where the wiring's rationale lives: {description!r}"
    )


def test_every_plugin_root_command_reference_resolves():
    """Every ${CLAUDE_PLUGIN_ROOT}/... path named in hooks.json exists on disk."""
    refs = [
        rel
        for command in _iter_hook_commands(_load_hooks_json())
        for rel in _PLUGIN_ROOT_REF.findall(command)
    ]
    # Non-vacuous: the current wiring references guard + both dispatchers.
    assert len(refs) >= 3, f"expected >=3 ${{CLAUDE_PLUGIN_ROOT}} references, found {refs}"
    missing = [rel for rel in refs if not (_PLUGIN_ROOT / rel).is_file()]
    assert not missing, f"hooks.json references non-existent scripts: {missing}"


def test_no_bare_repo_relative_hook_paths_remain():
    """No command still points at the pre-extraction $REPO/.claude/hooks/... path."""
    stale = [
        command
        for command in _iter_hook_commands(_load_hooks_json())
        if ".claude/hooks/" in command
    ]
    assert not stale, f"hooks.json still has pre-extraction .claude/hooks/ paths: {stale}"


def test_every_dispatcher_sibling_hook_exists():
    """Each script in a dispatcher's _HOOK_FILES resolves as a sibling on disk."""
    for dispatcher in _DISPATCHERS:
        dispatcher_path = _HOOKS_DIR / dispatcher
        assert dispatcher_path.is_file(), f"dispatcher missing: {dispatcher}"
        hook_files = _hook_files_list(dispatcher_path)
        assert hook_files, f"{dispatcher} has an empty _HOOK_FILES"
        missing = [name for name in hook_files if not (_HOOKS_DIR / name).is_file()]
        assert not missing, f"{dispatcher} references non-existent siblings: {missing}"


# --------------------------------------------------------------------------- #
# Handler budget -- hooks.json's `timeout` is the ceiling every hook must fit
# under, so the value and the constant the dispatchers reason about must agree.
# --------------------------------------------------------------------------- #


def _load_dispatch_lib():
    spec = importlib.util.spec_from_file_location(
        "dispatch_lib_for_wiring", _HOOKS_DIR / "_dispatch_lib.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@functools.lru_cache(maxsize=None)
def _declarations(dispatcher_path: Path) -> dict:
    """What each guard a dispatcher runs declares about itself, read the way
    `run_dispatch()` reads it (`load_declared_hook`). A guard that fails to load
    or declares itself wrongly fails here, before any test reads a default."""
    lib = _load_dispatch_lib()
    out = {}
    for name in _hook_files_list(dispatcher_path):
        hook = lib.load_declared_hook(name)
        assert hook.module is not None, f"{name} failed to load:\n{hook.load_error.stderr}"
        assert not hook.problems, f"{name} declares itself wrongly: {hook.problems}"
        out[name] = hook.declaration
    return out


def _named_collection(dispatcher_path: Path, name: str) -> set[str]:
    """The guards of a dispatcher in one of the sets the dispatchers used to list
    by hand, now read from each guard's own declaration."""
    declared = _declarations(dispatcher_path)
    return {
        "_ADVISORY_HOOKS": {n for n, d in declared.items() if d.hook_class == "warn"},
        "_READS_COMMAND_ONLY": {n for n, d in declared.items() if d.reads_command_only},
    }[name]


def _best_effort(dispatcher_path: Path) -> set[str]:
    """The guards of a dispatcher that declare `HOOK_BEST_EFFORT`."""
    return {n for n, d in _declarations(dispatcher_path).items() if d.best_effort}


def _cost(dispatcher_path: Path, name: str) -> float:
    return _declarations(dispatcher_path)[name].worst_case_seconds


def test_hooks_json_timeouts_match_the_dispatcher_budget_constant():
    # `_dispatch_lib.Deadline` sizes itself from HANDLER_TIMEOUT_SECONDS, and
    # every hook's own subprocess timeouts were chosen to fit under it. Raising
    # the JSON without the constant (or vice versa) silently invalidates both,
    # so pin them together rather than leaving the correspondence in a comment.
    lib = _load_dispatch_lib()
    declared = {
        hook.get("timeout")
        for _event, groups in _load_hooks_json()["hooks"].items()
        for group in groups
        for hook in group.get("hooks", [])
    }
    assert declared, "no timeouts declared in hooks.json"
    assert declared == {lib.HANDLER_TIMEOUT_SECONDS}, (
        f"hooks.json declares timeouts {declared} but _dispatch_lib."
        f"HANDLER_TIMEOUT_SECONDS is {lib.HANDLER_TIMEOUT_SECONDS}"
    )


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_enforcing_hooks_fit_inside_the_handler_budget(dispatcher):
    """The sum that actually matters, and the one nobody was checking.

    Enforcing hooks are never skipped, so if their combined worst case exceeds
    the handler timeout then no admission policy can save them — Claude Code
    kills the handler mid-run and whichever hook had not run yet is silently
    skipped. That is indistinguishable from a guard that ran and allowed the
    call, which is the worst failure this layer has.

    Before this was asserted, the Bash dispatcher's enforcing hooks summed to
    17s and the Edit/Write dispatcher's to 21s, both against a 10s handler.
    """
    lib = _load_dispatch_lib()
    dispatcher_path = _HOOKS_DIR / dispatcher
    advisory = _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    hook_files = _hook_files_list(dispatcher_path)

    # Best-effort hooks are skipped under budget pressure like advisory ones
    # (their `HOOK_BEST_EFFORT`), so they are not part of the never-skipped sum.
    skippable = advisory | _best_effort(dispatcher_path)
    enforcing = [n for n in hook_files if n not in skippable]
    total = sum(_cost(dispatcher_path, n) for n in enforcing)
    budget = lib.HANDLER_TIMEOUT_SECONDS - lib._BUDGET_RESERVE_SECONDS
    assert total <= budget, (
        f"{dispatcher}'s enforcing hooks can spend {total}s but only {budget}s "
        f"of the {lib.HANDLER_TIMEOUT_SECONDS}s handler is usable. These are "
        "never skipped, so the only fixes are fewer subprocess calls or shorter "
        f"per-hook timeouts. Enforcing: {enforcing}"
    )


def test_per_part_enforcing_hooks_spawn_nothing():
    """The sum above counts each hook once, which holds only for a hook that
    runs once.

    The Bash dispatcher runs every hook that does not declare
    `HOOK_READS_COMMAND_ONLY` on the command AND on each wrapper part
    `_shell_read.guard_parts` finds, and the part count has no cap. A skippable
    hook is re-admitted against the deadline before each part; an enforcing one
    is never skipped, so its real worst case is its declared cost times the part
    count, unbounded. The only figure that stays inside the budget whatever the
    count is zero: no subprocess.
    """
    dispatcher_path = _HOOKS_DIR / "dispatch-bash-pretooluse.py"
    command_only = _named_collection(dispatcher_path, "_READS_COMMAND_ONLY")
    skippable = _named_collection(dispatcher_path, "_ADVISORY_HOOKS") | _best_effort(dispatcher_path)
    per_part_enforcing = [
        name for name in _hook_files_list(dispatcher_path)
        if name not in skippable and name not in command_only
    ]
    assert per_part_enforcing, "no enforcing hook runs per part: this test checks nothing"
    costly = {
        name: _cost(dispatcher_path, name)
        for name in per_part_enforcing
        if _cost(dispatcher_path, name) != 0.0
    }
    assert not costly, (
        f"these enforcing hooks run once per wrapper part, with no cap on the "
        f"part count, and spend time in subprocesses: {costly}. Declare "
        "`HOOK_READS_COMMAND_ONLY` in one that reads the command alone, or give it one "
        "deadline shared across all its parts and make it best-effort."
    )


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_every_advisory_hook_is_admissible_on_an_idle_budget(dispatcher):
    """No advisory hook may be structurally impossible to run.

    Routine skips are reported to the debug log only — deliberately, because a
    skip is designed degradation and context noise on the hottest path in the
    session trains the channel to be ignored. The cost of that choice is that
    a hook which NEVER runs looks exactly like one that always does.

    This is the missing counterweight: if some hook's worst case exceeds the
    whole budget, it can never be admitted no matter how idle the handler, and
    it has quietly stopped being a guard. That is a defect, and it fails here
    rather than going unnoticed until someone wonders why a warning stopped
    appearing.
    """
    lib = _load_dispatch_lib()
    dispatcher_path = _HOOKS_DIR / dispatcher
    advisory = _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    budget = lib.HANDLER_TIMEOUT_SECONDS - lib._BUDGET_RESERVE_SECONDS

    unrunnable = {
        name: _cost(dispatcher_path, name)
        for name in advisory | _best_effort(dispatcher_path)
        if _cost(dispatcher_path, name) > budget
    }
    assert not unrunnable, (
        f"{dispatcher}: these advisory hooks cost more than the entire {budget}s "
        f"budget, so they can never be admitted and have silently stopped "
        f"guarding: {unrunnable}"
    )


def _dispatched() -> set[str]:
    return {name for dispatcher in _DISPATCHERS for name in _hook_files_list(_HOOKS_DIR / dispatcher)}


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_every_dispatched_guard_declares_sane_values(dispatcher):
    """A guard with no declaration, or a wrong one, runs as an enforcing guard and
    puts a notice in context on every call; it must never ship. `_declarations`
    asserts it for every guard; this pins that the check runs on both lists."""
    declared = _declarations(_HOOKS_DIR / dispatcher)
    assert set(declared) == set(_hook_files_list(_HOOKS_DIR / dispatcher))


def test_no_undispatched_hook_declares_itself():
    """The old table had no entries for hooks nobody runs; a stale declaration in
    a hook no dispatcher lists is the same drift."""
    stale = sorted(
        f.name for f in _HOOKS_DIR.glob("*.py")
        if f.name not in _dispatched()
        and re.search(r"^HOOK_CLASS\s*=", f.read_text(encoding="utf-8"), re.M)
    )
    assert not stale, f"hooks no dispatcher runs declare a HOOK_CLASS: {stale}"


_PREFIX_CLASS = {"block-": {"block"}, "ask-": {"ask"}, "warn-": {"warn"}, "guard-": {"block", "ask"}}


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_each_guard_class_agrees_with_its_name(dispatcher):
    """The developer guide names a guard by what it does to the call; a `warn-`
    file declared `block` (or a `block-` one declared `warn`) is a mislabel."""
    for name, declaration in _declarations(_HOOKS_DIR / dispatcher).items():
        allowed = next(v for p, v in _PREFIX_CLASS.items() if name.startswith(p))
        assert declaration.hook_class in allowed, (name, declaration.hook_class)


@pytest.mark.parametrize("name", sorted(_dispatched()))
def test_the_source_reader_agrees_with_the_loaded_guard(name):
    """A guard that fails to load is classed from the literals in its source. That
    reading must give what the loaded module declares, or a broken warning guard
    could ask on every call, or a broken enforcing one be skipped."""
    lib = _load_dispatch_lib()
    loaded = lib.load_declared_hook(name)
    from_source, problems = lib.read_declaration(lib.declaration_from_source(_HOOKS_DIR / name))
    assert not problems, problems
    assert from_source == loaded.declaration


def _fail_closed_source(dispatcher: str) -> str:
    tree = ast.parse((_HOOKS_DIR / dispatcher).read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_fail_closed")
    return ast.unparse(node)


def test_both_dispatchers_carry_the_same_fail_closed():
    """`_fail_closed` must work when `_dispatch_lib` is what failed, so each
    dispatcher keeps its own stdlib-only copy; identical, so the two cannot drift."""
    assert _fail_closed_source(_DISPATCHERS[0]) == _fail_closed_source(_DISPATCHERS[1])


def test_powershell_runs_the_same_git_guards_as_bash():
    """PowerShell is the primary shell on Windows and ran one hook, not nine.

    Every hook on the Bash matcher reads `tool_input.command` and matches the
    command SHAPE, so `git push --force` is the same text either way. Wiring
    PowerShell to only `block-unsafe-recursive-delete.py` meant a force-push, a
    push straight to main, or a wrong-identity commit issued through it bypassed
    every git guard in the tree.
    """
    groups = {
        group.get("matcher"): group
        for group in _load_hooks_json()["hooks"]["PreToolUse"]
    }
    assert "PowerShell" in groups, "PowerShell has no PreToolUse wiring"
    commands = " ".join(h.get("command", "") for h in groups["PowerShell"]["hooks"])
    assert "dispatch-bash-pretooluse.py" in commands, (
        "PowerShell must route through the shared shell dispatcher, or its git "
        "guards silently do not apply"
    )


def _changes_the_outcome(hook_source: str) -> bool:
    """True iff a hook can alter whether/how the tool call proceeds.

    Two shapes qualify, and the second is why an exit-code check alone is not
    enough: a hook can return 2 (block), or exit 0 while emitting
    `permissionDecision` (escalate to a prompt). The latter leaves no trace in
    the exit code, so a scan for `return 2` would happily call it advisory and
    let budget pressure silently downgrade an ask to an allow.
    """
    return bool(
        re.search(r"^\s*return 2\b", hook_source, re.M)
        or "permissionDecision" in hook_source
    )


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_no_outcome_changing_hook_is_marked_advisory(dispatcher):
    """A hook that can block or escalate must never be skippable.

    Advisory hooks get dropped when the handler budget is spent. Losing a
    warning is acceptable; losing a BLOCK or an ASK is a silent enforcement
    failure, and is the exact outcome the budget logic exists to prevent.
    Asserted structurally so that adding a block or ask path to a currently
    advisory hook fails here rather than quietly widening what budget pressure
    can drop.
    """
    dispatcher_path = _HOOKS_DIR / dispatcher
    advisory = _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    hook_files = set(_hook_files_list(dispatcher_path))

    assert advisory, f"{dispatcher} runs no guard declaring HOOK_CLASS = \"warn\""
    assert advisory <= hook_files, (
        f"{dispatcher} marks hooks advisory that it never runs: {advisory - hook_files}"
    )

    enforcing = {
        name for name in advisory
        if _changes_the_outcome((_HOOKS_DIR / name).read_text(encoding="utf-8"))
    }
    assert not enforcing, (
        f"{dispatcher} marks outcome-changing hook(s) as advisory, so budget "
        f"pressure could silently drop enforcement: {sorted(enforcing)}"
    )


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_best_effort_hooks_are_named_ask_hooks_the_dispatcher_runs(dispatcher):
    """`HOOK_BEST_EFFORT` is the one way an outcome-changing hook becomes
    skippable, so it stays narrow: each guard declaring it is run by the
    dispatcher, is not also a `warn` guard, really can escalate (or it should
    declare `HOOK_CLASS = "warn"`), and
    can never block, since a dropped block is the silent failure the budget
    logic exists to prevent."""
    dispatcher_path = _HOOKS_DIR / dispatcher
    best_effort = _best_effort(dispatcher_path)
    advisory = _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    hook_files = set(_hook_files_list(dispatcher_path))
    assert best_effort <= hook_files
    assert not best_effort & advisory
    for name in best_effort:
        source = (_HOOKS_DIR / name).read_text(encoding="utf-8")
        assert "permissionDecision" in source, f"{name} cannot ask; mark it advisory"
        assert not _can_block(source), (
            f"{name} can block, so it must be enforcing, never best-effort"
        )


def _can_block(source: str) -> bool:
    """A `return 2` from `main()`, or an exit with status 2 anywhere."""
    return bool(
        re.search(r"^\s*return 2\b", source, re.M)
        or re.search(r"\b(?:sys\.)?exit\(\s*2\s*\)", source)
    )


@pytest.mark.parametrize(
    "source",
    ["def main():\n    return 2\n", "sys.exit(2)\n", "    exit( 2 )\n", "raise SystemExit(sys.exit(2))\n"],
)
def test_the_block_detector_sees_every_way_to_exit_2(source):
    assert _can_block(source)


def test_the_block_detector_is_silent_on_an_ask_hook():
    assert not _can_block((_HOOKS_DIR / "ask-broad-git-add.py").read_text(encoding="utf-8"))
    assert not _can_block("sys.exit(main())\nreturn 20\nsys.exit(21)\n")


def test_skippable_hooks_run_after_every_enforcing_hook_in_the_bash_dispatcher():
    """Order is the Bash dispatcher's backstop: a skippable hook that runs before
    an enforcing one spends budget the enforcing one may need. Moving the 4 s
    broad-add probe ahead of the destructive-git hook spends budget that hook's
    probes may need, and a killed handler lets the call through."""
    dispatcher_path = _HOOKS_DIR / "dispatch-bash-pretooluse.py"
    order = _hook_files_list(dispatcher_path)
    skippable = _named_collection(dispatcher_path, "_ADVISORY_HOOKS") | _best_effort(dispatcher_path)
    enforcing = [i for i, name in enumerate(order) if name not in skippable]
    skipped = [i for i, name in enumerate(order) if name in skippable]
    assert enforcing and skipped
    assert max(enforcing) < min(skipped), (
        f"a skippable hook runs before an enforcing one in {order}"
    )


def test_the_bash_dispatcher_declares_the_git_probing_ask_hooks_best_effort():
    # Non-vacuity for the test above. These hooks were declared best-effort when
    # the enforcing hooks spent the whole budget. 6s is free since
    # `ask-destructive-git.py`'s probes share one deadline, but only for a hook
    # declaring `HOOK_READS_COMMAND_ONLY`; both of these read wrapper parts too
    # (`test_per_part_enforcing_hooks_spawn_nothing`).
    assert _best_effort(_HOOKS_DIR / "dispatch-bash-pretooluse.py") == {
        "ask-broad-git-add.py", "ask-staged-debug-tag.py",
    }


def test_the_bash_dispatcher_runs_the_commit_message_hook_as_enforcing():
    # Enforcing, not best-effort: it costs nothing against the budget (no
    # subprocess), and it can block, which a best-effort hook never may.
    dispatcher_path = _HOOKS_DIR / "dispatch-bash-pretooluse.py"
    name = "block-dishonest-commit.py"
    assert name in _hook_files_list(dispatcher_path)
    assert name not in _named_collection(dispatcher_path, "_ADVISORY_HOOKS") | _best_effort(dispatcher_path)
    assert _can_block((_HOOKS_DIR / name).read_text(encoding="utf-8"))
    assert _cost(dispatcher_path, name) == 0.0


def test_the_bash_dispatcher_runs_the_text_guard_as_enforcing():
    # Enforcing, not best-effort or advisory: it reads only the command text, so
    # it costs nothing against the budget, and it can block, which a skippable
    # hook must never do.
    dispatcher_path = _HOOKS_DIR / "dispatch-bash-pretooluse.py"
    assert "guard-bash-text.py" in _hook_files_list(dispatcher_path)
    assert "guard-bash-text.py" not in _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    assert "guard-bash-text.py" not in _best_effort(dispatcher_path)
    assert _changes_the_outcome((_HOOKS_DIR / "guard-bash-text.py").read_text(encoding="utf-8"))
    assert _cost(dispatcher_path, "guard-bash-text.py") == 0.0


def test_the_edit_write_dispatcher_runs_the_plugin_cache_hook_as_enforcing():
    # Enforcing, not best-effort: it costs nothing against the budget (no
    # subprocess), and a missed install-copy edit leaves no trace to recover.
    dispatcher_path = _HOOKS_DIR / "dispatch-edit-write-pretooluse.py"
    assert "ask-plugin-cache-edit.py" in _hook_files_list(dispatcher_path)
    assert "ask-plugin-cache-edit.py" not in _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    assert _best_effort(dispatcher_path) == set()
    assert _changes_the_outcome((_HOOKS_DIR / "ask-plugin-cache-edit.py").read_text(encoding="utf-8"))
    assert _cost(dispatcher_path, "ask-plugin-cache-edit.py") == 0.0


def test_the_edit_write_dispatcher_runs_the_checkpoint_secret_hook_as_enforcing():
    # Enforcing, not best-effort: it is pure text inspection (no subprocess), and
    # a secret it misses is committed into git history.
    dispatcher_path = _HOOKS_DIR / "dispatch-edit-write-pretooluse.py"
    order = _hook_files_list(dispatcher_path)
    assert "ask-secret-in-checkpoint.py" in order
    assert order[-1] == "block-worktree-path-escape.py"
    assert "ask-secret-in-checkpoint.py" not in _named_collection(dispatcher_path, "_ADVISORY_HOOKS")
    assert _best_effort(dispatcher_path) == set()
    assert _changes_the_outcome((_HOOKS_DIR / "ask-secret-in-checkpoint.py").read_text(encoding="utf-8"))
    assert _cost(dispatcher_path, "ask-secret-in-checkpoint.py") == 0.0


def test_the_outcome_detector_is_not_vacuous():
    # A structural guard that matches nothing passes forever. Pin that the
    # detector actually recognizes both shapes it claims to cover, so a future
    # refactor of the hooks cannot quietly turn the test above into a no-op.
    assert _changes_the_outcome((_HOOKS_DIR / "block-cd-in-bash.py").read_text(encoding="utf-8"))
    assert _changes_the_outcome((_HOOKS_DIR / "ask-destructive-git.py").read_text(encoding="utf-8"))
    assert not _changes_the_outcome(
        (_HOOKS_DIR / "warn-stacked-pr-merge.py").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("dispatcher", _DISPATCHERS)
def test_dispatcher_caps_its_output(dispatcher):
    # The 10,000-char cap applies to what the PROCESS prints, and only the
    # dispatcher sees the concatenation of every hook's output, so this is the
    # one place it can be enforced. Structural: a dispatcher that stops routing
    # through the shared loop, or a loop that stops routing through the shared
    # helpers, has re-opened the gap.
    source = (_HOOKS_DIR / dispatcher).read_text(encoding="utf-8")
    assert "run_dispatch(" in source, f"{dispatcher} must run its guards through run_dispatch"
    lib = ast.parse((_HOOKS_DIR / "_dispatch_lib.py").read_text(encoding="utf-8"))
    loop = ast.unparse(next(
        n for n in lib.body if isinstance(n, ast.FunctionDef) and n.name == "run_dispatch"
    ))
    assert "compose_output(preamble, must_keep=result.stderr)" in loop, (
        "run_dispatch must route a block's stderr through compose_output so the "
        "block reason is budgeted ahead of advisory text"
    )
    assert "fit_json_payload(" in loop, "run_dispatch must cap its stdout payload"


# --------------------------------------------------------------------------- #
# The interpreter probe -- hooks/probe-python.sh
#
# The previous form was `command -v python3 || command -v py || command -v
# python`. On Windows `python3` commonly resolves to the Store alias stub, which
# EXISTS and is executable — so `command -v` succeeds, the fallbacks never fire,
# and every dispatched hook is invoked through an interpreter that cannot run
# it. The hook then exits non-zero with no output, which for a PreToolUse hook
# is indistinguishable from "ran and allowed": the whole guard set silently does
# nothing. Reproduced with a non-functional `python3` first on PATH.
#
# The probe was inlined into all five commands (plus a `_pyexe` reference copy)
# until it moved into its own file. These tests therefore split in two: the
# WIRINGS are checked for reaching the script, and the SCRIPT is checked for the
# properties that used to be substring-asserted five times over.
# --------------------------------------------------------------------------- #

_PROBE_SH = _HOOKS_DIR / "probe-python.sh"


def _wiring_commands() -> list[str]:
    import json
    data = json.loads((_HOOKS_DIR / "hooks.json").read_text(encoding="utf-8"))
    return [h["command"] for ev in data["hooks"].values() for m in ev for h in m["hooks"]]


def _probe_source() -> str:
    return _PROBE_SH.read_text(encoding="utf-8")


def _probe_code() -> str:
    """The probe with comment lines stripped.

    Substring assertions against the whole file are a trap this repo has already
    paid for: half of `probe-python.sh` is rationale prose that QUOTES the code
    it explains, so `"exit 1" in src` matches the header comment even after the
    real `exit 1` becomes `exit 0`. Assert against code, not against prose.
    """
    return "\n".join(
        line for line in _probe_source().splitlines()
        if not line.lstrip().startswith("#")
    )


def test_every_wiring_sources_the_shared_probe():
    """Replaces `test_every_wiring_shares_one_probe`, which held five inlined
    copies equal to a sixth reference copy -- they had drifted from it once
    already. One file cannot drift from itself; what can still break is a wiring
    that stops reaching it, or reaches a different path."""
    for cmd in _wiring_commands():
        assert cmd.startswith("PYEXE=;"), (
            "a wiring can inherit a stale PYEXE when the probe does not run:\n" + cmd[:120]
        )
        assert '. "$_cla_probe"' in cmd and "/hooks/probe-python.sh" in cmd, (
            "a wiring does not source the shared probe:\n" + cmd[:200]
        )
        assert '"$PYEXE" "${CLAUDE_PLUGIN_ROOT}/hooks/' in cmd, (
            "a wiring does not run its hook through the probed interpreter:\n" + cmd[:200]
        )


def test_every_wiring_is_byte_identical_up_to_its_hook():
    """Restores the job the deleted `test_every_wiring_shares_one_probe` did.

    Extracting the probe deduplicated the probe BODY but left a ~200-char
    prologue -- the clear, the source, the postcondition clause -- copied into all
    five commands. A mutation run deleting `exit 1` from ONE wiring's clause left
    the whole suite green, because the only executed test reads
    `hooks.PreToolUse[0]` and the only text test asserted a substring that
    survived the deletion. One set-equality assertion closes all five at once.
    """
    prologues = {c.split('; "$PYEXE"')[0] for c in _wiring_commands()}
    assert len(prologues) == 1, (
        f"{len(prologues)} distinct probe prologues across the wirings; they must "
        "be identical or a fix reaches only some of them:\n"
        + "\n---\n".join(sorted(prologues))
    )


def test_every_wiring_checks_the_postcondition_not_the_source_status():
    """`. probe || { ... }` misses the case extraction created: a probe file that
    is PRESENT but empty. `.` returns 0 on a zero-byte file, so the clause never
    fires and the wiring runs `"" some-hook.py` -- measured rc=127 on bash, sh and
    dash, with the tool call proceeding. Guarding the source with `[ -r ... ]`
    additionally stops `.` from failing at all, which matters because sh and dash
    abort on a failed `.` and never reach a trailing clause.
    """
    for cmd in _wiring_commands():
        assert '[ -r "$_cla_probe" ] && . "$_cla_probe"' in cmd, (
            "a wiring lets a failed `.` abort sh/dash before its message:\n" + cmd[:200]
        )
        assert '[ -x "$PYEXE" ] ||' in cmd, (
            "a wiring trusts the source's exit status instead of the postcondition, "
            "so an empty probe file runs the hook with no interpreter. `-x` and not "
            "`-n`: a CRLF probe under dash sets PYEXE to a bare carriage return, "
            "which is non-empty and useless, and `-x \"\"` is false anyway so `-x` "
            "subsumes the emptiness check:\n" + cmd[:200]
        )
        assert "NOT running" in cmd and "exit 1;" in cmd, (
            "a wiring proceeds silently when $PYEXE is unset:\n" + cmd[:200]
        )


def test_the_probe_has_no_carriage_returns():
    """A CRLF checkout disables every guard hook in the plugin.

    A shell reads `\\r` as content, not as a line ending, so a CRLF probe fails on
    its first statement with `$'\\r': command not found`, leaves $PYEXE unset, and
    every wiring stops working -- the silent degradation the probe exists to
    prevent, reintroduced by a checkout setting. This repo has
    `core.autocrlf=true`; `.gitattributes` pins `hooks/*.sh` to LF because of it.

    This test is the half that ships: `.gitattributes` lives at the SOURCE repo
    root and does not govern a consuming repo's checkout, but the plugin's own
    test scope travels with the plugin.
    """
    assert b"\r" not in _PROBE_SH.read_bytes(), (
        f"{_PROBE_SH.name} has CRLF line endings; no shell can source it, so "
        "every guard hook is silently disabled. Check .gitattributes and re-checkout."
    )


def test_probe_runs_each_interpreter_candidate_before_accepting_it():
    """`command -v` only proves a name resolves, not that it works.

    Asserting the VERSION via stdout, not merely running `-c "import sys"`: that
    weaker check succeeds on Python 2.7 and on any wrapper that swallows `-c`,
    so a stub exiting 0 for everything was still accepted. A silent stub prints
    nothing and a Python 2 prints `0`, so both now fail the comparison.
    """
    code = _probe_code()
    assert "sys.version_info" in code, "the probe accepts an interpreter unversioned"
    assert "sys.stdout.buffer.write" in code, (
        "version must be asserted via STDOUT, and as BYTES: `print` emits `1\\r\\n` "
        "on Windows and dash does not strip the CR from a command substitution, so "
        "the print form rejected a working Python 3.13 under dash"
    )
    assert '") = 1 ]' in code or '" = 1 ]' in code, (
        "the version result must be compared against exactly 1"
    )


def test_probe_clears_pyexe_before_probing():
    """REGRESSION guard. The loop only assigns on success, so without an explicit
    clear `$PYEXE` reads whatever the parent exported and the probe hands every
    hook to it. Executed counterpart: `test_probe_rejects_a_stale_exported_pyexe`."""
    body = [
        line for line in _probe_source().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert body and body[0] == "PYEXE=", (
        "the probe can inherit a stale PYEXE from the environment; first "
        f"non-comment line is {body[0] if body else '<empty>'!r}"
    )


def test_probe_announces_failure_and_exits_non_zero():
    """Still fail-open -- only exit 2 blocks a tool call -- but stderr from an
    exit-0 hook reaches the debug log only. `_dispatch_lib` documents that
    contract and both dispatchers follow it; the probe was the one place that
    regressed to stderr + exit 0, so its own "announced rather than silent"
    comment was false.

    Asserted against `_probe_code()`, not the raw source. A mutation run changed
    the real `exit 1` to `exit 0` and this test still passed, because the header
    comment contains the words "`exit 1`s the CALLING shell". Same substring,
    different line -- the exact class of survivor that let a deleted install path
    through elsewhere in this file.
    """
    code = _probe_code()
    assert "NOT running" in code, "the probe degrades silently when nothing is usable"
    assert ">&2" in code and "exit 1" in code, (
        "refusal must reach stderr AND exit non-zero, or it lands in the debug log only"
    )
    assert "exit 0" not in code, "the probe must never refuse with a zero exit"


def test_the_refusal_message_names_the_escape_hatch():
    """A user whose interpreter is somewhere stages 2 and 3 do not look needs to
    be told what to do about it, in the message they actually see."""
    src = _probe_source()
    assert "Set CLA_PYTHON" in src, (
        "the refusal message does not tell the user how to fix it"
    )


def test_probe_does_not_use_the_bare_command_v_chain():
    """The exact shape that shipped broken. Pinned by text because the failure
    is invisible at runtime on a machine where `python3` happens to work."""
    assert "command -v python3 2>/dev/null || command -v py" not in _probe_source(), (
        "the probe reverted to the trust-the-first-name form"
    )


def test_probe_tries_the_candidate_names_in_the_same_order():
    """The candidate ORDER is the load-bearing part of stage 2.

    `python3` first matters on Windows, where it commonly resolves to the Store
    alias stub: the probe RUNS each candidate rather than trusting the first
    name that resolves, so a stub that cannot execute is skipped instead of
    silently disabling every dispatched hook.

    The `break` is half of it and is asserted separately: without it the LAST
    working name wins, and this header assertion cannot see that. Executed
    counterpart: `test_the_first_working_candidate_name_wins`.
    """
    code = _probe_code()
    assert "for _c in python3 py python" in code
    assert "PYEXE=$_p; break" in code, (
        "without the break the last working candidate wins, not the first"
    )


def test_probe_searches_install_locations_off_path():
    """The three NAMES are not enough, and the failure is invisible from pytest.

    Measured on one Windows machine: the hook's PATH and the PATH a tool call
    sees are different, and the real interpreter is on the second but not the
    first. Under the hook's PATH `python3` is a wrapper delegating to `python`,
    which there is the Store alias stub; `py` is absent; `python` is the same
    stub. All three fail the version assertion, the probe reports that nothing
    is usable, and every dispatched hook stops running.

    `test_probe_still_selects_a_working_interpreter` cannot catch this -- it runs
    the probe under the TEST process's PATH, which has a real python on it.

    Both families are asserted because the defect is not Windows-specific: a hook
    PATH missing `/usr/local/bin` fails the same way. An unmatched glob stays
    literal, `-x` is then false, and the entry is skipped -- so each family is
    inert on the other's platform.

    EVERY location is pinned individually, against CODE and not against the file.
    This assertion has now been fooled TWICE by the same trick, which is why it
    reads `_probe_code()`:

    - v1 asserted `"Python3*/python.exe" in src` once. Deleting the per-user
      Windows path -- the single location that fixed the machine this defect came
      from -- still passed, because the all-users path two lines down matches the
      same substring.
    - v2 pinned all six, but against `_probe_source()`. Deleting `/usr/bin/python3`
      still passed, because the COMMENT above the list names it as an example.

    Dropping a location should cost a second edit here, on purpose.
    """
    src = _probe_code()
    expected = (
        '"$HOME"/AppData/Local/Programs/Python/Python3*/python.exe',  # per-user installer
        "/c/Program\\ Files/Python3*/python.exe",                     # all-users installer
        "/c/Python3*/python.exe",                                     # legacy root install
        "/opt/homebrew/bin/python3",                                  # Apple Silicon Homebrew
        "/usr/local/bin/python3",                                     # Intel Homebrew, /usr/local
        "/usr/bin/python3",                                           # system python
    )
    missing = [p for p in expected if p not in src]
    assert not missing, f"stage 3 no longer searches: {missing}"


# --------------------------------------------------------------------------- #
# No synced-core hook may prescribe a branch NAMING CONVENTION
#
# `guard-worktree-isolation.py` told the user to run
# `git worktree add ... -b feature/<task>`. These hooks are synced core, so a
# consuming repo whose convention is e.g. `claude/fix/...` had an ENFORCING hook
# instructing it to create a branch its own rules forbid — and no way to correct
# that downstream. It did not even match this plugin's own tooling, which uses
# `manual_worktree.DEFAULT_BRANCH_PREFIX` (`worktree-`).
#
# Reported by a consumer, which also noted the existing test would not have
# caught it: it asserted only `returncode == 2` and `"worktree" in stderr`,
# leaving the remediation command itself unpinned.
# --------------------------------------------------------------------------- #


def _runtime_string_constants(path):
    """Every string literal in the module EXCEPT docstrings.

    Docstrings are prose for a maintainer and may legitimately use a concrete
    example; a runtime string is what the user is actually told to run.
    """
    import ast
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                if isinstance(body[0].value.value, str):
                    docstrings.add(id(body[0].value))
    return [
        n.value for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
    ]


def test_no_hook_prescribes_a_branch_naming_convention_at_runtime():
    import re
    # Scoped to what follows the BRANCH flag. An earlier, broader form also
    # flagged `.claude/worktrees/<task>` — a directory this plugin owns and is
    # entitled to name (`manual_worktree.DEFAULT_WORKTREE_DIR`), not a
    # convention imposed on the consuming repo. The defect is specifically
    # telling someone what to call their BRANCH.
    prescriptive = re.compile(r"-b\s+(?!<)[\w.-]+/?[\w.-]*")
    offenders = []
    for hook in sorted(_HOOKS_DIR.glob("*.py")):
        for s in _runtime_string_constants(hook):
            for m in prescriptive.finditer(s):
                offenders.append(f"{hook.name}: {m.group(0)!r} in {s[:60]!r}")
    assert not offenders, (
        "a synced-core hook prescribes a branch naming convention the consuming "
        "repo may forbid; say `<branch>` or point at /cla:new-worktree instead:\n"
        + "\n".join(offenders)
    )


# --------------------------------------------------------------------------- #
# The interpreter probe -- EXECUTED, not substring-asserted
#
# Every prior test of this probe checked that hooks.json CONTAINS certain text.
# A probe with an unbalanced quote, a `break` in the wrong scope, or a stale
# variable passes all of those. A consuming repo measured three real defects in
# it that substring assertions could not see.
# --------------------------------------------------------------------------- #

import shutil
import subprocess as _sp


def _probe_prefix() -> str:
    """The probe half of a wiring's command, up to the interpreter invocation.

    Taken from the LIVE wiring rather than hand-written, so these executed tests
    exercise the same text a hook actually runs. Reading only wiring [0] is safe
    ONLY because `test_every_wiring_is_byte_identical_up_to_its_hook` proves the
    other four are the same string; without that, this samples one of five.
    """
    cfg = json.loads((_HOOKS_DIR / "hooks.json").read_text(encoding="utf-8"))
    cmd = cfg["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    return cmd.split('; "$PYEXE"')[0]


# The wiring expands ${CLAUDE_PLUGIN_ROOT}; these tests pass a restricted env, so
# they must supply it. Forward slashes because a POSIX shell reads `C:\...`
# backslashes as escapes -- `C:/...` it resolves.
_PLUGIN_ROOT_SH = str(_PLUGIN_ROOT).replace("\\", "/")

_BASH = shutil.which("bash")

# Claude Code runs a hook command through `sh -c` on macOS/Linux and Git Bash on
# Windows, so testing only `bash` tests neither documented production shell
# exactly. The three disagree in ways this probe has already been bitten by:
# `sh` and `dash` abort on a failed `.` where bash continues, and `dash` does NOT
# strip the CR from a command substitution, which silently rejected a working
# Python 3.13 until the version check moved to a byte write. Tests that assert
# SHELL-DEPENDENT behaviour parametrise over whichever of these exist.
_SHELLS = [p for p in (shutil.which(n) for n in ("bash", "sh", "dash")) if p]


def _shell_ids(path):
    from pathlib import Path as _P
    return _P(path).stem


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_rejects_a_stale_exported_pyexe(tmp_path):
    """REGRESSION. The loop only assigns on success, so without an explicit
    clear `${PYEXE:-}` reads whatever the parent exported -- and the probe then
    hands every hook to it. The form this replaced (`PYEXE=$(command -v ...)`)
    always overwrote, so this was a regression.

    (This docstring used to add "and it drifts from both launchers, which do
    clear it." Neither `cla` nor `cla.cmd` mentions PYEXE or probes for an
    interpreter at all -- `grep -n "PYEXE\\|python" cla cla.cmd` returns nothing.
    There is no launcher behaviour to drift from.)

    PATH must therefore contain no USABLE interpreter, which is why it points at
    an empty directory. Not `PATH=""` -- some shells read an empty PATH as the
    cwd, which is not the state this needs. And not a real system directory: the
    refusal fires whenever the loop ends with `PYEXE` unset, which includes an
    interpreter that was found but failed the >=3.8 check (the case the next test
    covers), but a directory holding a WORKING python defeats this test
    specifically, because the loop's `PYEXE=$p` then overwrites the stale value
    and the missing-clear regression becomes invisible. `/usr/bin` is exactly
    such a directory on macOS, where `/usr/bin/python3` is a working interpreter.

    An empty directory needs nothing on PATH to work: on the refusal path the
    probe runs only `command -v`, `[` and `echo`, all builtins in bash and in
    every POSIX sh, and never reaches the `"$p" -c ...` liveness call."""
    empty = tmp_path / "empty-path"
    empty.mkdir()
    # CLA_PY_SEARCH empty suppresses stage 3, the install-location search.
    # Without it the probe finds an interpreter off PATH entirely and the refusal
    # path -- the only path this test examines -- is never reached. Three of the
    # six stage-3 defaults (`/usr/bin/python3`, `/usr/local/bin/python3`,
    # `/opt/homebrew/bin/python3`) are unconditional absolute paths that exist on
    # a normal macOS or Linux box, so poisoning PATH is not enough: stage 3 has
    # to be switched OFF. (An earlier version of this note blamed the
    # `"$HOME"/AppData` glob and claimed bash supplies HOME from the passwd entry
    # when absent. It does not -- `env -i bash -c 'echo $HOME'` prints nothing --
    # and that glob is the one entry that is NOT the problem.)
    env = {
        "PATH": str(empty),
        "PYEXE": "/definitely/not/a/python",
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert "SELECTED:/definitely/not/a/python" not in r.stdout
    assert r.returncode == 1, "must refuse, and non-zero so the notice reaches the transcript"
    assert "NOT running" in r.stderr


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_refuses_a_python_that_is_not_an_executable_file(tmp_path):
    """`command -v` names a shell function, not a file. A working `python3`
    function in the calling shell passes the version check, so only the
    refusal's `-x` stops `$PYEXE` from being a bare name no hook can exec by path.
    PATH and stage 3 as in the stale-PYEXE test: nothing else to find.

    The probe is sourced directly: every wiring re-checks `[ -x "$PYEXE" ]`
    after it, which would hide the probe's own check. This holds the probe's
    stated postcondition, not the wiring's."""
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": "",
        "CLA_PROBE_NO_CACHE": "1",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    real = Path(sys.executable).as_posix()
    script = f'python3() {{ "{real}" "$@"; }}; . "{_PROBE_SH.as_posix()}"; echo "SELECTED:$PYEXE"'
    r = _sp.run([_BASH, "-c", script],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert "SELECTED:python3" not in r.stdout
    assert r.returncode == 1 and "NOT running" in r.stderr


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_rejects_an_interpreter_that_exits_zero_for_everything(tmp_path):
    """A liveness check of `-c "import sys"` succeeds on Python 2.7 and on any
    wrapper that swallows `-c`. Asserting the version VIA STDOUT rejects both:
    a silent stub prints nothing, a Python 2 prints 0.

    PATH is the stub dir ALONE. It previously also held `/usr/bin`, which the
    probe reaches: the loop falls through the rejected `python3` stub to `py`,
    then to `python`, and `/usr/bin/python` is a working 3.8+ interpreter on any
    distro with `python-is-python3` -- the probe then exits 0 and both asserts
    below fail. That never fired on macOS only because `/usr/bin/python` was
    removed in 12.3. Nothing here needs `/usr/bin`: the stub carries its own
    `#!/bin/sh`, which the kernel resolves absolutely."""
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    # See the note in the previous test: empty CLA_PY_SEARCH suppresses stage 3,
    # which would otherwise satisfy the probe off PATH and hide the stub
    # rejection this test exists to prove.
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert "SELECTED:" not in r.stdout or "SELECTED:\n" in r.stdout
    assert r.returncode == 1


def _real_interpreter() -> str:
    """An absolute path to a KNOWN-GOOD interpreter, in a form a POSIX shell
    resolves.

    `sys.executable`, deliberately, and not `command -v python3`: on the machine
    that produced this whole defect the first `python3` on PATH is a wrapper that
    delegates to `python`, so it fails the version check the moment PATH is
    poisoned -- and these tests poison PATH on purpose. The process running
    pytest is by definition a real Python.
    """
    import sys
    return sys.executable.replace("\\", "/")


def _inherited_env(**overrides) -> dict:
    """The real environment plus CLAUDE_PLUGIN_ROOT, for the tests that want a
    normal PATH rather than a poisoned one."""
    import os
    env = dict(os.environ)
    env["CLAUDE_PLUGIN_ROOT"] = _PLUGIN_ROOT_SH
    env.update(overrides)
    return env


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_a_warm_cache_does_not_survive_a_poisoned_path(tmp_path):
    """The interpreter cache keys on PATH, and this is what proves it.

    Every other poisoned-PATH test in this file builds its env from scratch and
    omits HOME, so the cache file resolves under an empty prefix, is unreadable,
    and never participates. They therefore pass whether or not PATH is in the
    key — a vacuous pass on the one property that keeps the cache from handing a
    poisoned run an interpreter found under a different PATH.

    So this one gives the probe a REAL, writable HOME: it warms the cache under
    a good PATH, confirms the file exists, then poisons PATH with the same stub
    the sibling test uses and requires the same refusal. Remove PATH from the key
    in `probe-python.sh` and this is the only test in the suite that goes red.
    """
    home = tmp_path / "home"
    home.mkdir()
    home_sh = str(home).replace("\\", "/")

    # CLA_PY_SEARCH is set EMPTY on both runs so PATH is the only difference
    # between them. Without this the cache misses on the search-list component
    # instead, and the test passes with PATH absent from the key — measured: the
    # mutant `[ -n "$_c_path" ]` survived the whole suite until this line existed.
    # CLA_PROBE_CACHE="" opts out of the conftest's autouse relocation: the
    # probe's `:-` expansion treats empty as unset, so the cache resolves under
    # the HOME below — which is this test's whole subject.
    warm = _inherited_env(HOME=home_sh, CLA_PY_SEARCH="", CLA_PROBE_CACHE="")
    r1 = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                 capture_output=True, text=True, encoding="utf-8", errors="replace", env=warm)
    assert r1.returncode == 0, f"could not warm the cache: {r1.stderr}"
    cache = home / ".cache" / "cla" / "pyexe"
    assert cache.exists(), "the probe wrote no cache, so this test proves nothing"

    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)

    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
        "HOME": home_sh,  # the cache IS readable here — that is the point
        # Built from scratch, so it never carried the autouse relocation; set
        # explicitly anyway so the opt-out is visible in both halves of the test.
        "CLA_PROBE_CACHE": "",
    }
    r2 = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                 capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r2.returncode == 1, (
        "a cache built under a different PATH was reused under a poisoned one — "
        "the probe handed out an interpreter it did not find"
    )
    assert "SELECTED:" not in r2.stdout or "SELECTED:\n" in r2.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_the_cache_actually_skips_the_version_check_when_warm(tmp_path):
    """Non-vacuity partner: the cache must be reachable at all.

    Without this, the test above passes trivially on a probe whose cache never
    works — refusing under a poisoned PATH for the ordinary reason rather than
    because the key held. Asserts a second run reuses the file rather than
    rewriting it, which is the observable difference between a hit and a miss.
    """
    home = tmp_path / "home"
    home.mkdir()
    # Same opt-out as the test above — this one asserts the cache file appears
    # under HOME and is reused, so it must be the HOME-derived path.
    env = _inherited_env(HOME=str(home).replace("\\", "/"), CLA_PROBE_CACHE="")
    cache = home / ".cache" / "cla" / "pyexe"

    r1 = _sp.run([_BASH, "-c", _probe_prefix()], capture_output=True, text=True,
                 encoding="utf-8", errors="replace", env=env)
    assert r1.returncode == 0, r1.stderr
    assert cache.exists()
    first = cache.stat().st_mtime_ns
    marker = cache.read_text(encoding="utf-8")

    r2 = _sp.run([_BASH, "-c", _probe_prefix()], capture_output=True, text=True,
                 encoding="utf-8", errors="replace", env=env)
    assert r2.returncode == 0, r2.stderr
    assert cache.read_text(encoding="utf-8") == marker, "the warm run rewrote the cache"
    assert cache.stat().st_mtime_ns == first, (
        "the warm run rewrote the cache, so it missed rather than hit"
    )


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_probe_still_selects_a_working_interpreter():
    """Non-vacuity partner: the two tests above pass trivially if the probe
    rejects everything.

    Weaker evidence than it looks, and the comment is the point: this runs under
    the TEST process's PATH. The defect that produced stage 3 was a hook PATH on
    which every name failed while this test stayed green.
    """
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env())
    assert r.returncode == 0, r.stderr
    assert re.search(r"SELECTED:\S+", r.stdout), r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_stage_three_finds_an_interpreter_that_is_not_on_path(tmp_path):
    """The whole reason stage 3 exists, exercised rather than asserted by text.

    PATH holds nothing usable, so stages 1 and 2 must fail; CLA_PY_SEARCH then
    points stage 3 at a real interpreter by absolute path. Without a stage 3 this
    refuses -- which is exactly what shipped, and what killed every guard hook on
    a machine whose hook PATH differed from its tool PATH.
    """
    interpreter = _real_interpreter()
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": interpreter,
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_cla_python_overrides_a_working_path_interpreter():
    """The escape hatch has to WIN, or it is not an escape hatch. PATH here is
    the normal one, so stage 2 would succeed; CLA_PYTHON must be taken first."""
    interpreter = _real_interpreter()
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLA_PYTHON=interpreter))
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
@pytest.mark.parametrize("bad", ["stub", "missing"])
def test_an_unusable_cla_python_refuses_loudly(tmp_path, bad):
    """An override is not a bypass, AND it is not silently discardable.

    Two halves. The stub must not be accepted -- that is the bypass half, and it
    was already covered. The new half is that an unusable CLA_PYTHON must REFUSE
    rather than fall through to stages 2 and 3: this variable is what a user
    reaches for BECAUSE the automatic stages picked wrong, so falling through
    hands every hook the interpreter they were trying to replace, with no signal.
    Observed for real during review -- a known-good `sys.executable` passed as
    CLA_PYTHON came back as a DIFFERENT interpreter with exit status 0.

    The previous assertion was `str(stub) not in r.stdout` alone: an absence, with
    no returncode check, so a probe that silently substituted another interpreter
    passed it.
    """
    if bad == "stub":
        target = tmp_path / "fake-python"
        target.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        target.chmod(0o755)
        target = str(target)
    else:
        target = "/definitely/not/a/python"
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLA_PYTHON=target))
    assert target not in r.stdout, "an unusable CLA_PYTHON was accepted"
    assert r.returncode == 1, (
        "an unusable CLA_PYTHON was silently discarded and some other interpreter "
        f"used instead: rc={r.returncode} stdout={r.stdout!r}"
    )
    assert "SELECTED:" not in r.stdout, r.stdout
    assert "CLA_PYTHON" in r.stderr, "the refusal does not name the variable at fault"


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_stage_two_rejects_a_stub_and_stage_three_rescues(tmp_path):
    """The real-world scenario stage 3 was written for, which no other test hits.

    Every other stage-3 test poisons PATH with an EMPTY directory, so stage 2
    finds nothing. The measured defect was different and worse: stage 2 found
    `python3`, RAN it, rejected it, and had nowhere left to look. This exercises
    that exact transition.
    """
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    interpreter = _real_interpreter()
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": interpreter,
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_the_stage_three_DEFAULT_list_is_actually_applied(tmp_path):
    """The default `set --` branch had never executed in any test, on any machine.

    Every other stage-3 test sets CLA_PY_SEARCH, which REPLACES the default list --
    so a mutation making the default branch unreachable left its text byte-identical
    and the suite green. This leaves CLA_PY_SEARCH unset and points HOME at a fake
    Windows install tree, which also exercises the `"$HOME"/...` quoting and the
    "an unmatched glob stays literal, `-x` is then false, entry skipped" claim for
    the five entries that do not match.
    """
    home = tmp_path / "home"
    install = home / "AppData/Local/Programs/Python/Python312"
    install.mkdir(parents=True)
    shim = install / "python.exe"
    # Not a real python: the probe only asks for one byte on stdout, so a shim is
    # a faithful stand-in and keeps the test off the machine's actual installs.
    shim.write_text("#!/bin/sh\nprintf 1\n", encoding="utf-8")
    shim.chmod(0o755)
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "HOME": str(home).replace("\\", "/"),
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert "AppData/Local/Programs/Python/Python312/python.exe" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_cla_py_search_takes_a_multi_entry_list(tmp_path):
    """`set -- $CLA_PY_SEARCH` is deliberately unquoted so the value splits and
    globs. Every other test passes exactly ONE path, so quoting it -- the natural
    "fix" a reviewer or linter would suggest -- would break multi-entry search
    with no test failing. First entry is a dud, so selection proves the loop
    continued rather than stopping at entry one.
    """
    empty = tmp_path / "empty-path"
    empty.mkdir()
    interpreter = _real_interpreter()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": f"/nope/python3 {interpreter}",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}" in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_stage_three_stops_at_its_first_match(tmp_path):
    """The stage-3 `break`, which no test could see and a mutation run proved it.

    Stage 3 runs in a command substitution and `printf`s the winner, so without
    the break EVERY working candidate is printed and `$PYEXE` becomes the paths
    concatenated. On this machine only one default matches, so the mutant was
    invisible; two entries in CLA_PY_SEARCH make it visible anywhere.

    The damage is bounded rather than silent -- `[ -x ]` on a concatenation fails,
    so the wiring refuses rather than running garbage -- which is why this is a
    correctness test and not a fail-open one.
    """
    empty = tmp_path / "empty-path"
    empty.mkdir()
    interpreter = _real_interpreter()
    # The same real interpreter twice: two matching entries, one expected result.
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": f"{interpreter} {interpreter}",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert f"SELECTED:{interpreter}\n" in r.stdout, (
        f"stage 3 did not stop at its first match; selected {r.stdout!r}"
    )


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_a_python_2_lookalike_that_prints_zero_is_rejected(tmp_path):
    """The half of the version claim no test covered.

    Three separate docstrings assert the check rejects "a Python 2, which prints
    0" -- but every stub in this suite printed NOTHING, so only the silent-wrapper
    half was ever exercised, and weakening the comparison from `= 1` to
    "non-empty" survived a mutation run. This is the missing stub.
    """
    stub_dir = tmp_path / "stub"
    stub_dir.mkdir()
    stub = stub_dir / "python3"
    stub.write_text("#!/bin/sh\necho 0\n", encoding="utf-8")
    stub.chmod(0o755)
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 1, f"an interpreter printing 0 was accepted: {r.stdout!r}"
    assert "SELECTED:" not in r.stdout, r.stdout


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
def test_the_first_working_candidate_name_wins(tmp_path):
    """Executed counterpart to the candidate-ORDER assertion, which pins only the
    loop header. Two WORKING stubs, `python3` and `python`; without the `break`
    the loop runs to the end and `python` wins. `python3` first is the whole point
    on Windows, where the later names are commonly the Store alias stub.
    """
    stub_dir = tmp_path / "stubs"
    stub_dir.mkdir()
    for name in ("python3", "python"):
        s = stub_dir / name
        s.write_text("#!/bin/sh\nprintf 1\n", encoding="utf-8")
        s.chmod(0o755)
    env = {
        "PATH": str(stub_dir),
        "CLA_PY_SEARCH": "",
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([_BASH, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().endswith("python3"), (
        f"the candidate order or the break is broken; selected {r.stdout!r}"
    )


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
def test_sourcing_does_not_clobber_the_callers_positional_parameters(shell, tmp_path):
    """Stage 3's `set --` runs inside a command substitution for this reason.

    Sourced directly it rewrites the CALLING shell's `$@`, and only on the stage-3
    path -- so it manifests only on the machines that need stage 3, which are the
    ones already in trouble. Harmless with today's wirings, which pass no
    arguments; asserted so it stays that way.
    """
    empty = tmp_path / "empty-path"
    empty.mkdir()
    env = {
        "PATH": str(empty),
        "CLA_PY_SEARCH": _real_interpreter(),
        "CLAUDE_PLUGIN_ROOT": _PLUGIN_ROOT_SH,
    }
    r = _sp.run([shell, "-c", _probe_prefix() + '; echo "ARGS:[$*]"', "argv0", "alpha", "beta"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0, r.stderr
    assert "ARGS:[alpha beta]" in r.stdout, (
        f"sourcing the probe clobbered the caller's positional parameters: {r.stdout!r}"
    )


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
@pytest.mark.parametrize("damage", ["absent", "empty", "truncated", "directory"])
def test_wiring_refuses_when_the_probe_is_unusable(shell, damage, tmp_path):
    """Every way the probe file can fail to set $PYEXE, on every shell present.

    THREE separate defects live here, all measured:

    - `empty` and `truncated` are the failures EXTRACTION created. `.` returns 0
      on a zero-byte file, so the original `. probe || {...}` clause never fired
      and the wiring ran `"" some-hook.py` -- rc=127 on bash, sh AND dash, tool
      call proceeds, output `: command not found`, naming neither cla nor the
      probe. A truncated hooks.json was invalid JSON and loaded nothing; a
      truncated .sh degrades to silence. This is why the wiring checks
      `[ -n "$PYEXE" ]` rather than the source's exit status.
    - `absent` under sh/dash: both ABORT on a failed `.` and never reach a
      trailing clause, so on the shells Claude Code documents for macOS/Linux the
      plugin's own diagnostic was never printed. `[ -r "$_cla_probe" ]` keeps `.`
      from failing at all, so every shell reaches the same message.
    - `directory` is the same shape with a different cause, and is why the message
      says "missing or unusable" rather than "missing": the earlier wording named
      a cause it had not established, so a user who confirmed the file exists was
      actively misled.
    CRLF is deliberately NOT one of these cases -- it has its own test, because
    its correct outcome is shell-dependent rather than "refuse".

    Parametrised over shells because bash alone tests neither documented
    production shell exactly -- `sh -c` on macOS/Linux, Git Bash on Windows.
    """
    root = tmp_path / "root"
    probe = root / "hooks" / "probe-python.sh"
    if damage != "absent":
        probe.parent.mkdir(parents=True)

    def _write(text, newline="\n"):
        # newline= is load-bearing: Python's default on Windows rewrites every \n
        # to \r\n, which silently turned the `truncated` fixture into a CRLF one
        # and made it fail for the wrong reason. Each damage case must test the
        # ONE thing it names.
        with open(probe, "w", encoding="utf-8", newline=newline) as fh:
            fh.write(text)

    if damage == "empty":
        _write("")
    elif damage == "truncated":
        # Cut before the refusal block: a plausible partial write, and the shape
        # that returns 0 having set nothing.
        _write(_probe_source().split("# --- 1. explicit override")[0])
    elif damage == "directory":
        probe.mkdir()

    r = _sp.run([shell, "-c", _probe_prefix() + '; echo "SELECTED:$PYEXE"'],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                # PYEXE exported deliberately: without the wiring's own `PYEXE=;`
                # a probe that never runs leaves the parent's value in place and
                # the postcondition passes on a stale interpreter.
                env=_inherited_env(CLAUDE_PLUGIN_ROOT=str(root).replace("\\", "/"),
                                   PYEXE="/definitely/not/a/python"))
    assert r.returncode != 0, f"an unusable probe ({damage}) let the wiring proceed"
    assert "SELECTED:" not in r.stdout, r.stdout
    assert "NOT running" in r.stderr, (
        f"no cla diagnostic on {shell} for a {damage} probe; stderr={r.stderr!r}"
    )


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
def test_a_crlf_probe_never_yields_a_broken_interpreter(shell, tmp_path):
    """CRLF is a shell-dependent hazard, so the contract is not "refuses".

    Measured on this machine: Git Bash and its POSIX mode STRIP the CR and the
    probe works normally; dash does not, mis-parses the file, and -- before the
    postcondition moved from `-n` to `-x` -- left `PYEXE` holding a bare carriage
    return, which `-n` waved through so the wiring ran `<CR> some-hook.py`. That
    is how this test found a live fail-open.

    So two outcomes are acceptable and the third is not:
      OK   refuse, and say so
      OK   succeed with an interpreter that can actually run a hook
      NOT  succeed with something that cannot
    The `-c 'print("ALIVE")'` is what separates the second from the third -- it
    asserts the postcondition's whole purpose rather than its spelling.

    `.gitattributes` pins `hooks/*.sh` to LF in both this repo and the published
    plugin tree, so this should never fire in practice. It exists because that pin
    depends on a checkout setting, and this does not.
    """
    root = tmp_path / "root"
    probe = root / "hooks" / "probe-python.sh"
    probe.parent.mkdir(parents=True)
    with open(probe, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(_probe_source())

    cmd = _probe_prefix() + '; "$PYEXE" -c \'print("ALIVE")\''
    r = _sp.run([shell, "-c", cmd],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLAUDE_PLUGIN_ROOT=str(root).replace("\\", "/"),
                                   PYEXE="/definitely/not/a/python"))
    if r.returncode == 0:
        assert "ALIVE" in r.stdout, (
            f"{shell} accepted a CRLF probe's $PYEXE but it cannot run a hook; "
            f"stdout={r.stdout!r} stderr={r.stderr!r}"
        )
    else:
        assert "ALIVE" not in r.stdout, r.stdout


def test_the_probe_cache_is_relocated_away_from_the_real_home():
    """The autouse isolation fixture must actually be in force.

    Without it, every test here that builds an environment with `_inherited_env`
    points `probe-python.sh` at the developer's own `~/.cache/cla/pyexe` and
    writes it — one shared mutable file across xdist workers. That was measured,
    not supposed: deleting the file and running this module recreated it.

    Pinned as a test rather than left to the fixture, because a fixture that
    stops working is invisible. Everything downstream keeps passing; it just
    starts passing against the real home again.
    """
    import os
    relocated = os.environ.get("CLA_PROBE_CACHE")
    assert relocated, (
        "CLA_PROBE_CACHE is unset, so the probe resolves its cache under the real "
        "HOME — the autouse fixture in conftest.py is not in force"
    )
    real = (Path.home() / ".cache" / "cla" / "pyexe").resolve()
    assert Path(relocated).resolve() != real, relocated


def test_the_relocation_actually_reaches_the_probe_environment():
    """Non-vacuity partner: relocating the variable is useless if the helper that
    builds test environments does not carry it.

    `_inherited_env` copies `os.environ`, so this holds today — and would stop
    holding the moment it switched to an allowlist, silently, with the test above
    still green.
    """
    env = _inherited_env()
    assert env.get("CLA_PROBE_CACHE"), (
        "_inherited_env dropped CLA_PROBE_CACHE, so the isolation never reaches "
        "the shell the probe runs in"
    )
    real = str((Path.home() / ".cache" / "cla").resolve())
    assert real not in env["CLA_PROBE_CACHE"]


def test_an_empty_relocation_is_the_documented_opt_out():
    """`CLA_PROBE_CACHE=""` must fall back to HOME, not to a literal empty path.

    Two tests in this file rely on it to exercise the real cache mechanism. If
    the probe ever used `${CLA_PROBE_CACHE-...}` instead of `${CLA_PROBE_CACHE:-...}`,
    empty would stop meaning "unset", those two would silently stop testing the
    cache, and nothing else would notice.
    """
    src = _probe_source()
    assert "${CLA_PROBE_CACHE:-" in src, (
        "the probe no longer treats an empty CLA_PROBE_CACHE as unset; the "
        "opt-out used by the two cache tests is broken"
    )


# --------------------------------------------------------------------------- #
# The start stamp: CLA_HOOK_T0
# --------------------------------------------------------------------------- #

_READ_T0 = (
    '; "$PYEXE" -c \'import os, sys, time; v = os.environ.get("CLA_HOOK_T0"); '
    'sys.stdout.write(repr(v) + " " + repr(time.time()))\''
)


@pytest.mark.skipif(not _SHELLS, reason="no POSIX shell available")
@pytest.mark.parametrize("shell", _SHELLS, ids=_shell_ids)
def test_the_probe_exports_a_fresh_start_stamp_or_an_empty_one(shell):
    """Every shell gets a value the hook can trust: bash a fresh `$EPOCHREALTIME`,
    a shell without it the empty string. Never the stale value inherited from
    the environment, which belongs to some other call."""
    r = _sp.run([shell, "-c", _probe_prefix() + _READ_T0],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env(CLA_HOOK_T0="12345.5"))
    assert r.returncode == 0, r.stderr
    value, now = r.stdout.rsplit(" ", 1)
    value = ast.literal_eval(value)
    assert value != "12345.5", f"{shell} kept the inherited stamp"
    probe = _sp.run([shell, "-c", 'printf %s "${EPOCHREALTIME:-}"'], capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
    if probe.stdout:
        stamp = float(value.replace(",", "."))
        assert 0.0 <= float(now) - stamp < 10.0, (value, now)
    else:
        assert value == "", f"{shell} has no EPOCHREALTIME but exported {value!r}"


@pytest.mark.skipif(_BASH is None, reason="no POSIX shell available")
@pytest.mark.parametrize("delay", ["0", "4.5"], ids=["quiet", "loaded"])
def test_the_stamp_reaches_the_dispatcher_deadline(delay):
    """End to end: under bash the dispatcher's Deadline is a measured one.

    The budget is `15 - (time since the stamp) - 1`, and how long bash and python
    take to start is the machine's business: under a loaded parallel run it was
    8.5s remaining, so a fixed floor on `remaining` failed a correct stamp. This
    asserts the relation instead: `remaining` equals 14 minus the wall time that
    really passed between the stamp the shell exported and the moment the child
    looked, whatever that was. An unmeasured Deadline (no stamp reached it) is a
    constant 12.0 and fails this unless the elapsed time happened to be exactly 2s.
    The `loaded` case sleeps 4.5s after the stamp, past the 4s the old floor
    tolerated.
    """
    script = (
        f'; sleep {delay}; "$PYEXE" -c \'import os, sys, time; sys.path.insert(0, sys.argv[1]); '
        'import _dispatch_lib as l; d = l.Deadline(); rem = d.remaining(); now = time.time(); '
        'sys.stdout.write(" ".join(map(str, [d.measured, rem, now, os.environ.get("CLA_HOOK_T0", "")])))\' '
        '"$CLAUDE_PLUGIN_ROOT/hooks"'
    )
    r = _sp.run([_BASH, "-c", _probe_prefix() + script],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                env=_inherited_env())
    assert r.returncode == 0, r.stderr
    measured, remaining, now, t0 = r.stdout.split()
    assert measured == "True", r.stdout
    elapsed = float(now) - float(t0.replace(",", "."))
    assert elapsed >= float(delay), r.stdout
    # Deadline read the clock no later than `now`, so it saw at most `elapsed`.
    expected = 14.0 - elapsed
    assert expected - 0.25 <= float(remaining) <= expected + 1.0, r.stdout
