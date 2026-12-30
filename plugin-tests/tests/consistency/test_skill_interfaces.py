"""Skills call each other through a stated interface, not through free text.

Spec: `openspec/specs/skill-interfaces/spec.md`. Every skill another skill invokes carries a
`## Interface` section (arguments and flags, mode, report fields); the mode is attended unless
the caller passes `--unattended`; every chaining skill passes that flag; and a `Stopped:` line in
a sub-skill's report is never counted as done. The skills are prose, so these tests read the
prose a model follows, and derive the caller and callee sets from the invocations themselves.
"""

from __future__ import annotations

import re
from pathlib import Path

_PLUGIN = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
_SKILLS = _PLUGIN / "skills"

# `Skill(cla:<name>` or `Skill(<name>)`/`Skill(<name>,` naming one of the plugin's own skills.
_INVOCATION = re.compile(r"Skill\((?:cla:)?([a-z][a-z0-9-]*)(?:,\s*args=\"([^\"]*)\")?[),]")
# multi-spec names multi-pr only to say it never invokes it; multi-pr starts only by name.
_NAMED_NOT_INVOKED = {"multi-pr"}
_ORCHESTRATORS = ("autopilot", "multi-pr", "multi-lite")


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _skill_names() -> set[str]:
    return {p.name for p in _SKILLS.iterdir() if (p / "SKILL.md").is_file()}


def _shipped_md() -> list[Path]:
    return sorted(p for p in _SKILLS.rglob("*.md") if p.is_file())


def _invocations() -> list[tuple[Path, str, str]]:
    names = _skill_names()
    found = []
    for path in _shipped_md():
        for m in _INVOCATION.finditer(_flat(path)):
            if m.group(1) in names:
                found.append((path, m.group(1), m.group(2) or ""))
    return found


def _interface(skill: str) -> str:
    text = _flat(_SKILLS / skill / "SKILL.md")
    parts = text.split("## Interface ", 1)
    assert len(parts) == 2, f"{skill} has no `## Interface` section"
    return parts[1].split(" ## ", 1)[0]


def _invoked_skills() -> set[str]:
    return {name for _, name, _ in _invocations()} - _NAMED_NOT_INVOKED


def test_the_invocation_scan_finds_the_known_callees():
    """Floor for the scan: a regex that matched nothing would pass every check below."""
    assert {"spec-to-pr", "lite-pr", "diagnose", "review-change", "shape-decision"} <= _invoked_skills()


# requirement: skill-interfaces / A skill another skill invokes states its interface
def test_every_invoked_skill_states_arguments_mode_and_report_fields():
    for skill in sorted(_invoked_skills()):
        section = _interface(skill)
        for part in ("**Arguments:**", "**Mode:**", "**Report fields"):
            assert part in section, f"{skill}'s Interface has no {part}"
        assert "`--unattended`" in section, f"{skill}'s Interface does not name --unattended"
    # spec-to-pr's Review reads review-change's checklist directly, so its Interface must allow that.
    assert "a skill that reads `references/checklist.md` directly (spec-to-pr's Review) reads its steps" in \
        _interface("review-change")


# requirement: skill-interfaces / A skill another skill invokes states its interface
def test_every_flag_a_caller_passes_is_one_the_callee_states():
    checked = 0
    for path, callee, args in _invocations():
        if callee in _NAMED_NOT_INVOKED:
            continue
        text = _flat(_SKILLS / callee / "SKILL.md")
        stated = _interface(callee) + " " + text.split("## Flags ", 1)[-1].split(" ## ", 1)[0] if "## Flags " in text else _interface(callee)
        for flag in re.findall(r"--[a-z][a-z-]*", args):
            assert f"`{flag}" in stated, f"{path.name} passes {flag} to {callee}, which never states it"
            checked += 1
    assert checked >= 6, checked


# requirement: skill-interfaces / A skill another skill invokes states its interface
def test_every_field_another_skill_reads_is_in_its_producers_interface():
    """`overlays.md` lists the report fields chaining skills read; each must be in the interface
    of the skill that emits it, or a caller depends on text the callee never promised."""
    produced_by = {
        "lite-pr": ("branch name", "surviving mutant", "`Stopped:`"),
        "spec-to-pr": ("full gate: green|red on <sha>", "Deferred Known Issues",
                       "Rejected remedies, still open", "HONOURED / VIOLATED / NOT ADDRESSED",
                       "`Stopped:`", "`Scope finding:`"),
    }
    overlays = _flat(_SKILLS / "_shared" / "references" / "overlays.md")
    for skill, fields in produced_by.items():
        section = _interface(skill)
        for field in fields:
            assert field.strip("`") in overlays, f"overlays.md no longer lists {field!r}"
            assert field in section, f"{skill}'s Interface does not list {field!r}"


# requirement: skill-interfaces / A skill runs attended unless its caller passes --unattended
def test_an_invocation_without_the_flag_is_attended():
    for skill in sorted(_invoked_skills()):
        section = _interface(skill)
        assert re.search(r"attended unless `--unattended` is passed|Without (?:it|the flag) the run is (?:\*\*)?attended",
                         section), f"{skill} does not say a call without --unattended is attended"
    # No shipped text keeps the old fallback of guessing nobody is there.
    for path in _shipped_md():
        text = _flat(path).lower()
        for gone in ("assume nobody is there", "assume unattended"):
            assert gone not in text, f"{path.relative_to(_SKILLS)} still says {gone!r}"


# requirement: skill-interfaces / A skill runs attended unless its caller passes --unattended
def test_spec_to_pr_names_every_unattended_outcome_and_no_callers_internals():
    section = _interface("spec-to-pr")
    for point in ("(`change`)", "(`permissions`)", "(`git state`)", "(`working tree`)",
                  "(`investigation-first`)", "(`archive`", "(`flags`", "`Stopped: scope — <why>`"):
        assert point in section, point
    assert "`Scope finding: <finding>`" in section
    # Each ask also names its stop where it fires, since the model meets the ask before any summary.
    body = _flat(_SKILLS / "spec-to-pr" / "SKILL.md").split("## Interface ", 1)[0] + " " + \
        _flat(_SKILLS / "spec-to-pr" / "SKILL.md").split("## Mode detection ", 1)[1]
    for stop in ("`Stopped: git state — exit <n>`", "`Stopped: change —", "`Stopped: investigation-first —",
                 "`Stopped: permissions —", "`Stopped: working tree —", "ends with `Stopped: archive`"):
        assert stop in body, stop
    archive = _flat(_SKILLS / "spec-to-pr" / "references" / "archive.md")
    assert "`Stopped: archive — <the ✗ line>`" in archive and "`Stopped: archive — <the stray path>`" in archive
    precheck = _flat(_SKILLS / "_shared" / "references" / "precheck.md")
    assert precheck.count("A run passed `--unattended` asks nothing and ends with `Stopped: working tree") == 2
    gate = _flat(_SKILLS / "spec-to-pr" / "SKILL.md").split("### Autonomy gate", 1)[1]
    assert "**Under `--unattended` none of these asks is put to anyone" in gate
    assert "an unattended run never goes past a point where an attended one would stop" in gate
    for path in (_SKILLS / "spec-to-pr" / "SKILL.md", _SKILLS / "spec-to-pr" / "references" / "scope-asks.md"):
        text = _flat(path)
        for internal in ("Tier A", "blocker case", "multi-pr/SKILL.md", "Under `/cla:multi-pr`"):
            assert internal not in text, f"{path.name} still names multi-pr's {internal!r}"


# requirement: skill-interfaces / An orchestrator that runs a skill unattended passes --unattended
def test_every_orchestrator_invocation_and_diagnose_escalation_passes_the_flag():
    # Every call each orchestrator makes, and each escalation spec-to-pr and lite-pr make, must be
    # seen at least once, so dropping a call's arguments cannot make the check pass vacuously.
    seen = {("autopilot", "spec-to-pr"): 0, ("autopilot", "lite-pr"): 0, ("multi-pr", "spec-to-pr"): 0,
            ("multi-lite", "lite-pr"): 0, ("spec-to-pr", "diagnose"): 0, ("lite-pr", "diagnose"): 0}
    for path, callee, args in _invocations():
        owner = path.relative_to(_SKILLS).parts[0]
        if owner in _ORCHESTRATORS and callee in ("spec-to-pr", "lite-pr"):
            if not args:
                continue  # a prose mention such as `Skill(cla:spec-to-pr, …)`, not a call
            assert "--unattended" in args, f"{path.relative_to(_SKILLS)} runs {callee} without --unattended"
            seen[(owner, callee)] += 1
        if callee == "diagnose" and owner in ("spec-to-pr", "lite-pr"):
            # No prose-mention exemption here: a bare `Skill(cla:diagnose)` is the form this replaced.
            assert "--unattended" in args and "--no-commit" in args, f"{path.name}: {args!r}"
            seen[(owner, callee)] += 1
    assert all(seen.values()), seen
    # lite-pr passes the flag only on its own unattended arm; attended, it offers the escalation.
    escalation = _flat(_SKILLS / "lite-pr" / "references" / "diagnose-escalation.md")
    assert "Attended → *offer* it" in escalation and "Run with `--unattended`" in escalation
    assert "Invoked by `/cla:multi-lite` or `/cla:autopilot`" not in escalation


# requirement: skill-interfaces / A chain never counts a stopped run as done
def test_each_chain_treats_a_stopped_line_as_failed_and_never_merges_it():
    autopilot = _flat(_SKILLS / "autopilot" / "SKILL.md")
    assert ("**A report that carries a line starting with `Stopped:` fails the item with that line as its "
            "reason, and its PR, if any, is not merged**") in autopilot
    # The rule also sits in the per-item steps, where the merge decision is taken.
    steps = autopilot.split("## 4. Each item", 1)[1].split("### The test gate", 1)[0]
    assert "**A `spec-to-pr` or `lite-pr` report that carries a line starting with `Stopped:` fails the item here**" in steps
    assert "Only a PR with `review: clean`, from a run whose report carries no `Stopped:` line, goes on to merge" in steps
    for path in (_SKILLS / "spec-to-pr" / "SKILL.md", _SKILLS / "lite-pr" / "SKILL.md"):
        assert "a caller matches any" in _interface(path.parent.name), path.parent.name
    loop = _flat(_SKILLS / "multi-pr" / "references" / "change-loop.md")
    assert "A run with a `Stopped:` line never gets `pr-open`: if it opened a PR, still record its `branch`, `pr_number` and `head_sha`" in loop
    assert "**The report's `Stopped:` and `Scope finding:` lines**" in loop
    assert "`Stopped: scope` or `Stopped: investigation-first` → the change cannot be implemented as written: blocker (f)" in loop
    assert "Any other `Stopped:` line (`archive`, `git state`, `permissions`, `working tree`, `change`, `flags`) → Tier A" in loop
    candidate = _flat(_SKILLS / "multi-lite" / "references" / "candidate-loop.md")
    classify = candidate.split("**Classify the outcome.**", 1)[1].split("**Capture the real identifiers", 1)[0]
    assert "a line starting with `Stopped:`" in classify and "Mark this candidate `failed`" in classify
    assert "first line" not in classify
    assert "`Stopped: git state — exit <n>`" in classify


# requirement: change-workflow / Options for one change's run
def test_spec_to_pr_states_every_option_and_refuses_unattended_with_a_pause():
    text = _flat(_SKILLS / "spec-to-pr" / "SKILL.md")
    flags = text.split("## Flags ", 1)[1].split(" ## ", 1)[0]
    for flag in ("--review-rounds N", "--test-rounds N", "--pr-rounds N", "--skip-review", "--gate-on-push",
                 "--interactive", "--pr-base <branch>", "--narrow", "--dry-run", "--merge", "--unattended"):
        assert f"`{flag}`" in flags, flag
    assert ("and `--gate-on-push` or `--interactive` given with `--unattended` (`flags`, before Propose)"
            in _interface("spec-to-pr"))


# requirement: change-workflow / Flags are read only around the description
def test_spec_to_pr_reads_flags_only_before_or_after_the_description():
    text = _flat(_SKILLS / "spec-to-pr" / "SKILL.md")
    placeholders = text.split("## Placeholders ", 1)[1].split(" ## ", 1)[0]
    # A flag before the change name must not turn the name into a description, and one after it
    # must still be read; a flag name in the middle of a description is part of the description.
    assert "taken off its start and its end" in placeholders
    assert "the run of flags before the change name or description and the run after it" in placeholders
    assert "A flag name inside a description (`add a --dry-run option`) stays part of the description and turns nothing on, and the Mode line names it" in placeholders
    assert "wherever it sits" not in placeholders
    assert "A flag at the very start or end of the text counts as a flag" in placeholders
    assert "before or after it, never inside a description" in _interface("spec-to-pr")
    # A flag-shaped token kept as text is announced on the Mode line, never silently dropped,
    # and the announcement neither asks nor stops, attended or not.
    mode = text.split("## Mode detection ", 1)[1].split(" ## ", 1)[0]
    assert "that line also names each one: `Kept as text, not flags: <tokens>`" in mode
    assert "This is an announcement only, attended or under `--unattended`: the run neither asks nor stops for it." in mode
    # Every in-plugin call puts its flags after the change name, which the rule still reads.
    calls = [(p, a) for p, callee, a in _invocations() if callee == "spec-to-pr" and a]
    assert len(calls) >= 3, calls
    for path, args in calls:
        first_flag = args.index("--")
        assert args[:first_flag].strip().startswith("<"), f"{path.name}: {args!r}"
        assert re.fullmatch(r"(?:\s*--[a-z-]+(?:\s+(?:'[^']*'|[^-\s]\S*))?)+(?:\s*\.\.\.)?\s*", args[first_flag:]), \
            f"{path.name} puts something other than flags after its first flag: {args!r}"


# requirement: change-workflow / A cause found by a test escalation reaches what ships
def test_a_confirmed_cause_reaches_the_pr_body_or_the_commit():
    handoff = _flat(_SKILLS / "spec-to-pr" / "references" / "handoff.md")
    mirror = handoff.split("## 2. ", 1)[1].split("## 3. ", 1)[0]
    assert "**A `confirmed cause:` line from Test goes in the body too**" in mirror
    assert "**No issues, a confirmed cause only:**" in mirror
    # The cause is copied word for word, so it must never sit inside a shell command.
    assert "**Every body here is written to the fixed file below with the Write tool and sent from it, never inline,**" in mirror
    short = mirror.split("**Few short issues:**", 1)[1].split("- **", 1)[0]
    assert "Confirmed cause" not in short and "only when there is no confirmed cause" in short
    assert "in the PR body instead, word for word" in _flat(_SKILLS / "spec-to-pr" / "SKILL.md")
    ship = _flat(_SKILLS / "lite-pr" / "SKILL.md").split("### Ship ", 1)[1].split("### Review ", 1)[0]
    assert "reported a `confirmed cause:` line, that line goes in the message word for word" in ship


def test_the_mutation_gate_backup_route_is_open_to_an_attended_run_too():
    """Keying the prompt-free backup route on `--unattended` alone sent every attended run through
    the checkout that the destructive-git hook prompts on."""
    for path in (_SKILLS / "spec-to-pr" / "references" / "revise.md",
                 _SKILLS / "lite-pr" / "references" / "mutation-gate.md"):
        text = _flat(path)
        assert ("The backup route needs no prompt, so take it under `--unattended`, where nobody can answer "
                "one, and attended whenever you would rather not stop on it") in text, path.name
        assert "Under `--unattended`, take the other route" not in text, path.name
        assert "e-copy the backup after every further edit to the fix" in text, path.name
    assert "unattended route" not in _flat(_SKILLS / "lite-pr" / "SKILL.md")


# requirement: lite-change-workflow / A labelled failure ships only by a person's choice
def test_a_labelled_failure_halts_an_unattended_lite_pr_run():
    red = _flat(_SKILLS / "lite-pr" / "references" / "red-gate.md")
    assert "- **Attended:** ask whether to open the pull request with `Known failing before this change: <test>, not fixed here`" in red
    assert "- **Run with `--unattended`:** halt without opening a pull request, with `Stopped: known failing — <test>`" in red
    assert "Run by `/cla:multi-lite`" not in red


# requirement: lite-change-workflow / A search for duplicate work before building
def test_an_unattended_lite_pr_run_names_a_likely_duplicate_and_goes_on():
    text = _flat(_SKILLS / "lite-pr" / "SKILL.md")
    assert "A likely match with the user present: show it and wait for their reply to confirm it." in text
    assert "Run with `--unattended`: continue, and name the match in the pull request body." in text
    assert "Run by `/cla:multi-lite` or `/cla:autopilot`" not in text
