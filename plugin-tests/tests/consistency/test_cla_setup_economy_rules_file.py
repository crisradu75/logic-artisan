"""cla-setup writes the repo's two economy rules files, and the text comes from sources that exist once.

`/cla:cla-setup` item 7a copies `skills/_shared/references/economy-rules-file.md` into
`.claude/rules/cla-economy.md` in a consuming repo, which every session loads, and renders
`orchestration-rules-file.md` with two sources inlined at its include markers
(`orchestration-economy.md` whole, and the span of `model-routing.md` between its review-sizing
markers) into `.claude/cla-orchestration.md`, which is read only on demand. The plugin owns both
files whole and replaces them on every run. The work is done by
`cla-setup/scripts/render_economy_rules.py`; the block that runs it is extracted from
`references/economy-rules-block.md` and run under bash here, with the plugin root substituted as a
literal (it is text in the skill, not an environment variable), against a copy of the plugin's
sources and the script. Every test writes only under `tmp_path`.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
_SKILLS = _REPO / ".claude" / "plugins" / "cla" / "skills"
_SKILL = _SKILLS / "cla-setup" / "SKILL.md"
_SETUP_REFS = _SKILLS / "cla-setup" / "references"
# Part 1 items 5, 6, 7 and 7a keep their blocks in these files, in this order.
_PART_1_REFS = ("openspec-rules.md", "ledgers-and-run-notes.md", "economy-rules-block.md")
_REFS = _SKILLS / "_shared" / "references"
_ROUTING = _REFS / "model-routing.md"
_ECONOMY = _REFS / "orchestration-economy.md"
_FRAME = _REFS / "economy-rules-file.md"
_ORCHESTRATION_FRAME = _REFS / "orchestration-rules-file.md"
_SOURCES = ("economy-rules-file.md", "orchestration-rules-file.md", "orchestration-economy.md", "model-routing.md")
_RENDER = _SKILLS / "cla-setup" / "scripts" / "render_economy_rules.py"
_STAMP_SCRIPT = _SKILLS / "cla-setup" / "scripts" / "setup_stamp.py"
_MANIFEST = _SKILLS.parent / ".claude-plugin" / "plugin.json"


def _find_bash() -> str | None:
    """Git Bash on Windows, else the first `bash` on PATH that can read a `C:/`-style path.

    On Windows `shutil.which("bash")` can resolve to the WSL launcher, which cannot read `C:/`
    paths, so the git install's own bash is tried first and every candidate is probed."""
    candidates: list[str] = []
    git = shutil.which("git")
    if git:
        for parent in Path(git).resolve().parents:
            for rel in (("usr", "bin", "bash.exe"), ("bin", "bash.exe")):
                if parent.joinpath(*rel).is_file():
                    candidates.append(str(parent.joinpath(*rel)))
    found = shutil.which("bash")
    if found:
        candidates.append(found)
    for candidate in candidates:
        try:
            probe = subprocess.run([candidate, "-c", f'test -r "{_SKILL.as_posix()}"'], capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0:
            return candidate
    return None


_BASH = _find_bash()
# A bash run is slow on Windows and parallel workers multiply it; keep generous headroom.
_BASH_TIMEOUT = 120
_GIT = shutil.which("git")
_RULES = Path(".claude") / "rules" / "cla-economy.md"
_ORCHESTRATION = Path(".claude") / "cla-orchestration.md"
# Bytes of the one file that held all of this before it was split in two, by `wc -c`.
_OLD_SINGLE_FILE_BYTES = 12490
_BEGIN = "<!-- economy-rules-file:review-sizing:begin -->"
_END = "<!-- economy-rules-file:review-sizing:end -->"
# Names that mean nothing in a repo with no plugin installed.
_PLUGIN_ONLY = ("/cla:", "lite-pr", "multi-lite", "multi-pr", "multi-spec", "spec-to-pr", "Handoff Issue",
                "revise.md", "model-routing.md", "orchestration-economy.md", "--pr-rounds")

_needs_tools = pytest.mark.skipif(
    _BASH is None or _GIT is None or shutil.which("python3") is None,
    reason="bash, git and python3 are required (Part 1 item 5 runs a python3 script)",
)


def _skill_text() -> str:
    return (_SETUP_REFS / "economy-rules-block.md").read_text(encoding="utf-8")


def _block() -> str:
    match = re.search(r"```bash\n(: \"\$\{ROOT:\?[^`]*?render_economy_rules\.py[^`]*?)```", _skill_text())
    assert match, "cla-setup/references/economy-rules-block.md: no economy-rules-file block found"
    return match.group(1)


def _plugin(dest: Path, crlf: bool = False, edit=None) -> Path:
    """A copy of the four sources, and the scripts items 5 and 7a run, under `dest`, laid out as the blocks read them."""
    refs = dest / "skills" / "_shared" / "references"
    refs.mkdir(parents=True)
    scripts = dest / "skills" / "cla-setup" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copyfile(_SKILLS / "cla-setup" / "scripts" / "seed_openspec_rules.py", scripts / "seed_openspec_rules.py")
    shutil.copyfile(_RENDER, scripts / _RENDER.name)
    # Item 7b's stamp script, and the manifest it reads the running version from.
    shutil.copyfile(_STAMP_SCRIPT, scripts / _STAMP_SCRIPT.name)
    (dest / ".claude-plugin").mkdir()
    shutil.copyfile(_MANIFEST, dest / ".claude-plugin" / "plugin.json")
    for name in _SOURCES:
        text = (_REFS / name).read_bytes().decode("utf-8").replace("\r\n", "\n")
        if edit is not None:
            text = edit(name, text)
        refs.joinpath(name).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return dest


def _bash(script: str, root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_BASH, "-c", script],
        # Forward slashes: a POSIX shell reads `C:\...` backslashes as escapes.
        # No CLAUDE_PLUGIN_ROOT: the block gets the plugin path only as text substituted into it.
        env={**{k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"},
             "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
             "ROOT": str(root).replace("\\", "/")},
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=_BASH_TIMEOUT,
    )


def _run(root: Path, plugin: Path) -> str:
    script = _block().replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix())
    out = _bash(script, root)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def _written(root: Path, rel: Path = _RULES) -> str:
    return (root / rel).read_bytes().decode("utf-8")


def _said(rules: str, orchestration: str) -> str:
    """The script's whole output when neither file is replaced."""
    return f".claude/rules/cla-economy.md: {rules}\n.claude/cla-orchestration.md: {orchestration}"


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_repo_without_the_file_gets_it_created_with_no_paths_frontmatter(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    assert _run(root, plugin) == _said("created", "created")
    text = _written(root)
    assert text.startswith("# Economy rules"), "the file must open on its heading, not frontmatter"
    assert not re.search(r"^paths:", text, re.M)
    assert not text.startswith("---")


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_an_edited_copy_is_replaced_and_the_next_run_is_unchanged(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    _run(root, plugin)
    fresh = (root / _RULES).read_bytes()
    (root / _RULES).write_bytes(fresh + b"a hand edit\n")
    assert _run(root, plugin).splitlines()[0] == ".claude/rules/cla-economy.md: replaced"
    assert (root / _RULES).read_bytes() == fresh
    assert _run(root, plugin) == _said("unchanged", "unchanged")
    assert (root / _RULES).read_bytes() == fresh


def _part_1_blocks() -> list[str]:
    part_1 = _SKILL.read_text(encoding="utf-8").split("## Part 1 — Structure", 1)[1].split("## Part 2 — Facts", 1)[0]
    part_1 += "".join("\n" + (_SETUP_REFS / name).read_text(encoding="utf-8") for name in _PART_1_REFS)
    return re.findall(r"```bash\n(.*?)```", part_1, re.S)


def _hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and ".git" not in p.relative_to(root).parts}


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_full_part_1_run_changes_no_existing_file_but_the_gitignore_and_the_rules_files(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    subprocess.run([_GIT, "init", "-q", str(root)], check=True, capture_output=True)
    existing = {
        "CLAUDE.md": "# the repo's own rules\n",
        "README.md": "readme\n",
        ".gitignore": "node_modules/\n",
        ".claude/rules/cla-economy.md": "a stale copy\n",
        ".claude/cla-orchestration.md": "a stale copy\n",
        ".claude/rules/own.md": "the repo's own rule file\n",
        "openspec/config.yaml": "schema: spec-driven\n",
        "cla.io/feedback/notes.md": "filled notes\n",
        "cla.io/retro/spec-to-pr-runs.jsonl": '{"a": 1}\n',
        "cla.io/retro/lite-pr-runs.jsonl": '{"b": 1}\n',
    }
    for name, body in existing.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(body, encoding="utf-8", newline="")
    before = _hashes(root)
    blocks = _part_1_blocks()
    assert any("render_economy_rules.py" in b for b in blocks) and len(blocks) >= 7
    for block in blocks:
        out = _bash(block.replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix()), root)
        assert out.returncode == 0, out.stderr
    after = _hashes(root)
    changed = {name for name in before if after.get(name) != before[name]}
    assert changed == {".gitignore", ".claude/rules/cla-economy.md", ".claude/cla-orchestration.md"}
    # Only the lessons log and the stamp were missing; no overlay and nothing else is created.
    assert set(after) - set(before) == {"cla.io/lessons-learned/lessons-learned.md", "cla.io/setup-stamp.json"}
    assert not (root / "cla.io" / "overlays").exists()
    assert after["CLAUDE.md"] == before["CLAUDE.md"]
    assert (root / ".gitignore").read_text(encoding="utf-8").startswith("node_modules/\n")


_SIZING_ROWS = ("| Low risk, docs | `comment-analyzer` | Sonnet |", "| Low risk, code | `code-reviewer` | Sonnet |",
                "| High risk | `code-reviewer` + `silent-failure-hunter` | Opus |", "| Risk | Implementer model |")


# requirement: cla-setup / Every session loads only the short rules file
@_needs_tools
def test_the_orchestration_rules_are_in_the_second_file_only(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    _run(root, plugin)
    short, second = _written(root), _written(root, _ORCHESTRATION)
    rules = re.findall(r"^\d+\. \*\*(.+?)\*\*", _ECONOMY.read_text(encoding="utf-8"), re.M)
    assert len(rules) >= 7, "the economy source lost its numbered rules"
    moved = (*rules, *_SIZING_ROWS, "git status --porcelain --ignored --untracked-files=all", "Unsure means high",
             "never lower", "Other prose is low risk", "## Review sizing by risk", "# Orchestration cost rules")
    for text in moved:
        assert text in second, f"{text!r} is missing from the orchestration file"
        assert text not in short, f"{text!r} is in the file every session loads"
    assert "`spec-to-pr` Revise's prose-dominant row" not in " ".join(second.split()), "text after the end marker leaked"
    # What stays, and the pointer that makes the second file reachable.
    for kept in ("## Model by task", "## Quality floor", "Pass an explicit `model:` on every dispatch"):
        assert kept in short and kept not in second, kept
    pointer = " ".join(short.split("## Before you orchestrate", 1)[1].split())
    assert ("Before you dispatch an agent, open a pull request, size or dispatch its review, or run test suites "
            "across parallel agents, read `.claude/cla-orchestration.md`") in pointer
    # The quality floor's debris check needs rule 7, so an implementer is not told to skip the file.
    assert "An agent that implements what it was handed reads only rule 7 there, before its final test run" in pointer
    assert "An agent that only reviews what it was handed does not need the file." in pointer
    assert "below" not in short, "the short file points at text that moved"


# requirement: cla-setup / Every session loads only the short rules file
@_needs_tools
def test_the_file_every_session_loads_is_at_most_a_third_of_the_old_one(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    _run(root, plugin)
    size = len((root / _RULES).read_bytes())
    assert size * 3 <= _OLD_SINGLE_FILE_BYTES, f"{size} bytes load into every session"


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_the_written_files_hold_no_marker_and_no_plugin_only_name(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    _run(root, plugin)
    for rel in (_RULES, _ORCHESTRATION):
        text = _written(root, rel)
        assert "<!--" not in text, f"an include or extraction marker leaked into {rel}"
        assert "${CLAUDE_PLUGIN_ROOT}" not in text
        # The one plugin name allowed: the file says which command rewrites it.
        scanned = text.replace("`/cla:cla-setup`", "")
        for name in _PLUGIN_ONLY:
            assert name not in scanned, f"{rel} names {name!r}, which means nothing without the plugin"
        assert "`/cla:cla-setup`" in text, f"{rel} does not name the setup step that rewrites it"


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_crlf_and_lf_sources_render_the_same_bytes_and_compare_unchanged(tmp_path: Path) -> None:
    crlf_plugin = _plugin(tmp_path / "crlf", crlf=True)
    lf_plugin = _plugin(tmp_path / "lf")
    from_crlf, from_lf = tmp_path / "from_crlf", tmp_path / "from_lf"
    from_crlf.mkdir()
    from_lf.mkdir()
    assert _run(from_crlf, crlf_plugin) == _said("created", "created")
    assert _run(from_lf, lf_plugin) == _said("created", "created")
    assert (from_crlf / _RULES).read_bytes() == (from_lf / _RULES).read_bytes()
    assert (from_crlf / _ORCHESTRATION).read_bytes() == (from_lf / _ORCHESTRATION).read_bytes()
    assert b"\r" not in (from_crlf / _RULES).read_bytes() + (from_crlf / _ORCHESTRATION).read_bytes()
    assert _run(from_crlf, lf_plugin) == _said("unchanged", "unchanged")
    assert _run(from_lf, crlf_plugin) == _said("unchanged", "unchanged")


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_the_markers_occur_once_and_a_footnote_after_the_table_still_extracts(tmp_path: Path) -> None:
    routing = _ROUTING.read_text(encoding="utf-8")
    assert routing.count(_BEGIN) == 1 and routing.count(_END) == 1
    assert routing.index(_BEGIN) < routing.index("## Review sizing by risk") < routing.index(_END)
    assert routing.index(_END) < routing.index("The mechanical prose-dominant count is in `spec-to-pr` Revise")
    footnote = "A footnote added after the sizing table."
    plugin = _plugin(tmp_path / "plugin", edit=lambda name, text: (
        text.replace(_END, footnote + "\n" + _END) if name == "model-routing.md" else text))
    root = tmp_path / "repo"
    root.mkdir()
    _run(root, plugin)
    assert footnote in _written(root, _ORCHESTRATION)


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_missing_source_or_plugin_root_writes_nothing_and_says_so(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    no_markers = _plugin(tmp_path / "plugin", edit=lambda name, text: (
        text.replace(_BEGIN, "").replace(_END, "") if name == "model-routing.md" else text))
    out = _bash(_block().replace("${CLAUDE_PLUGIN_ROOT}", no_markers.as_posix()), root)
    assert out.returncode != 0 and "NOT written" in out.stdout
    assert not (root / _RULES).exists()
    # An unsubstituted `${CLAUDE_PLUGIN_ROOT}` expands to nothing in the shell: no script is found.
    unresolved = _bash(_block(), root)
    assert unresolved.returncode != 0 and "render_economy_rules.py" in unresolved.stderr
    assert not (root / ".claude").exists()


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@pytest.mark.parametrize("chain", ["multi-lite", "multi-pr", "multi-spec"])
def test_each_chain_names_the_rules_file_reference_and_copies_none_of_its_rules(chain: str) -> None:
    text = (_SKILLS / chain / "SKILL.md").read_text(encoding="utf-8")
    assert "skills/_shared/references/orchestration-rules-file.md" in text, f"{chain}/SKILL.md does not name the reference"
    own = " ".join(text.split())
    frames = _FRAME.read_text(encoding="utf-8") + _ORCHESTRATION_FRAME.read_text(encoding="utf-8")
    prose = [line for line in frames.splitlines() if not line.startswith(("#", "<!--"))]
    words = " ".join(prose).split()
    assert len(words) > 100, "the reference lost its authored text"
    for i in range(len(words) - 7):
        window = " ".join(words[i:i + 8])
        assert window not in own, f"{chain}/SKILL.md copies the reference: {window!r}"


def _rendered(tmp_path: Path, name: str = "good") -> tuple[Path, Path, bytes]:
    """A repo holding a correctly written rules file, its plugin copy, and the file's bytes."""
    root, plugin = tmp_path / f"{name}-repo", _plugin(tmp_path / f"{name}-plugin")
    root.mkdir()
    assert _run(root, plugin) == _said("created", "created")
    return root, plugin, (root / _RULES).read_bytes()


def _part_1_block(marker: str) -> str:
    matches = [b for b in _part_1_blocks() if marker in b]
    assert len(matches) == 1, f"{len(matches)} Part 1 blocks hold {marker!r}"
    return matches[0]


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_full_part_1_run_on_an_empty_repo_builds_the_tree_and_creates_no_overlay(tmp_path: Path) -> None:
    root, plugin = tmp_path / "repo", _plugin(tmp_path / "plugin")
    root.mkdir()
    subprocess.run([_GIT, "init", "-q", str(root)], check=True, capture_output=True)
    for block in _part_1_blocks():
        out = _bash(block.replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix()), root)
        assert out.returncode == 0, out.stderr
    files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts}
    assert files == {
        "cla.io/retro/spec-to-pr-runs.jsonl", "cla.io/retro/lite-pr-runs.jsonl", "cla.io/feedback/notes.md",
        "cla.io/lessons-learned/lessons-learned.md", ".gitignore", ".claude/rules/cla-economy.md",
        ".claude/cla-orchestration.md", "cla.io/setup-stamp.json",
    }, files
    for directory in ("decisions", "feedback", "retro", "lessons-learned"):
        assert (root / "cla.io" / directory).is_dir()
    assert (root / "cla.io" / "retro" / "spec-to-pr-runs.jsonl").stat().st_size == 0
    assert (root / ".gitignore").read_text(encoding="utf-8").splitlines() == ["cla.io/retro/*-run-notes-*.md"]
    assert not (root / "cla.io" / "overlays").exists()
    assert not (root / "openspec").exists()


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_clone_local_or_machine_wide_ignore_of_the_notes_still_gets_the_gitignore_line(tmp_path: Path) -> None:
    """Only a committed `.gitignore` protects other clones, so a hidden-here pattern does not count."""
    block = _part_1_block("created: .gitignore run-notes line")
    pattern = "cla.io/retro/*-run-notes-*.md\n"
    for where in ("info-exclude", "excludes-file"):
        root = tmp_path / where
        root.mkdir()
        subprocess.run([_GIT, "init", "-q", str(root)], check=True, capture_output=True)
        if where == "info-exclude":
            (root / ".git" / "info").mkdir(exist_ok=True)
            (root / ".git" / "info" / "exclude").write_text(pattern, encoding="utf-8")
        else:
            excludes = tmp_path / "excludes-file.txt"
            excludes.write_text(pattern, encoding="utf-8")
            subprocess.run([_GIT, "-C", str(root), "config", "core.excludesFile", excludes.as_posix()],
                           check=True, capture_output=True)
        out = _bash(block, root)
        assert out.returncode == 0, out.stderr
        assert out.stdout.strip() == "created: .gitignore run-notes line", where
        assert (root / ".gitignore").read_bytes() == b"cla.io/retro/*-run-notes-*.md\n", where


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_an_existing_file_with_crlf_endings_that_equals_the_render_is_unchanged(tmp_path: Path) -> None:
    root, plugin, fresh = _rendered(tmp_path)
    crlf = fresh.replace(b"\n", b"\r\n")
    (root / _RULES).write_bytes(crlf)
    assert _run(root, plugin) == _said("unchanged", "unchanged")
    assert (root / _RULES).read_bytes() == crlf, "an unchanged file must not be rewritten"


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_file_differing_only_in_trailing_blank_lines_is_replaced_not_unchanged(tmp_path: Path) -> None:
    root, plugin, fresh = _rendered(tmp_path)
    (root / _RULES).write_bytes(fresh + b"\n\n")
    out = _run(root, plugin)
    assert out.splitlines()[0] == ".claude/rules/cla-economy.md: replaced"
    assert (root / _RULES).read_bytes() == fresh


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_replaced_file_says_local_edits_were_overwritten(tmp_path: Path) -> None:
    root, plugin, fresh = _rendered(tmp_path)
    (root / _RULES).write_bytes(fresh + b"a hand edit\n")
    out = _run(root, plugin)
    assert out.splitlines()[0] == ".claude/rules/cla-economy.md: replaced"
    assert "local edits" in out and "overwritten" in out


def _without(name: str, text_edit):
    return lambda n, text: text_edit(text) if n == name else text


def _unlink(name: str):
    return lambda plugin: (plugin / "skills" / "_shared" / "references" / name).unlink()


def _empty(name: str):
    return lambda plugin: (plugin / "skills" / "_shared" / "references" / name).write_bytes(b"")


_BAD_SOURCES = {
    "end marker missing alone": (_without("model-routing.md", lambda t: t.replace(_END, "")), None),
    "begin marker missing alone": (_without("model-routing.md", lambda t: t.replace(_BEGIN, "")), None),
    "duplicate begin marker": (_without("model-routing.md", lambda t: t.replace(_BEGIN, _BEGIN + "\n" + _BEGIN)), None),
    "duplicate end marker": (_without("model-routing.md", lambda t: t.replace(_END, _END + "\n" + _END)), None),
    "end marker before begin marker": (_without("model-routing.md", lambda t: (
        t.replace(_BEGIN, "@@B@@").replace(_END, _BEGIN).replace("@@B@@", _END))), None),
    "marker with a trailing space": (_without("model-routing.md", lambda t: t.replace(_END, _END + " ")), None),
    "empty span between the markers": (_without("model-routing.md", lambda t: (
        t.split(_BEGIN)[0] + _BEGIN + "\n" + _END + t.split(_END)[1])), None),
    "cost-rules include marker deleted": (_without("orchestration-rules-file.md",
                                                   lambda t: t.replace("<!-- include: cost-rules -->\n", "")), None),
    "review-sizing include marker deleted": (_without("orchestration-rules-file.md",
                                                      lambda t: t.replace("<!-- include: review-sizing -->\n", "")), None),
    "include marker with a trailing space": (_without("orchestration-rules-file.md", lambda t: t.replace(
        "<!-- include: cost-rules -->", "<!-- include: cost-rules --> ")), None),
    "include marker twice": (_without("orchestration-rules-file.md", lambda t: t.replace(
        "<!-- include: cost-rules -->", "<!-- include: cost-rules -->\n\n<!-- include: cost-rules -->")), None),
    "stray comment in the frame": (_without("orchestration-rules-file.md", lambda t: t + "\n<!-- note -->\n"), None),
    "stray comment in the short file": (_without("economy-rules-file.md", lambda t: t + "\n<!-- note -->\n"), None),
    "short file missing": (None, _unlink("economy-rules-file.md")),
    "short file empty": (None, _empty("economy-rules-file.md")),
    "frame missing": (None, _unlink("orchestration-rules-file.md")),
    "frame empty": (None, _empty("orchestration-rules-file.md")),
    "cost rules missing": (None, _unlink("orchestration-economy.md")),
    "cost rules empty": (None, _empty("orchestration-economy.md")),
    "routing missing": (None, _unlink("model-routing.md")),
    "routing empty": (None, _empty("model-routing.md")),
}


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
@pytest.mark.parametrize("case", sorted(_BAD_SOURCES))
def test_a_bad_source_writes_nothing_and_leaves_a_good_file_untouched(tmp_path: Path, case: str) -> None:
    edit, post = _BAD_SOURCES[case]
    bad = _plugin(tmp_path / "bad-plugin", edit=edit)
    if post is not None:
        post(bad)
    script = _block().replace("${CLAUDE_PLUGIN_ROOT}", bad.as_posix())
    fresh_root = tmp_path / "fresh-repo"
    fresh_root.mkdir()
    out = _bash(script, fresh_root)
    assert out.returncode != 0 and "NOT written" in out.stdout, (out.stdout, out.stderr)
    assert not (fresh_root / ".claude").exists(), "a failed run created the rules directory or file"
    root, _plugin_ok, good = _rendered(tmp_path)
    second = (root / _ORCHESTRATION).read_bytes()
    out = _bash(script, root)
    assert out.returncode != 0 and "NOT written" in out.stdout, (out.stdout, out.stderr)
    assert (root / _RULES).read_bytes() == good and (root / _ORCHESTRATION).read_bytes() == second
    assert out.stdout.count("NOT written") == 2, "each file is reported"
    assert sorted(p.name for p in (root / ".claude" / "rules").iterdir()) == ["cla-economy.md"], "a temp file was left behind"


def _load_render(plugin: Path):
    """The renderer from a plugin copy, imported, so a test can make one step fail."""
    spec = importlib.util.spec_from_file_location("render_copy", plugin / "skills" / "cla-setup" / "scripts" / _RENDER.name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_failed_replace_says_not_written_and_keeps_the_existing_file(tmp_path: Path, monkeypatch, capsys) -> None:
    """The text goes to a temp file first: a failure never truncates a good file or leaves the temp file."""
    root, plugin, good = _rendered(tmp_path)
    (root / _RULES).write_bytes(good + b"a hand edit\n")
    render = _load_render(plugin)

    def refuse(src, dst):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(render.os, "replace", refuse)
    assert render.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert out.startswith(".claude/rules/cla-economy.md: NOT written") and "simulated replace failure" in out
    assert (root / _RULES).read_bytes() == good + b"a hand edit\n"
    assert sorted(p.name for p in (root / _RULES.parent).iterdir()) == ["cla-economy.md"]


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_the_temp_file_has_a_unique_name_and_spares_an_entry_of_the_old_fixed_name(tmp_path: Path) -> None:
    root, plugin, good = _rendered(tmp_path)
    (root / _RULES).write_bytes(b"a stale copy\n")
    stale = root / _RULES.parent / "cla-economy.md.tmp"
    stale.mkdir()
    (stale / "keep.txt").write_bytes(b"someone else's\n")
    assert _run(root, plugin).splitlines()[0] == ".claude/rules/cla-economy.md: replaced"
    assert (root / _RULES).read_bytes() == good
    assert (stale / "keep.txt").read_bytes() == b"someone else's\n"


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_a_rules_path_that_is_not_the_plugin_file_is_refused_and_left_alone(tmp_path: Path) -> None:
    root, plugin, _good = _rendered(tmp_path)
    script = _block().replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix())
    rules = root / _RULES
    rules.unlink()
    rules.mkdir()
    out = _bash(script, root)
    assert out.returncode == 1 and "NOT written" in out.stdout and "not a regular file" in out.stdout, out.stdout
    assert rules.is_dir() and not any(rules.iterdir())
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / ".claude").write_text("not a directory\n", encoding="utf-8")
    out = _bash(script, blocked)
    assert out.returncode == 1 and "NOT written" in out.stdout, (out.stdout, out.stderr)
    assert (blocked / ".claude").read_text(encoding="utf-8") == "not a directory\n"
    missing = _bash(script.replace('--root "$ROOT"', f'--root "{(tmp_path / "no-such-repo").as_posix()}"'), root)
    assert missing.returncode == 1 and "is not a directory" in missing.stdout
    assert not (tmp_path / "no-such-repo").exists()


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
def test_a_junction_at_either_folder_is_refused_and_nothing_is_written_through_it(tmp_path: Path, capsys) -> None:
    try:
        import _winapi
        create = _winapi.CreateJunction
    except (ImportError, AttributeError):
        pytest.skip("directory junctions exist only on Windows")
    render = _load_render(_plugin(tmp_path / "plugin"))
    outside = tmp_path / "outside"
    outside.mkdir()
    for name, folder in ((".claude", Path(".claude")), (".claude/rules", Path(".claude") / "rules")):
        root = tmp_path / f"repo-{len(folder.parts)}"
        root.mkdir()
        (root / folder).parent.mkdir(parents=True, exist_ok=True)
        create(str(outside), str(root / folder))
        assert render.main(["--root", str(root)]) == 1
        out = capsys.readouterr().out
        reason = f"NOT written, {name} resolves elsewhere (a link or junction); left as it is"
        assert out == _said(reason, reason) + "\n"
        assert list(outside.iterdir()) == [], "a folder or file was made through the junction"


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
@pytest.mark.skipif(os.name == "nt", reason="a symlink needs a privilege on Windows")
def test_a_symlink_at_the_file_or_either_folder_is_refused_and_its_target_left_alone(tmp_path: Path) -> None:
    """One rule, shared with save-permissions' merge script: a link at `.claude/`, at
    `.claude/rules/` or at the file is refused, even one that points inside the repo."""
    root, plugin, _good = _rendered(tmp_path)
    script = _block().replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix())
    shared = tmp_path / "shared-rules.md"
    shared.write_bytes(b"a file some other tool owns\n")
    (root / _RULES).unlink()
    (root / _RULES).symlink_to(shared)
    out = _bash(script, root)
    assert out.returncode == 1 and "symbolic link" in out.stdout, out.stdout
    assert (root / _RULES).is_symlink() and shared.read_bytes() == b"a file some other tool owns\n"
    linked = tmp_path / "linked-repo"
    linked.mkdir()
    outside = tmp_path / "outside-claude"
    outside.mkdir()
    (linked / ".claude").symlink_to(outside, target_is_directory=True)
    out = _bash(script, linked)
    assert out.returncode == 1 and ".claude is a symbolic link" in out.stdout, out.stdout
    assert not any(outside.iterdir()), "a folder or file was made through the link"
    inside = tmp_path / "inside-repo"
    (inside / "shared-rules").mkdir(parents=True)
    (inside / ".claude").mkdir()
    (inside / ".claude" / "rules").symlink_to(inside / "shared-rules", target_is_directory=True)
    out = _bash(script, inside)
    assert out.returncode == 1 and ".claude/rules is a symbolic link" in out.stdout, out.stdout
    assert not any((inside / "shared-rules").iterdir())


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
def test_an_unreadable_file_or_permission_bits_is_a_not_written_refusal_not_a_traceback(
        tmp_path: Path, monkeypatch, capsys) -> None:
    root, plugin, good = _rendered(tmp_path)
    (root / _RULES).write_bytes(b"a stale copy\n")
    render = _load_render(plugin)
    real_stat, real_read = render.Path.stat, render.Path.read_bytes

    def failing_read(self):
        if self.name == "cla-economy.md":
            raise PermissionError("simulated read failure")
        return real_read(self)

    def failing_stat(self, *args, **kwargs):
        if self.name == "cla-economy.md" and not kwargs and not args:
            raise PermissionError("simulated stat failure")
        return real_stat(self, *args, **kwargs)

    said = {"read_bytes": "cannot read the existing file", "stat": "cannot read the permission bits"}
    for name, patch in (("read_bytes", failing_read), ("stat", failing_stat)):
        with monkeypatch.context() as m:
            m.setattr(render.Path, name, patch)
            assert render.main(["--root", str(root)]) == 1, name
        out = capsys.readouterr().out
        assert out.startswith(".claude/rules/cla-economy.md: NOT written") and "simulated" in out, (name, out)
        assert said[name] in out, (name, out)
        assert (root / _RULES).read_bytes() == b"a stale copy\n"
        assert sorted(p.name for p in (root / _RULES.parent).iterdir()) == ["cla-economy.md"]


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
@_needs_tools
@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_a_replaced_file_keeps_its_permission_bits(tmp_path: Path) -> None:
    root, plugin, good = _rendered(tmp_path)
    (root / _RULES).write_bytes(b"a stale copy\n")
    (root / _RULES).chmod(0o640)
    assert _run(root, plugin).splitlines()[0] == ".claude/rules/cla-economy.md: replaced"
    assert (root / _RULES).read_bytes() == good
    assert (root / _RULES).stat().st_mode & 0o777 == 0o640


def _repo_with_old_files(tmp_path: Path) -> tuple[Path, Path, str]:
    """A repo whose two files are both stale, its plugin copy and the block that runs the script."""
    root, plugin, _good = _rendered(tmp_path)
    (root / _RULES).write_bytes(b"the old long file\n")
    (root / _ORCHESTRATION).write_bytes(b"an old second file\n")
    return root, plugin, _block().replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix())


# requirement: cla-setup / Setup writes both rules files or says which it could not
@_needs_tools
def test_two_stale_files_are_both_replaced_then_both_unchanged(tmp_path: Path) -> None:
    root, plugin, _script = _repo_with_old_files(tmp_path)
    lines = _run(root, plugin).splitlines()
    assert [line for line in lines if not line.startswith("any local edits")] == [
        ".claude/rules/cla-economy.md: replaced", ".claude/cla-orchestration.md: replaced"]
    assert "any local edits to .claude/cla-orchestration.md were overwritten" in lines[3]
    assert _run(root, plugin) == _said("unchanged", "unchanged")


# requirement: cla-setup / Setup writes both rules files or says which it could not
@_needs_tools
@pytest.mark.skipif(os.name == "nt", reason="a symlink needs a privilege on Windows")
def test_a_symlink_at_the_second_file_is_refused_and_neither_file_is_written(tmp_path: Path) -> None:
    root, _plugin_copy, script = _repo_with_old_files(tmp_path)
    shared = tmp_path / "shared.md"
    shared.write_bytes(b"a file some other tool owns\n")
    (root / _ORCHESTRATION).unlink()
    (root / _ORCHESTRATION).symlink_to(shared)
    out = _bash(script, root)
    assert out.returncode == 1, out.stdout
    assert out.stdout.strip() == _said(
        "NOT written, left as it was because .claude/cla-orchestration.md cannot be written",
        "NOT written, .claude/cla-orchestration.md is a symbolic link; left as it is")
    assert (root / _ORCHESTRATION).is_symlink() and shared.read_bytes() == b"a file some other tool owns\n"
    assert (root / _RULES).read_bytes() == b"the old long file\n", "the short file now points at a refused one"


# requirement: cla-setup / Setup writes both rules files or says which it could not
@_needs_tools
def test_a_folder_at_either_file_refuses_both_and_names_the_one_at_fault(tmp_path: Path) -> None:
    root, _plugin_copy, script = _repo_with_old_files(tmp_path)
    for rel, other in ((_ORCHESTRATION, _RULES), (_RULES, _ORCHESTRATION)):
        kept, before = (root / other).read_bytes(), (root / rel).read_bytes()
        (root / rel).unlink()
        (root / rel).mkdir()
        out = _bash(script, root)
        assert out.returncode == 1 and f"{rel.as_posix()} is not a regular file" in out.stdout, out.stdout
        assert f"{other.as_posix()}: NOT written, left as it was because {rel.as_posix()} cannot" in out.stdout
        assert (root / other).read_bytes() == kept
        (root / rel).rmdir()
        (root / rel).write_bytes(before)


# requirement: cla-setup / Setup writes both rules files or says which it could not
@_needs_tools
@pytest.mark.parametrize("failing", ["cla-orchestration.md", "cla-economy.md"])
def test_a_write_that_fails_midway_names_the_file_and_never_leaves_a_dangling_pointer(
        tmp_path: Path, monkeypatch, capsys, failing: str) -> None:
    root, plugin, _script = _repo_with_old_files(tmp_path)
    render = _load_render(plugin)
    real = os.replace

    def refuse(src, dst):
        if Path(dst).name == failing:
            raise OSError("simulated replace failure")
        real(src, dst)

    monkeypatch.setattr(render.os, "replace", refuse)
    assert render.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert (root / _RULES).read_bytes() == b"the old long file\n"
    assert ".claude/rules/cla-economy.md: NOT written, " in out
    if failing == "cla-orchestration.md":
        assert ".claude/cla-orchestration.md: NOT written, cannot move the new text into place (simulated" in out
        assert (root / _ORCHESTRATION).read_bytes() == b"an old second file\n"
    else:
        assert ".claude/cla-orchestration.md: replaced" in out
    assert sorted(p.name for p in (root / ".claude").iterdir()) == ["cla-orchestration.md", "rules"]


# requirement: cla-setup / Setup writes both rules files or says which it could not
@_needs_tools
@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_a_replaced_second_file_keeps_its_permission_bits(tmp_path: Path) -> None:
    root, plugin, _script = _repo_with_old_files(tmp_path)
    (root / _ORCHESTRATION).chmod(0o640)
    _run(root, plugin)
    assert (root / _ORCHESTRATION).stat().st_mode & 0o777 == 0o640
