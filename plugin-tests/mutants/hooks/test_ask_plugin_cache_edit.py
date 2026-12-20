"""Mutant batch for `tests/hooks/test_ask_plugin_cache_edit.py` -- the enforcing ask
guard over an Edit or Write inside an installed plugin copy, in
`ask-plugin-cache-edit.py`.

Run:
    python3 plugin-tests/mutate.py plugin-tests/mutants/hooks/test_ask_plugin_cache_edit.py

Every mutant edits the hook, the Edit/Write dispatcher or `_dispatch_lib.py`,
never a test. The hook mutants re-break one line each: the subtree list, each
plugins-root candidate and its resolution, path containment, the target's
resolution, the empty-path and cwd fallbacks, the fail-open catch and the ask
payload. The dispatcher mutants re-break the ask channel this change added (the hook's place in the list, ask
extraction, the joined reason, now in the loop `_dispatch_lib.py` shares) and the
hook's declared enforcing class and cost.

Deliberately absent, because no correct input can tell them from the real code:
- `_fold`'s backslash-to-slash replace: it only changes a result on Windows,
  whose paths carry `\\` separators, so no test run on Linux could catch a
  planted bug there. Its lowercasing IS planted below: the case test simulates
  each platform through `sys.platform`.
- dropping `or not cwd` from the cwd fallback. An empty cwd joins to the bare
  path, which `realpath` resolves against the process cwd: the same directory
  the fallback picks.
- dropping the `while at < len(text)` bound in `_dispatch_lib._json_values`.
  Empty text makes `raw_decode` raise the `JSONDecodeError` the loop already
  maps to no value.

Removed, because the code they broke is gone: the seven mutants on the
`$CLAUDE_PLUGIN_ROOT` rule (the rule dropped; the root not resolved through
symlinks; any root vs. every root; a root equal to the plugins root; a target
outside the root). PR #541 deleted that rule from the hook and made `synced/`
an installed subtree in its place, which the "synced/ is no longer an installed
subtree" mutant covers.

Each anchor occurs once in its file; checked by hand when the batch was written.

Paths resolve from this file's own location, never an absolute developer path.
"""

from pathlib import Path

DEV = Path(__file__).resolve().parents[2]          # <repo>/plugin-tests
PLUGIN = DEV.parent / ".claude" / "plugins" / "cla"
HOOK = PLUGIN / "hooks" / "ask-plugin-cache-edit.py"
GUARD = DEV / "tests" / "hooks" / "test_ask_plugin_cache_edit.py"
TARGETS = [GUARD]
DISPATCHER = PLUGIN / "hooks" / "dispatch-edit-write-pretooluse.py"
LIB = PLUGIN / "hooks" / "_dispatch_lib.py"
DISPATCH_TARGETS = [
    GUARD,
    DEV / "tests" / "hooks" / "test_dispatch_routing.py",
    DEV / "tests" / "hooks" / "test_dispatch_command_reading.py",
    DEV / "tests" / "hooks" / "test_dispatch_loop.py",
    DEV / "tests" / "hooks" / "test_hooks_wiring_config.py",
    DEV / "tests" / "hooks" / "test_hooks_wiring_probe_source.py",
    DEV / "tests" / "hooks" / "test_hooks_wiring_probe_run.py",
]

MUTANTS = [
    # ---- which subtrees count -------------------------------------------
    (
        "cache/ is no longer an installed subtree",
        HOOK,
        '_INSTALLED_SUBTREES = ("cache", "marketplaces", "synced")',
        '_INSTALLED_SUBTREES = ("marketplaces", "synced")',
        TARGETS,
    ),
    (
        "marketplaces/ is no longer an installed subtree",
        HOOK,
        '_INSTALLED_SUBTREES = ("cache", "marketplaces", "synced")',
        '_INSTALLED_SUBTREES = ("cache", "synced")',
        TARGETS,
    ),
    (
        "synced/ is no longer an installed subtree",
        HOOK,
        '_INSTALLED_SUBTREES = ("cache", "marketplaces", "synced")',
        '_INSTALLED_SUBTREES = ("cache", "marketplaces")',
        TARGETS,
    ),
    (
        "the plugin data directory is treated as installed",
        HOOK,
        '_INSTALLED_SUBTREES = ("cache", "marketplaces", "synced")',
        '_INSTALLED_SUBTREES = ("cache", "marketplaces", "synced", "data")',
        TARGETS,
    ),
    # ---- the plugins roots ----------------------------------------------
    (
        "CLAUDE_CODE_PLUGIN_CACHE_DIR is ignored",
        HOOK,
        "        candidates.append(override)",
        "        pass",
        TARGETS,
    ),
    (
        "CLAUDE_CODE_PLUGIN_CACHE_DIR is read as the config dir, not the plugins root",
        HOOK,
        "        candidates.append(override)",
        '        candidates.append(os.path.join(override, "plugins"))',
        TARGETS,
    ),
    (
        "CLAUDE_CONFIG_DIR is taken as the plugins root itself",
        HOOK,
        '        candidates.append(os.path.join(config_dir, "plugins"))',
        "        candidates.append(config_dir)",
        TARGETS,
    ),
    (
        "CLAUDE_CONFIG_DIR is ignored",
        HOOK,
        "    if config_dir:",
        "    if False:",
        TARGETS,
    ),
    (
        "the default root is ~/.claude rather than ~/.claude/plugins",
        HOOK,
        '    candidates.append(os.path.join("~", ".claude", "plugins"))',
        '    candidates.append(os.path.join("~", ".claude"))',
        TARGETS,
    ),
    (
        "the plugins roots are not resolved through symlinks",
        HOOK,
        "    return [os.path.realpath(os.path.expanduser(c)) for c in candidates]",
        "    return [os.path.abspath(os.path.expanduser(c)) for c in candidates]",
        TARGETS,
    ),
    (
        "a ~ in a plugins root is not expanded",
        HOOK,
        "    return [os.path.realpath(os.path.expanduser(c)) for c in candidates]",
        "    return [os.path.realpath(c) for c in candidates]",
        TARGETS,
    ),
    # ---- containment -----------------------------------------------------
    (
        "containment by string prefix: cache-old/ counts as cache/",
        HOOK,
        "    return p[: len(r)] == r",
        '    return "/".join(p).startswith("/".join(r))',
        TARGETS,
    ),
    (
        "containment answers yes for everything",
        HOOK,
        "    return p[: len(r)] == r",
        "    return True",
        TARGETS,
    ),
    (
        "case is never folded, so PLUGINS/CACHE escapes on macOS and Windows",
        HOOK,
        '    if sys.platform == "darwin" or sys.platform.startswith("win"):',
        "    if False:",
        TARGETS,
    ),
    (
        "case is folded on macOS only, not on Windows",
        HOOK,
        '    if sys.platform == "darwin" or sys.platform.startswith("win"):',
        '    if sys.platform == "darwin":',
        TARGETS,
    ),
    (
        "case is folded on Linux too, whose file systems keep it",
        HOOK,
        '    if sys.platform == "darwin" or sys.platform.startswith("win"):',
        "    if True:",
        TARGETS,
    ),
    (
        "a subtree is the whole plugins root",
        HOOK,
        "            subtree = os.path.join(root, sub)",
        "            subtree = root",
        TARGETS,
    ),
    (
        "the subtree rule never asks",
        HOOK,
        "            if _is_inside(target, subtree):",
        "            if False:",
        TARGETS,
    ),
    # ---- the target ------------------------------------------------------
    (
        "an empty file_path is read as the cwd",
        HOOK,
        "        if not isinstance(file_path, str) or not file_path:",
        "        if not isinstance(file_path, str):",
        TARGETS,
    ),
    (
        "with no payload cwd, a relative path resolves against the filesystem root",
        HOOK,
        "            cwd = os.getcwd()",
        '            cwd = "/"',
        TARGETS,
    ),
    (
        "a non-string cwd is used as given",
        HOOK,
        "        if not isinstance(cwd, str) or not cwd:",
        "        if not cwd:",
        TARGETS,
    ),
    (
        "the target is not resolved through symlinks or ..",
        HOOK,
        "        target = os.path.realpath(os.path.join(cwd, os.path.expanduser(file_path)))",
        "        target = os.path.abspath(os.path.join(cwd, os.path.expanduser(file_path)))",
        TARGETS,
    ),
    (
        "a ~ in the target is not expanded",
        HOOK,
        "        target = os.path.realpath(os.path.join(cwd, os.path.expanduser(file_path)))",
        "        target = os.path.realpath(os.path.join(cwd, file_path))",
        TARGETS,
    ),
    (
        "a relative target ignores the payload cwd",
        HOOK,
        "        target = os.path.realpath(os.path.join(cwd, os.path.expanduser(file_path)))",
        "        target = os.path.realpath(os.path.expanduser(file_path))",
        TARGETS,
    ),
    (
        "only a parse error fails open; a missing key or wrong type crashes",
        HOOK,
        "    except Exception:  # noqa: BLE001 -- fail open: a guard does not break normal work",
        "    except ValueError:",
        TARGETS,
    ),
    # ---- the decision ----------------------------------------------------
    (
        "the hook asks about every path that is not installed",
        HOOK,
        "    if copy is None:",
        "    if copy is not None:",
        TARGETS,
    ),
    (
        "the hook blocks instead of asking",
        HOOK,
        '        "permissionDecision": "ask",',
        '        "permissionDecision": "deny",',
        TARGETS,
    ),
    (
        "the ask is labelled for the wrong hook event",
        HOOK,
        '        "hookEventName": "PreToolUse",',
        '        "hookEventName": "PostToolUse",',
        TARGETS,
    ),
    (
        "the reason stops saying the edit is lost",
        HOOK,
        '        "this edit would be lost without a word. A repo\'s own rules go in "',
        '        "this edit would vanish. A repo\'s own rules go in "',
        TARGETS,
    ),
    (
        "the reason stops naming where a repo's rules go",
        HOOK,
        '        "`cla.io/overlays/<skill>.md` or `cla.io/project-facts.md`; a fix to the "',
        '        "`cla.io/`; a fix to the "',
        TARGETS,
    ),
    (
        "the reason stops naming the target",
        HOOK,
        "        f\"'{target}' is inside an installed plugin copy ('{copy}'). Claude Code \"",
        "        f\"This file is inside an installed plugin copy ('{copy}'). Claude Code \"",
        TARGETS,
    ),
    # ---- the Edit/Write dispatcher ---------------------------------------
    (
        "the dispatcher no longer runs the hook",
        DISPATCHER,
        '    "ask-plugin-cache-edit.py",',
        "",
        DISPATCH_TARGETS,
    ),
    (
        "the hook is advisory, so a spent budget drops its ask",
        HOOK,
        'HOOK_CLASS = "ask"',
        'HOOK_CLASS = "warn"',
        DISPATCH_TARGETS,
    ),
    (
        "a hook's ask is dropped by the dispatcher",
        LIB,
        "                asks.append(ask)",
        "                pass",
        DISPATCH_TARGETS,
    ),
    (
        "the dispatcher re-emits every decision as an ask, allow included",
        LIB,
        '    if not isinstance(nested, dict) or nested.get("permissionDecision") != "ask":',
        "    if not isinstance(nested, dict):",
        DISPATCH_TARGETS,
    ),
    (
        "an ask with no reason gets an empty one",
        LIB,
        '    return str(nested.get("permissionDecisionReason") or "A guard requested confirmation.")',
        '    return str(nested.get("permissionDecisionReason") or "")',
        DISPATCH_TARGETS,
    ),
    (
        # The extraction moved from the dispatcher to `_dispatch_lib.py`; the anchor is one
        # line (no `\n`) so it matches on a CRLF checkout too.
        "a hook's stdout that is a JSON list crashes the extraction",
        LIB,
        "    if not isinstance(payload, dict):",
        "    if False:",
        DISPATCH_TARGETS,
    ),
    (
        "only the enforcing-guard escalation reaches the prompt, as before",
        LIB,
        '        reason = fit_ask_reason(asks, lambda r: _build(r, reserve), budget) if asks else ""',
        '        reason = fit_ask_reason(asks, lambda r: _build(r, reserve), budget) if errored_enforcing else ""',
        DISPATCH_TARGETS,
    ),
    (
        "only the first ask reaches the prompt",
        LIB,
        '        reason = fit_ask_reason(asks, lambda r: _build(r, reserve), budget) if asks else ""',
        '        reason = asks[0] if asks else ""',
        DISPATCH_TARGETS,
    ),
    (
        "the enforcing-guard escalation no longer joins the asks",
        LIB,
        "        own.append(\n            \"an ENFORCING guard could not run on this call — \"",
        "        [].append(\n            \"an ENFORCING guard could not run on this call — \"",
        DISPATCH_TARGETS,
    ),
    (
        "the hook's declared cost claims a subprocess it does not run",
        HOOK,
        "HOOK_WORST_CASE_SECONDS = 0.0",
        "HOOK_WORST_CASE_SECONDS = 3.0",
        DISPATCH_TARGETS,
    ),
]
