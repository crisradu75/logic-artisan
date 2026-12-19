"""cla-setup seeds the `rules:` block this repo's own `openspec/config.yaml` carries.

The block exists twice: once in `cla-setup/scripts/seed_openspec_rules.py`, the
script the seed item runs to write it into a consuming repo's
`openspec/config.yaml`, and once in this repo's `openspec/config.yaml`, where
OpenSpec injects it into every authoring run here. The config file says "keep the
two in step"; nothing else checks it. If one side is edited, this repo authors
under one set of rules and every consumer under another, and both read fine on
their own.

Scope, stated narrowly: this pins that the two blocks are identical, that an
item containing `: ` is quoted, that no skill carries a third copy of the spec
rules, and that the skill runs the script by its path and holds no copy of the
block. It also runs the script against scratch repos: it seeds a missing
config, and on an existing one (`config.yaml` or `config.yml`) it lists the
shipped rules the file lacks (`+`) and the earlier wordings it still carries
(`-`), never the repo's own lines, and leaves the file byte-identical. The
update the user may then agree to is the model's own edit and is not run here.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
_SKILL = _REPO / ".claude" / "plugins" / "cla" / "skills" / "cla-setup" / "SKILL.md"
_SCRIPT = _SKILL.parent / "scripts" / "seed_openspec_rules.py"
_ITEM_5 = _SKILL.parent / "references" / "openspec-rules.md"
_CONFIG = _REPO / "openspec" / "config.yaml"


def _script_constant(name: str) -> str:
    # The text of a `NAME = r"""..."""` constant in the seed script, minus its closing newline.
    text = _SCRIPT.read_text(encoding="utf-8")
    match = re.search(rf'^{name} = r"""(.*?)\n""".rstrip\("\\n"\)$', text, re.DOTALL | re.MULTILINE)
    assert match, f"seed_openspec_rules.py: no {name} constant found"
    return match.group(1)


def _shipped_block() -> str:
    return _script_constant("RULES")


def _config_block() -> str:
    text = _CONFIG.read_text(encoding="utf-8")
    start = text.find("\nrules:\n")
    assert start != -1, "openspec/config.yaml: no top-level rules: block"
    # The block runs to the next top-level key, or to the end of the file.
    rest = text[start + 1 :]
    end = re.search(r"\n(?=[^\s#])", rest[len("rules:\n") :])
    block = rest if end is None else rest[: len("rules:\n") + end.start()]
    return block.rstrip()


# requirement: change-workflow / Specs follow the repo's authoring rules
def test_cla_setup_seeds_the_block_this_repo_carries():
    assert _shipped_block() == _config_block()


_SKILL_CALL = 'SEED="${CLAUDE_PLUGIN_ROOT}/skills/cla-setup/scripts/seed_openspec_rules.py"'


def test_the_skill_runs_the_seed_script_by_path_and_holds_no_copy_of_the_rules():
    # One source for the rules: the script. A copy in the skill would drift from it,
    # and a command pasted into the Bash tool breaks past about 8 KB on Windows.
    text = _SKILL.read_text(encoding="utf-8") + _ITEM_5.read_text(encoding="utf-8")
    assert _SCRIPT.is_file()
    assert _SKILL_CALL in text
    assert "RULES=" not in text and "RETIRED=" not in text
    assert "rules:\n  proposal:" not in text.replace("\r\n", "\n")


def _misread_unquoted(line: str) -> bool:
    """An unquoted list item YAML would not read as the plain string it looks like.

    "a: b" or a trailing ":" makes a mapping, and OpenSpec then drops that artifact's
    rules (cla-setup/SKILL.md says so beside the block). " #" starts a comment, so the
    rest of the rule silently vanishes.
    """
    stripped = line.lstrip()
    if not stripped.startswith("- "):
        return False
    item = stripped[2:].rstrip()
    if item.startswith(('"', "'")):
        return False
    return ": " in item or item.endswith(":") or " #" in item


def test_an_item_yaml_would_misread_is_quoted():
    unquoted = [line for line in _shipped_block().splitlines() if _misread_unquoted(line)]
    assert unquoted == []


def test_the_misread_check_catches_each_shape():
    assert _misread_unquoted("    - Keep it short: one line")
    assert _misread_unquoted("    - Trailing colon:")
    assert _misread_unquoted("    - A rule # and its tail")
    assert not _misread_unquoted('    - "Quoted: fine # too"')
    assert not _misread_unquoted("    - 'Single-quoted: fine'")
    assert not _misread_unquoted("    - Plain rule with no traps")


# Each limit as a restatement would spell it: "500 characters", "at most 3
# scenarios", "up to 8 requirements per spec".
_LIMITS = ("500 char", "≤500", "3 scenarios", "8 requirements")


def test_no_skill_carries_a_third_copy_of_the_spec_rules():
    # `openspec/config.yaml` is the single source; skills point at it. A copy
    # in a skill drifts from it, and both read fine on their own.
    plugin = _SKILL.parents[2]
    copies = [
        str(p.relative_to(_REPO))
        for p in plugin.rglob("*.md")
        if any(s in p.read_text(encoding="utf-8") for s in _LIMITS)
    ]
    assert len(list(plugin.rglob("*.md"))) > 50, "the scan found too few files to mean anything"
    assert copies == [], f"skills restating `rules.specs`: {copies}"


def _seed(root: Path) -> subprocess.CompletedProcess:
    """Run the seed script on a scratch repo, with the bytes it printed, undecoded."""
    return subprocess.run(
        [sys.executable, "-I", str(_SCRIPT), str(root)], capture_output=True, timeout=120,
    )


def _run_seed(root: Path) -> str:
    out = _seed(root)
    assert out.returncode == 0, out.stderr.decode("utf-8", errors="replace")
    return out.stdout.decode("utf-8")


def _rule_items() -> list[str]:
    return [line for line in _shipped_block().splitlines() if line.startswith("    - ")]


def _retired_block() -> str:
    return _script_constant("RETIRED")


def _retired(fragment: str) -> str:
    return next(line.strip() for line in _retired_block().splitlines() if fragment in line)


_HEADER = "openspec/{}: exists (skipped), missing or outdated rules (+ add, - remove):"


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_the_seed_creates_a_missing_config(tmp_path: Path):
    (tmp_path / "openspec").mkdir()
    assert "openspec/config.yaml: created" in _run_seed(tmp_path)
    written = (tmp_path / "openspec" / "config.yaml").read_text(encoding="utf-8")
    assert written == f"schema: spec-driven\n\n{_shipped_block()}\n"


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_config_with_every_rule_is_reported_current(tmp_path: Path):
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes())
    out = _run_seed(tmp_path)
    assert "openspec/config.yaml: exists (skipped), rules current" in out
    assert cfg.read_bytes() == _CONFIG.read_bytes()


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_an_outdated_rule_is_listed_and_the_file_left_alone(tmp_path: Path):
    items = _rule_items()
    tasks_rule = next(i for i in items if "requirement: <spec> / <heading>" in i)
    old_tasks_rule = _retired("`scenario: <spec> / <heading>`")
    # A shipped earlier wording in place of the tasks rule, the repo's own rule
    # (one reading like a shipped rule), CRLF line endings and a different
    # indent: the new rule is listed to add, the earlier wording to remove,
    # and the repo's own lines not at all.
    lines = ["schema: spec-driven", "rules:"]
    for item in items:
        lines.append("  " + (item if item != tasks_rule else old_tasks_rule).strip())
    lines += ["  - A rule of this repo's own.", '  - "Give each scenario a test."']
    original = ("\r\n".join(lines) + "\r\n").encode("utf-8")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(original)
    out = _run_seed(tmp_path)
    assert out.splitlines() == [
        _HEADER.format("config.yaml"),
        "+ tasks: " + tasks_rule.strip(),
        "- tasks: " + old_tasks_rule,
    ]
    assert cfg.read_bytes() == original


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_an_earlier_wording_alone_is_listed_for_removal(tmp_path: Path):
    old_rule = _retired("Keep every scenario heading unique")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + f"    {old_rule}\n".encode("utf-8"))
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), "- specs: " + old_rule]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_the_earlier_configurable_values_wording_is_listed_for_removal_and_the_new_one_added(tmp_path: Path):
    # A repo seeded before the reword holds the old line where the shipped line now sits:
    # the old line is listed to remove and the shipped line to add.
    new_rule = next(i for i in _rule_items() if "config key, spelled exactly" in i)
    old_rule = _retired("as configured, never by a number")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes().replace(new_rule.encode("utf-8"), ("    " + old_rule).encode("utf-8")))
    assert _run_seed(tmp_path).splitlines() == [
        _HEADER.format("config.yaml"), "+ specs: " + new_rule.strip(), "- specs: " + old_rule,
    ]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_the_earlier_manual_line_wording_is_listed_for_removal_and_the_new_one_added(tmp_path: Path):
    # A repo seeded before the `manual: <spec> / <heading>` reword holds the old tasks rule where the shipped one now sits.
    new_rule = next(i for i in _rule_items() if "`manual: <spec> / <heading>: <reason>`. Scenarios are examples" in i)
    old_rule = _retired("`manual: <heading>: <reason>`. Scenarios are examples")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes().replace(new_rule.encode("utf-8"), ("    " + old_rule).encode("utf-8")))
    assert _run_seed(tmp_path).splitlines() == [
        _HEADER.format("config.yaml"), "+ tasks: " + new_rule.strip(), "- tasks: " + old_rule,
    ]


# requirement: cla-setup / OpenSpec authoring rules on setup
@pytest.mark.parametrize(
    "fragment, artifact",
    [("Keep it to one page. Point", "proposal"), ("Keep it to one page: for each", "design")],
)
def test_an_earlier_cap_wording_is_listed_for_removal(tmp_path: Path, fragment: str, artifact: str):
    old_rule = _retired(fragment)
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + f"    {old_rule}\n".encode("utf-8"))
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), f"- {artifact}: " + old_rule]


# requirement: cla-setup / OpenSpec authoring rules on setup
@pytest.mark.parametrize("trailing", [" ", "\t", "  \r"])
def test_an_earlier_wording_with_trailing_whitespace_is_still_listed(tmp_path: Path, trailing: str):
    old_rule = _retired("Keep it to one page. Point")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + f"    {old_rule}{trailing}\n".encode("utf-8"))
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), "- proposal: " + old_rule]


# requirement: cla-setup / OpenSpec authoring rules on setup
@pytest.mark.parametrize("quote", ['"', "'"])
@pytest.mark.parametrize("trailing", ["", " "])
def test_a_quoted_copy_of_an_earlier_wording_is_still_listed(tmp_path: Path, quote: str, trailing: str):
    # The shipped retired line is unquoted; a repo may carry the same text inside quotes.
    old_rule = _retired("Keep it to one page. Point")
    assert old_rule.startswith("- ") and not old_rule[2:].startswith(('"', "'"))
    quoted = f"- {quote}{old_rule[2:]}{quote}"
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + f"    {quoted}{trailing}\n".encode("utf-8"))
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), "- proposal: " + old_rule]


# requirement: cla-setup / OpenSpec authoring rules on setup
@pytest.mark.parametrize(
    "shape",
    [
        '- "{}"',  # double quotes
        "- '{}'",  # single quotes
        "- \"'{}'\"",  # both pairs, dropped one after the other
        "\t- {}\t",  # tab padding around the item
    ],
)
def test_every_retired_wording_is_found_in_each_quoted_shape(tmp_path: Path, shape: str):
    """The comparison is one pass over all rules, so each retired line must still be matched."""
    key, expected, carried = "", [], []
    for line in _retired_block().splitlines():
        if line.startswith("  ") and line.endswith(":") and not line.startswith("    "):
            key = line.strip().rstrip(":")
        elif line.startswith("    - "):
            expected.append(f"- {key}: {line.strip()}")
            body = line.strip()[2:]
            # A line already quoted in the list is carried as it is; the shape wraps the plain ones.
            carried.append("    " + (line.strip() if body.startswith('"') else shape.format(body)))
    assert len(expected) >= 7, "the retired list lost its lines"
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + ("\n".join(carried) + "\n").encode("utf-8"))
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), *expected]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_the_rules_missing_are_listed_in_shipped_order_with_their_artifact(tmp_path: Path):
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(b"rules:\n  specs:\n    - A rule of this repo's own.\n")
    out = _run_seed(tmp_path).splitlines()
    key, expected = "", []
    for line in _shipped_block().splitlines():
        if line.startswith("  ") and line.endswith(":") and not line.startswith("    "):
            key = line.strip().rstrip(":")
        elif line.startswith("    - "):
            expected.append(f"+ {key}: {line.strip()}")
    assert out == [_HEADER.format("config.yaml"), *expected]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_config_over_200_kb_is_compared_right(tmp_path: Path):
    """A large config is read whole and compared right (no size limit on the file)."""
    old_rule = _retired("Keep it to one page. Point")
    own = "".join(f"    - A rule of this repo's own, number {i}, padded out to make the file long.\n" for i in range(3000))
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + own.encode("utf-8") + f"    {old_rule}\n".encode("utf-8"))
    assert cfg.stat().st_size > 200_000
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), "- proposal: " + old_rule]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_backslash_in_a_config_rule_line_is_read_as_typed(tmp_path: Path):
    """A literal backslash in a rule line must not be read as an escape."""
    old_rule = _retired("Keep it to one page. Point")
    own = ["    - A rule with a backslash \\n and \\\\ and C:\\temp\\new in it."]
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes() + ("\n".join([*own, f"    {old_rule}"]) + "\n").encode("utf-8"))
    assert _run_seed(tmp_path).splitlines() == [_HEADER.format("config.yaml"), "- proposal: " + old_rule]


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_an_unreadable_config_is_reported_and_never_read_as_rules_current(tmp_path: Path):
    # A directory named config.yaml exists but cannot be read as a file.
    (tmp_path / "openspec" / "config.yaml").mkdir(parents=True)
    out = _seed(tmp_path)
    text = out.stdout.decode("utf-8")
    assert out.returncode == 1
    assert "rules current" not in text
    assert "openspec/config.yaml: exists (skipped), rules NOT compared: cannot read it" in text


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_without_an_openspec_directory_nothing_is_created_and_the_block_is_printed(tmp_path: Path):
    out = _run_seed(tmp_path)
    assert out.startswith("openspec/config.yaml: not written, no openspec/")
    assert out.rstrip("\n").endswith(_shipped_block().rstrip("\n"))
    assert list(tmp_path.iterdir()) == []


def test_the_seed_script_refuses_a_call_without_a_repo_root():
    out = subprocess.run([sys.executable, "-I", str(_SCRIPT)], capture_output=True, timeout=120)
    assert out.returncode == 2 and out.stdout == b""


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_config_yml_is_compared_and_no_config_yaml_is_created(tmp_path: Path):
    yml = tmp_path / "openspec" / "config.yml"
    yml.parent.mkdir()
    yml.write_text("schema: spec-driven\n", encoding="utf-8")
    out = _run_seed(tmp_path).splitlines()
    assert out[0] == _HEADER.format("config.yml")
    assert len(out) == 1 + len(_rule_items())
    assert all(line.startswith("+ ") for line in out[1:])
    assert not (tmp_path / "openspec" / "config.yaml").exists()
    assert yml.read_text(encoding="utf-8") == "schema: spec-driven\n"


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_utf16_config_is_reported_unreadable_not_listed_as_missing_every_rule(tmp_path: Path):
    # A PowerShell redirect writes UTF-16; read as UTF-8 it matches no rule.
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    original = _CONFIG.read_text(encoding="utf-8").encode("utf-16")
    cfg.write_bytes(original)
    out = _seed(tmp_path)
    text = out.stdout.decode("utf-8")
    assert out.returncode == 1 and "rules NOT compared: cannot read it (not UTF-8 text)" in text
    assert "rules current" not in text and "\n+ " not in text
    assert cfg.read_bytes() == original


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_utf8_byte_order_mark_does_not_hide_a_current_config(tmp_path: Path):
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(b"\xef\xbb\xbf" + _CONFIG.read_bytes())
    assert "exists (skipped), rules current" in _run_seed(tmp_path)


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_write_that_fails_after_the_file_is_created_leaves_no_partial_config(tmp_path: Path, capfd, monkeypatch):
    import builtins
    import importlib.util

    spec = importlib.util.spec_from_file_location("seed_openspec_rules_under_test", _SCRIPT)
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    real_open = builtins.open

    class _Failing:
        def __init__(self, handle):
            self._handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self._handle.close()

        def write(self, _text):
            self._handle.write("schema: spec")  # a partial write, then the disk fills
            raise OSError("disk full")

    seed.open = lambda *a, **k: _Failing(real_open(*a, **k))  # the module's own `open`, not the builtin
    (tmp_path / "openspec").mkdir()
    assert seed.main(["seed", str(tmp_path)]) == 1
    out = capfd.readouterr().out
    assert "write FAILED" in out and "created" not in out
    assert not (tmp_path / "openspec" / "config.yaml").exists()


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_an_existing_config_is_never_removed_when_the_create_is_refused(tmp_path: Path, monkeypatch):
    # A dangling link, or a file made between the check and the create, reaches the create as "already
    # there". Make the check say "absent" for a file that is present, and the create must refuse it.
    import importlib.util

    spec = importlib.util.spec_from_file_location("seed_openspec_rules_under_test2", _SCRIPT)
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(b"mine\n")
    real_exists = Path.exists
    monkeypatch.setattr(Path, "exists", lambda self: False if self == cfg else real_exists(self))
    assert seed.main(["seed", str(tmp_path)]) == 1
    monkeypatch.undo()
    assert cfg.read_bytes() == b"mine\n"


_bash = shutil.which("bash")


def _skill_item_5_block() -> str:
    text = _ITEM_5.read_text(encoding="utf-8").replace("\r\n", "\n")
    match = re.search(r"```bash\n(: \"\$\{ROOT:\?[^`]*?seed_openspec_rules[^`]*?)```", text)
    assert match, "cla-setup/references/openspec-rules.md: no item 5 block found"
    return match.group(1)


def _run_item_5(root: Path, plugin_root: str) -> subprocess.CompletedProcess:
    script = _skill_item_5_block().replace("${CLAUDE_PLUGIN_ROOT}", plugin_root)
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
    return subprocess.run([_bash, "-c", script], env={**env, "ROOT": root.as_posix()},
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)


_needs_bash = pytest.mark.skipif(_bash is None or shutil.which("python3") is None, reason="bash and python3 are required")


# requirement: cla-setup / OpenSpec authoring rules on setup
@_needs_bash
def test_the_skills_command_runs_the_script_and_says_so_when_the_plugin_root_is_unresolved(tmp_path: Path):
    (tmp_path / "openspec").mkdir()
    plugin = _SKILL.parents[2].as_posix()
    ok = _run_item_5(tmp_path, plugin)
    assert ok.returncode == 0 and "openspec/config.yaml: created" in ok.stdout, ok.stderr
    (tmp_path / "openspec" / "config.yaml").unlink()
    # An unsubstituted `${CLAUDE_PLUGIN_ROOT}` expands to nothing in the shell.
    lost = _run_item_5(tmp_path, "")
    assert lost.returncode != 0 and "NOT checked, seed script not found" in lost.stdout
    assert not (tmp_path / "openspec" / "config.yaml").exists()


def _budget_item(text: str) -> str:
    return next(line for line in text.splitlines() if "requirements across all its specs" in line)


def _facts(root: Path, text: str) -> None:
    (root / "cla.io").mkdir(exist_ok=True)
    (root / "cla.io" / "project-facts.md").write_text(text, encoding="utf-8")


# requirement: cla-setup / Stakes and change budget on setup
def test_the_default_budget_is_the_protected_one_and_lean_swaps_in_its_numbers(tmp_path: Path):
    protected = _budget_item(_shipped_block())
    assert "at most 25 requirements across all its specs" in protected and "at most 6,000 words in total" in protected
    (tmp_path / "openspec").mkdir()
    _facts(tmp_path, "## Stakes\n\n- Change budget: lean\n")
    assert "openspec/config.yaml: created" in _run_seed(tmp_path)
    written = (tmp_path / "openspec" / "config.yaml").read_text(encoding="utf-8")
    lean = _budget_item(written)
    assert "at most 12 requirements across all its specs" in lean and "at most 3,000 words in total" in lean
    assert protected not in written
    # A protected line, or none, seeds the protected sentence.
    other = tmp_path / "other"
    (other / "openspec").mkdir(parents=True)
    _facts(other, "- Change budget: protected\n")
    _run_seed(other)
    assert _budget_item((other / "openspec" / "config.yaml").read_text(encoding="utf-8")) == protected


# requirement: cla-setup / Stakes and change budget on setup
def test_a_config_with_edited_budget_numbers_is_reported_current(tmp_path: Path):
    edited = _CONFIG.read_text(encoding="utf-8").replace("at most 25 requirements", "at most 40 requirements")
    assert edited != _CONFIG.read_text(encoding="utf-8")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(edited.encode("utf-8"))
    assert "exists (skipped), rules current" in _run_seed(tmp_path)
    assert cfg.read_bytes() == edited.encode("utf-8")


# requirement: cla-setup / Stakes and change budget on setup
def test_a_config_with_the_other_preset_is_reported_current_not_rewritten(tmp_path: Path):
    _facts(tmp_path, "- Change budget: lean\n")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(_CONFIG.read_bytes())
    assert "rules current" in _run_seed(tmp_path)


# requirement: cla-setup / OpenSpec authoring rules on setup
def test_a_config_with_the_per_spec_cap_wordings_lists_them_out_and_the_budget_in(tmp_path: Path):
    # The config as it stood before the change budget: both bloat rules and no budget or stakes line.
    old = (
        _CONFIG.read_text(encoding="utf-8")
        .replace(_budget_item(_CONFIG.read_text(encoding="utf-8")) + "\n", "")
    )
    new45 = next(i for i in _rule_items() if "500 characters or fewer in plain words" in i)
    new46 = next(i for i in _rule_items() if i.startswith('    - "One outcome per requirement'))
    old45 = _retired("add a new capability rather than a ninth")
    old46 = _retired("put the second outcome in a new capability")
    assert new45 in old and new46 in old
    old = old.replace(new45, "    " + old45).replace(new46, "    " + old46)
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(old.encode("utf-8"))
    out = _run_seed(tmp_path).splitlines()
    assert out == [
        _HEADER.format("config.yaml"),
        "+ proposal: " + _budget_item(_shipped_block()).strip(),
        "+ specs: " + new45.strip(),
        "+ specs: " + new46.strip(),
        "- specs: " + old45,
        "- specs: " + old46,
    ]
    assert cfg.read_bytes() == old.encode("utf-8")


# requirement: cla-setup / Stakes and change budget on setup
def test_the_two_bloat_rules_are_gone_from_the_shipped_block():
    block = _shipped_block()
    assert "ninth" not in block and "squeeze" not in block and "in a new capability" not in block
    assert "at most 8 requirements" not in block


# requirement: cla-setup / Stakes and change budget on setup
def test_the_facts_reference_asks_for_stakes_and_names_the_budget_line():
    text = (_SKILL.parent / "references" / "facts-file.md").read_text(encoding="utf-8")
    assert "## Stakes" in text and "- Change budget: lean" in text and "- Change budget: protected" in text


_SHARED_DEFAULT = ("money", "personal data", "accessibility", "the user's own files", "anything shipped to other repos")


def _skills_ref(*parts: str) -> str:
    return (_SKILL.parents[1].joinpath(*parts)).read_text(encoding="utf-8")


_FLOOR = ("security", "writes to a user's files", "honesty claims")


def _areas(text: str, start: str, end: str) -> list[str]:
    """The areas listed between two markers, split on commas and a closing "and" or "or"."""
    body = " ".join(text.split()).split(start, 1)[1].split(end, 1)[0]
    return [a.strip() for a in re.split(r",\s*(?:and |or )?|\s+(?:and|or)\s+", body) if a.strip()]


def _protected_clauses() -> dict[str, tuple[str, str, str]]:
    """The three places that state the protected list inline, because they are copied into other repos
    (or read there) and cannot follow a pointer into the plugin: (text, start marker, end marker)."""
    models = _skills_ref("_shared", "references", "model-routing.md")
    sizing = models.split("A second review pass", 1)[1].split("economy-rules-file:review-sizing:end", 1)[0]
    economy = next(
        line for line in _skills_ref("_shared", "references", "economy-rules-file.md").splitlines()
        if line.startswith("- Protected rules")
    )
    seeded = next(i for i in _rule_items() if "Protected areas are the ones" in i)
    return {
        "model-routing.md": (sizing, "with no such section ", ", with \"anything shipped"),
        "economy-rules-file.md": (economy, "with no such section ", "; always security"),
        "seeded rule": (seeded, "the default is ", ". Security"),
    }


def _master_phrases() -> tuple[str, str]:
    """The default list and the floor, word for word as `blocking-findings.md` "What is protected" has them."""
    shared = " ".join(_skills_ref("_shared", "references", "blocking-findings.md").split())
    default = shared.split("has no Stakes section: ", 1)[1].split(". It is the set", 1)[0]
    floor = shared.split("always protected whatever the Stakes list says:** ", 1)[1].split(" (a statement", 1)[0]
    return default, floor


# requirement: cla-setup / Stakes and change budget on setup
def test_every_inline_protected_clause_matches_blocking_findings_exactly():
    """Owner decision: `blocking-findings.md` is the master wording, and every inline copy uses its
    items in its words, so a copy cannot say "safe writes" where the master says "safety of writes"."""
    shared = _skills_ref("_shared", "references", "blocking-findings.md")
    default = _areas(shared, "has no Stakes section: ", ". It is the set")
    assert default == list(_SHARED_DEFAULT), "blocking-findings.md default list changed: update every inline copy"
    floor = " ".join(shared.split()).split("- **The floor", 1)[1]
    for word in _FLOOR:
        assert word in floor, f"blocking-findings.md floor lacks {word}"
    master_default, master_floor = _master_phrases()
    assert master_default == "money, personal data, accessibility, the user's own files, and anything shipped to other repos"
    assert master_floor == "security, safety of writes to a user's files, and honesty claims"
    for site, (text, start, end) in _protected_clauses().items():
        flat = " ".join(text.split())
        assert "Stakes section of `cla.io/project-facts.md`" in flat or "Stakes section of cla.io/project-facts.md" in flat, site
        assert _areas(text, start, end) == list(_SHARED_DEFAULT), f"{site}: default list differs from blocking-findings.md"
        assert master_default in flat, f"{site}: the default list is not worded as blocking-findings.md words it"
        assert master_floor in flat.lower(), f"{site}: the floor is not worded as blocking-findings.md words it"
    facts = " ".join(_skills_ref("cla-setup", "references", "facts-file.md").split())
    assert f"(any of {master_default}; or `none`)" in facts, "cla-setup's Stakes options are not worded as the master"
    # The two prose copies aligned by hand: the shipped README's glossary and the developer guide's.
    readme = " ".join((_SKILL.parents[2] / "README.md").read_text(encoding="utf-8").split())
    assert f"(by default {master_default}), and always {master_floor};" in readme, (
        "the plugin README's protected-area example drifted")
    guide = " ".join((_REPO / "DEVELOPER-GUIDE.md").read_text(encoding="utf-8").split())
    assert f"By default: {master_default}." in guide, "DEVELOPER-GUIDE's default list drifted"
    assert f"{master_floor[0].upper()}{master_floor[1:]} are always protected." in guide, "DEVELOPER-GUIDE's floor drifted"


# requirement: cla-setup / Stakes and change budget on setup
def test_the_default_list_is_cla_setups_option_set():
    shared = _skills_ref("_shared", "references", "blocking-findings.md")
    facts = _skills_ref("cla-setup", "references", "facts-file.md")
    options = _areas(facts, "`- Protected areas:` (any of ", "; or `none`)")
    assert _areas(shared, "has no Stakes section: ", ". It is the set") == list(_SHARED_DEFAULT)
    assert options == list(_SHARED_DEFAULT), f"cla-setup's Stakes options differ: {options}"


# requirement: cla-setup / Stakes and change budget on setup
def test_a_config_with_the_hard_coded_areas_lists_them_out_and_the_stakes_rule_in(tmp_path: Path):
    old_line = _retired("are protected: a rewrite compresses")
    new_line = next(i for i in _rule_items() if "Protected areas are the ones" in i).strip()
    text = _CONFIG.read_text(encoding="utf-8")
    assert "    " + new_line in text
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(text.replace("    " + new_line, "    " + old_line).encode("utf-8"))
    out = _run_seed(tmp_path).splitlines()
    assert out == [_HEADER.format("config.yaml"), "+ specs: " + new_line, "- specs: " + old_line]


# requirement: cla-setup / Stakes and change budget on setup
def test_a_config_with_the_safe_writes_wording_lists_it_out_and_the_master_wording_in(tmp_path: Path):
    """The protected-areas rule was reworded to blocking-findings.md's words; a repo seeded with the
    earlier "safe writes" line is told to swap it, not left holding both."""
    old_line = _retired("Security, safe writes to a user's files and honesty claims")
    new_line = next(i for i in _rule_items() if "Protected areas are the ones" in i).strip()
    assert "safety of writes to a user's files" in new_line and "safe writes" not in new_line
    text = _CONFIG.read_text(encoding="utf-8")
    cfg = tmp_path / "openspec" / "config.yaml"
    cfg.parent.mkdir()
    cfg.write_bytes(text.replace("    " + new_line, "    " + old_line).encode("utf-8"))
    out = _run_seed(tmp_path).splitlines()
    assert out == [_HEADER.format("config.yaml"), "+ specs: " + new_line, "- specs: " + old_line]
