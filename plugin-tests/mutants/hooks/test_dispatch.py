"""Mutant batch for the loop both PreToolUse dispatchers share
(`_dispatch_lib.run_dispatch`) and the guard declarations it reads.

Run: python3 plugin-tests/mutate.py plugin-tests/mutants/hooks/test_dispatch.py

Each entry re-breaks one line of the loop or the declaration reader. The other
lines of the loop are covered by the batches that already held them before the
loop moved out of the dispatchers: the skippable check and the best-effort tier
(`test_ask_broad_git_add.py`), the ask channel (`test_ask_plugin_cache_edit.py`),
the wrapper parts (`test_dispatch_lib.py`) and the `GUARD_NOT_RUN` flag
(`test_copilot_hooks.py`).

Deliberately absent, because no correct input can tell them from the real code:
- the per-guard `said` set's context branch: no real guard prints one context
  twice, and a planted duplicate is the warning dedupe already planted below.

Paths resolve from this file's own location, never an absolute developer path.
"""

from pathlib import Path

DEV = Path(__file__).resolve().parents[2]                      # <repo>/plugin-tests
PLUGIN = DEV.parent / ".claude" / "plugins" / "cla"
LIB = PLUGIN / "hooks" / "_dispatch_lib.py"
TESTS = DEV / "tests" / "hooks"


# `tests/hooks/test_dispatch.py` was split by rule family; each test D() names
# lives in the file below. A name missing here raises KeyError on import.
_D_FILE = {
    "test_a_bash_guards_stdout_warning_reaches_the_agent": "test_dispatch_loop.py",
    "test_a_block_carries_the_earlier_warnings": "test_dispatch_loop.py",
    "test_a_block_names_the_guard_skipped_for_time": "test_dispatch_loop.py",
    "test_a_block_survives_a_failure_to_format_its_message": "test_dispatch_routing.py",
    "test_a_flooded_block_fits_the_cap_and_keeps_its_reason": "test_dispatch_loop.py",
    "test_a_flooded_call_fits_the_cap_and_keeps_the_ask_whole": "test_dispatch_loop.py",
    "test_a_guard_printing_while_it_loads_leaves_the_answer_readable": "test_dispatch_loop.py",
    "test_a_guard_repeating_one_reason_on_a_part_says_it_once": "test_dispatch_command_reading.py",
    "test_a_guard_repeating_one_warning_on_a_part_says_it_once": "test_dispatch_command_reading.py",
    "test_a_misdeclared_blocking_guard_runs_once_asks_and_raises_the_flag": "test_dispatch_loop.py",
    "test_a_skippable_hook_stops_reading_parts_when_the_budget_runs_out": "test_dispatch_command_reading.py",
    "test_an_ask_matching_the_guards_own_warning_still_asks": "test_dispatch_loop.py",
    "test_an_ask_survives_an_unrelated_hook_crashing": "test_dispatch_routing.py",
    "test_an_enforcing_hook_failing_on_every_part_is_named_once": "test_dispatch_command_reading.py",
    "test_a_long_ask_reason_fits_the_cap_and_still_asks": "test_dispatch_loop.py",
    "test_an_undeclared_guard_runs_as_enforcing_and_says_so": "test_dispatch_loop.py",
    "test_the_skip_notice_says_best_effort_only_when_one_was_skipped": "test_dispatch_loop.py",
}


def D(test: str) -> str:
    """One test of the `test_dispatch_*.py` files: the one that kills the mutant."""
    return f"{TESTS / _D_FILE[test]}::{test}"


def L(test: str) -> str:
    """One test of `tests/hooks/test_dispatch_lib.py`: the one that kills the mutant."""
    return f"{TESTS / 'test_dispatch_lib.py'}::{test}"


MUTANTS = [
    # ---- the loop ----------------------------------------------------------
    ("a guard that declares itself wrongly runs without a word",
     LIB, "            warnings.append(_undeclared_notice(filename, hook.problems))", "            pass", [D("test_an_undeclared_guard_runs_as_enforcing_and_says_so")]),
    ("a guard that declares itself wrongly no longer asks",
     LIB, "        own.append(_misdeclared_ask(misdeclared))", "        pass",
     [D("test_a_misdeclared_blocking_guard_runs_once_asks_and_raises_the_flag")]),
    ("a guard that declares itself wrongly leaves the flag down",
     LIB, "    return 0, bool(errored_enforcing or misdeclared)", "    return 0, bool(errored_enforcing)",
     [D("test_a_misdeclared_blocking_guard_runs_once_asks_and_raises_the_flag")]),
    ("an ask matching the guard's own warning is taken for a repeat",
     LIB, "            if ask and ask not in asked:", "            if ask and ask not in said:",
     [D("test_an_ask_matching_the_guards_own_warning_still_asks")]),
    ("the loop prints its answer uncapped",
     LIB, "        sys.stdout.write(fit_json_payload(_payload, context_text, dropped_note=_CONTEXT_DROPPED))", "        sys.stdout.write(json.dumps(_payload(context_text)))",
     [D("test_a_flooded_call_fits_the_cap_and_keeps_the_ask_whole")]),
    ("the ask reason is capped at the whole limit, envelope on top",
     LIB, '        reason = fit_ask_reason(asks, lambda r: _build(r, reserve)) if asks else ""',
     '        reason = compose_output(asks) if asks else ""',
     [D("test_a_long_ask_reason_fits_the_cap_and_still_asks")]),
    ("a fitted ask reason can be empty",
     LIB, "    return reason or _FALLBACK_ASK_REASON", "    return reason",
     [L("test_fit_ask_reason_is_never_empty")]),
    ("the shrink re-clamps its previous attempt, nesting the notice",
     LIB, "        text = clamp_output(original, max(0, room))", "        text = clamp_output(text, max(0, room))",
     [L("test_fit_ask_reason_fits_the_envelope_and_keeps_the_head")]),
    ("a guard's load-time print reaches the dispatcher's stdout",
     LIB, "        with contextlib.redirect_stdout(buffer):", "        with contextlib.nullcontext():",
     [D("test_a_guard_printing_while_it_loads_leaves_the_answer_readable"),
      L("test_a_guard_printing_at_import_writes_to_stderr_not_stdout")]),
    ("a block's message is written uncapped",
     LIB, "                    sys.stderr.write(compose_output(preamble, must_keep=result.stderr))",
     "                    sys.stderr.write(\"\\n\".join(preamble + [result.stderr]))",
     [D("test_a_flooded_block_fits_the_cap_and_keeps_its_reason")]),
    ("a block no longer names the guards skipped for time",
     LIB, "                    ([_skip_notice(skipped, skipped_best_effort)] if skipped else [])",
     "                    []", [D("test_a_block_names_the_guard_skipped_for_time")]),
    ("a block drops the earlier warnings",
     LIB, "                    + warnings", "                    + []", [D("test_a_block_carries_the_earlier_warnings")]),
    ("a block drops the earlier guards' context",
     LIB, r'                    + [f"[non-blocking warning from an earlier hook this same call]\n{c}" for c in contexts]',
     "                    + []", [D("test_a_block_carries_the_earlier_warnings")]),
    ("a failure to format a block's message crashes it into the fail-closed ask",
     LIB, "                except Exception:  # noqa: BLE001\n                    sys.stderr.write(result.stderr)",
     "                except ValueError:  # noqa: BLE001\n                    sys.stderr.write(result.stderr)", [D("test_a_block_survives_a_failure_to_format_its_message")]),
    ("a guard's stdout context is dropped",
     LIB, "            context = extract_context(result.stdout)", "            context = None", [D("test_a_bash_guards_stdout_warning_reaches_the_agent")]),
    ("a guard repeating a warning on a part says it each time",
     LIB, "            if warning.strip() and warning not in said:", "            if warning.strip():", [D("test_a_guard_repeating_one_warning_on_a_part_says_it_once")]),
    ("a guard repeating an ask on a part asks each time",
     LIB, "            if ask and ask not in asked:", "            if ask:", [D("test_a_guard_repeating_one_reason_on_a_part_says_it_once")]),
    ("a skippable guard reads every part whatever the budget",
     LIB, "            if declaration.skippable and run + 1 < len(inputs) and not deadline.has_room(cost):",
     "            if False:", [D("test_a_skippable_hook_stops_reading_parts_when_the_budget_runs_out")]),
    ("a skipped best-effort guard is not named as one",
     LIB, "            skipped_best_effort = skipped_best_effort or declaration.best_effort\n            continue",
     "            continue", [D("test_the_skip_notice_says_best_effort_only_when_one_was_skipped")]),
    ("the notice that a guard failed is dropped",
     LIB, "        warnings.append(_ERRORED_NOTICE)", "        pass", [D("test_an_ask_survives_an_unrelated_hook_crashing")]),
    ("an enforcing guard that ran nowhere is named once per part",
     LIB, "            if result.errored and not declaration.skippable and filename not in errored_enforcing:",
     "            if result.errored and not declaration.skippable:", [D("test_an_enforcing_hook_failing_on_every_part_is_named_once")]),
    # ---- the declarations ---------------------------------------------------
    ("a guard that fails to load is enforcing whatever it declares",
     LIB, "        declaration, _ = read_declaration(declaration_from_source(_HOOKS_DIR / filename))",
     "        declaration = UNDECLARED", [L("test_a_guard_that_fails_to_load_is_classed_from_its_source")]),
    ("a wrong declaration is used as declared",
     LIB, "        return UNDECLARED, problems", "        pass", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("an undeclared guard runs once per wrapper part",
     LIB, 'UNDECLARED = HookDeclaration("block", 0.0, best_effort=False, reads_command_only=True)',
     'UNDECLARED = HookDeclaration("block", 0.0, best_effort=False, reads_command_only=False)', [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("an unknown class is accepted",
     LIB, "    if hook_class not in HOOK_CLASSES:", "    if hook_class is None:", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("a bool cost is accepted",
     LIB, "        isinstance(cost, bool) or not isinstance(cost, (int, float))",
     "        not isinstance(cost, (int, float))", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("a cost over the handler timeout is accepted",
     LIB, "        or not 0.0 <= cost <= HANDLER_TIMEOUT_SECONDS", "        or not 0.0 <= cost", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("a negative cost is accepted",
     LIB, "        or not 0.0 <= cost <= HANDLER_TIMEOUT_SECONDS", "        or not cost <= HANDLER_TIMEOUT_SECONDS", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("a flag that is not a bool is accepted",
     LIB, "        if not isinstance(values.get(flag, False), bool):", "        if False:", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("best-effort is accepted on a guard that cannot ask",
     LIB, '    if values.get("HOOK_BEST_EFFORT") is True and hook_class != "ask":', "    if False:", [L("test_a_wrong_declaration_runs_the_guard_as_enforcing_and_once")]),
    ("the source reader counts an assignment inside a function",
     LIB, "line[0].type == tokenize.NAME and line[0].start[1] == 0", "line[0].type == tokenize.NAME", [L("test_the_source_reader_keeps_the_declarations_above_a_syntax_error")]),
    ("the source reader crashes on a file the tokenizer cannot finish",
     LIB, "    except (tokenize.TokenError, SyntaxError):", "    except (KeyError,):", [L("test_the_source_reader_of_a_missing_or_unreadable_file_is_empty")]),
    ("the source reader of a missing file crashes",
     LIB, "        source = path.read_text(encoding=\"utf-8\", errors=\"replace\")\n    except OSError:",
     "        source = path.read_text(encoding=\"utf-8\", errors=\"replace\")\n    except KeyError:", [L("test_the_source_reader_of_a_missing_or_unreadable_file_is_empty")]),
]
