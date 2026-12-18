"""Wiring-integrity tests for `hooks.json`: its key set, that every referenced script resolves, the handler-timeout budget, guard declarations and the dispatchers' fail-closed behaviour. One of the files split from `test_hooks_wiring.py`; helpers are in `hooks_wiring_harness.py`."""

from __future__ import annotations
from hooks_wiring_harness import _HOOKS_DIR, _PLUGIN_ROOT  # noqa: F401
import ast
import functools
import importlib.util
import json
import re
from pathlib import Path
import pytest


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
