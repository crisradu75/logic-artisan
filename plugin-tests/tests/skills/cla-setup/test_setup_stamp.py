"""cla-setup item 7b and the staleness warning: `setup_stamp.py` writes and checks
`cla.io/setup-stamp.json`, and the chains' Bootstrap and spec-to-pr warn from its `check`.

The script reads the running version from `.claude-plugin/plugin.json` three folders above its own
`scripts/` folder, so each test runs a copy of it, with `render_economy_rules.py` and the four
rules sources, inside a scratch plugin tree whose manifest the test sets. Every test writes only
under `tmp_path`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[4]
_PLUGIN = _REPO / ".claude" / "plugins" / "cla"
_SCRIPTS = _PLUGIN / "skills" / "cla-setup" / "scripts"
_REFS = _PLUGIN / "skills" / "_shared" / "references"
_SOURCES = ("economy-rules-file.md", "orchestration-rules-file.md", "orchestration-economy.md", "model-routing.md")
_STAMP = Path("cla.io") / "setup-stamp.json"
_RULES = Path(".claude") / "rules" / "cla-economy.md"
_ORCHESTRATION = Path(".claude") / "cla-orchestration.md"
_CHAIN_MERGE = _REFS / "chain-merge.md"
_SPEC_TO_PR = _PLUGIN / "skills" / "spec-to-pr" / "SKILL.md"
_CLA_SETUP = _PLUGIN / "skills" / "cla-setup" / "SKILL.md"
_BLOCKS = _PLUGIN / "skills" / "cla-setup" / "references" / "economy-rules-block.md"


def _plugin(dest: Path, version: object = "2.7.0", manifest: str | None = None) -> Path:
    scripts = dest / "skills" / "cla-setup" / "scripts"
    scripts.mkdir(parents=True)
    for name in ("setup_stamp.py", "render_economy_rules.py"):
        shutil.copyfile(_SCRIPTS / name, scripts / name)
    refs = dest / "skills" / "_shared" / "references"
    refs.mkdir(parents=True)
    for name in _SOURCES:
        shutil.copyfile(_REFS / name, refs / name)
    (dest / ".claude-plugin").mkdir()
    text = manifest if manifest is not None else json.dumps({"name": "cla", "version": version})
    (dest / ".claude-plugin" / "plugin.json").write_text(text, encoding="utf-8")
    return dest


def _run(plugin: Path, command: str, root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(plugin / "skills" / "cla-setup" / "scripts" / "setup_stamp.py"),
         command, "--root", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )


def _render_rules(plugin: Path, root: Path) -> None:
    out = subprocess.run(
        [sys.executable, "-I", str(plugin / "skills" / "cla-setup" / "scripts" / "render_economy_rules.py"),
         "--root", str(root)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert out.returncode == 0, out.stdout + out.stderr


def _repo(tmp_path: Path, plugin: Path, rules: bool = True) -> Path:
    root = tmp_path / "repo"
    (root / "cla.io").mkdir(parents=True)
    if rules:
        _render_rules(plugin, root)
    return root


def _stamp_bytes(version: str) -> bytes:
    return ('{\n  "written_by": "/cla:cla-setup",\n  "plugin_version": "' + version + '"\n}\n').encode()


def _set_stamp(root: Path, data: bytes) -> None:
    (root / _STAMP).write_bytes(data)


def _symlink(link: Path, target: Path, is_dir: bool) -> None:
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"cannot create a symbolic link here: {exc}")


# ---------------------------------------------------------------- write


# requirement: cla-setup / Setup records the plugin version it ran from
def test_write_creates_then_leaves_the_stamp_byte_identical(tmp_path: Path) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    first = _run(plugin, "write", root)
    assert (first.returncode, first.stdout.strip()) == (0, "cla.io/setup-stamp.json: created (plugin 2.7.0)")
    written = (root / _STAMP).read_bytes()
    assert written == _stamp_bytes("2.7.0") and b"\r" not in written
    again = _run(plugin, "write", root)
    assert (again.returncode, again.stdout.strip()) == (0, "cla.io/setup-stamp.json: unchanged (plugin 2.7.0)")
    assert (root / _STAMP).read_bytes() == written
    # A CRLF checkout of the same stamp is the same stamp, and is left as it is.
    _set_stamp(root, written.replace(b"\n", b"\r\n"))
    crlf = _run(plugin, "write", root)
    assert "unchanged" in crlf.stdout
    assert (root / _STAMP).read_bytes() == written.replace(b"\n", b"\r\n")


# requirement: cla-setup / Setup records the plugin version it ran from
@pytest.mark.parametrize(("old", "word", "named"), [
    (_stamp_bytes("2.6.9"), "refreshed", "it was stale: plugin 2.6.9; now plugin 2.7.0"),
    (_stamp_bytes("2.7"), "unchanged", None),  # 2.7 equals 2.7.0, but the bytes differ: see below
    (b"not json", "refreshed", "it was unreadable: it is not JSON"),
    (b'{"plugin_version": "two"}\n', "refreshed", "no dot-separated plugin_version"),
    (_stamp_bytes("2.10.0"), "replaced", "newer than the running plugin 2.7.0"),
    (_stamp_bytes("2.7.0").replace(b"/cla:cla-setup", b"me"), "replaced", "the file had been edited"),
])
def test_write_reports_what_it_found_and_records_the_running_version(tmp_path: Path, old, word, named) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    _set_stamp(root, old)
    out = _run(plugin, "write", root)
    assert out.returncode == 0, out.stdout
    line = out.stdout.strip()
    if old == _stamp_bytes("2.7"):
        # The same version spelled shorter is not the fixed bytes, so it is rewritten as an edit.
        assert line == "cla.io/setup-stamp.json: replaced (plugin 2.7.0; the file had been edited)"
    else:
        assert line.startswith(f"cla.io/setup-stamp.json: {word} ") and named in line, line
    assert (root / _STAMP).read_bytes() == _stamp_bytes("2.7.0")


# requirement: cla-setup / Setup records the plugin version it ran from
@pytest.mark.parametrize("case", ["no rules file", "stale rules file", "no manifest", "bad json manifest",
                                  "pre-release version", "numeric version"])
def test_write_writes_nothing_when_it_cannot_vouch_for_the_copies(tmp_path: Path, case: str) -> None:
    manifest = {"no manifest": None, "bad json manifest": "{oops", "pre-release version": None,
                "numeric version": None}.get(case)
    version = {"pre-release version": "2.8.0-rc.1", "numeric version": 2.8}.get(case, "2.7.0")
    plugin = _plugin(tmp_path / "plugin", version=version, manifest=manifest)
    if case == "no manifest":
        (plugin / ".claude-plugin" / "plugin.json").unlink()
    root = _repo(tmp_path, plugin, rules=False)
    # The manifest cases get a current rules file, so the manifest is the only cause.
    if case not in ("no rules file", "stale rules file"):
        good = _plugin(tmp_path / "good")
        _render_rules(good, root)
    if case == "stale rules file":
        (root / _RULES).parent.mkdir(parents=True)
        (root / _RULES).write_text("an older plugin's text\n", encoding="utf-8")
    _set_stamp(root, _stamp_bytes("2.6.0"))
    out = _run(plugin, "write", root)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.startswith("cla.io/setup-stamp.json: NOT written, "), out.stdout
    assert (root / _STAMP).read_bytes() == _stamp_bytes("2.6.0"), "an old stamp must stay old"
    assert sorted(p.name for p in (root / "cla.io").iterdir()) == ["setup-stamp.json"], "no temp file left"


# requirement: cla-setup / Setup records the plugin version it ran from
@pytest.mark.parametrize(("content", "said"), [
    (None, "is missing or is not a regular file"),
    (b"an older plugin's text\n", "is not the running plugin's text"),
], ids=["missing", "stale"])
@pytest.mark.parametrize("rel", [_RULES, _ORCHESTRATION], ids=["rules", "orchestration"])
def test_write_names_the_rules_file_that_is_missing_or_stale(tmp_path: Path, rel: Path, content, said) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    _set_stamp(root, _stamp_bytes("2.6.0"))
    if content is None:
        (root / rel).unlink()
    else:
        (root / rel).write_bytes(content)
    out = _run(plugin, "write", root)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.startswith(f"cla.io/setup-stamp.json: NOT written, {rel.as_posix()} {said}"), out.stdout
    assert (root / _STAMP).read_bytes() == _stamp_bytes("2.6.0"), "an old stamp must stay old"


# requirement: cla-setup / Setup records the plugin version it ran from
def test_write_refuses_a_symlinked_stamp_or_folder_and_writes_through_neither(tmp_path: Path) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_bytes(_stamp_bytes("1.0.0"))
    _symlink(root / _STAMP, elsewhere, is_dir=False)
    out = _run(plugin, "write", root)
    assert out.returncode == 1 and "is a symbolic link" in out.stdout, out.stdout
    assert elsewhere.read_bytes() == _stamp_bytes("1.0.0") and (root / _STAMP).is_symlink()

    outside = tmp_path / "outside"
    outside.mkdir()
    root2 = tmp_path / "repo2"
    root2.mkdir()
    _render_rules(plugin, root2)
    _symlink(root2 / "cla.io", outside, is_dir=True)
    out = _run(plugin, "write", root2)
    assert out.returncode == 1 and "cla.io/ is a symbolic link" in out.stdout, out.stdout
    assert list(outside.iterdir()) == []


# ---------------------------------------------------------------- check


# requirement: cla-setup / A run warns when the repo's setup is stale
@pytest.mark.parametrize(("running", "stamp", "code", "word"), [
    ("2.7.0", None, 1, "missing"),
    ("2.7.0", b"{", 1, "unreadable"),
    ("2.7.0", _stamp_bytes("2.6.0"), 1, "stale"),
    ("2.10.0", _stamp_bytes("2.9.0"), 1, "stale"),  # numeric, not a string compare
    ("2.7.0", _stamp_bytes("2.7.0"), 0, "current"),
    ("2.7.0", _stamp_bytes("2.7"), 0, "current"),
    ("2.9.0", _stamp_bytes("2.10.0"), 0, "ahead"),
])
def test_check_warns_on_missing_unreadable_or_older_and_only_then(tmp_path: Path, running, stamp, code, word) -> None:
    plugin = _plugin(tmp_path / "plugin", version=running)
    root = _repo(tmp_path, plugin)
    if stamp is not None:
        _set_stamp(root, stamp)
    before = sorted(p.name for p in root.rglob("*"))
    out = _run(plugin, "check", root)
    assert out.returncode == code, out.stdout + out.stderr
    line = out.stdout.strip()
    assert line.startswith(f"setup stamp {word}: "), line
    assert line.endswith("; run /cla:cla-setup") == (code == 1), line
    assert sorted(p.name for p in root.rglob("*")) == before, "check writes nothing"


# requirement: cla-setup / A run warns when the repo's setup is stale
@pytest.mark.parametrize("manifest", [None, "{oops", json.dumps({"version": "2.8.0-rc.1"}), json.dumps(["x"])])
def test_check_says_not_checked_and_never_current_when_the_manifest_is_unusable(tmp_path: Path, manifest) -> None:
    plugin = _plugin(tmp_path / "plugin", manifest=manifest if manifest is not None else "{}")
    if manifest is None:
        (plugin / ".claude-plugin" / "plugin.json").unlink()
    root = _repo(tmp_path, plugin, rules=False)
    _set_stamp(root, _stamp_bytes("2.7.0"))
    out = _run(plugin, "check", root)
    assert out.returncode == 2, out.stdout + out.stderr
    assert out.stdout.startswith("setup stamp not checked: ") and "current" not in out.stdout


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_a_crash_in_check_exits_2_not_checked_never_1(tmp_path: Path, monkeypatch, capsys) -> None:
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import setup_stamp
    finally:
        sys.path.remove(str(_SCRIPTS))

    def boom(*_a, **_k):
        raise PermissionError("denied")

    monkeypatch.setattr(setup_stamp, "check", boom)
    assert setup_stamp.main(["check", "--root", str(tmp_path)]) == 2
    assert capsys.readouterr().out.startswith("setup stamp not checked: unexpected PermissionError")


# requirement: cla-setup / Setup records the plugin version it ran from
def test_a_failed_replace_keeps_the_old_stamp_and_names_a_temp_file_it_could_not_remove(
        tmp_path: Path, monkeypatch) -> None:
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import setup_stamp
    finally:
        sys.path.remove(str(_SCRIPTS))
    target = tmp_path / "setup-stamp.json"
    target.write_bytes(_stamp_bytes("2.6.0"))

    def refuse(*_a, **_k):
        raise PermissionError("locked")

    monkeypatch.setattr(setup_stamp.os, "replace", refuse)
    monkeypatch.setattr(setup_stamp.os, "unlink", refuse)
    with pytest.raises(setup_stamp.Problem) as caught:
        setup_stamp._replace(target, _stamp_bytes("2.7.0"))
    assert "cannot move the new stamp into place (locked)" in str(caught.value)
    assert "could not be removed (locked)" in str(caught.value)
    assert target.read_bytes() == _stamp_bytes("2.6.0")


# requirement: cla-setup / Setup records the plugin version it ran from
def test_write_refuses_a_directory_at_the_stamp_or_a_junctioned_folder(tmp_path: Path) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    (root / _STAMP).mkdir()
    out = _run(plugin, "write", root)
    assert out.returncode == 1 and "not a regular file" in out.stdout, out.stdout
    assert (root / _STAMP).is_dir()
    try:
        import _winapi
        create = _winapi.CreateJunction
    except (ImportError, AttributeError):
        pytest.skip("directory junctions exist only on Windows")
    outside = tmp_path / "outside"
    outside.mkdir()
    root2 = tmp_path / "repo2"
    root2.mkdir()
    _render_rules(plugin, root2)
    create(str(outside), str(root2 / "cla.io"))
    out = _run(plugin, "write", root2)
    assert out.returncode == 1 and "resolves outside the repo" in out.stdout, out.stdout
    assert list(outside.iterdir()) == []


# requirement: cla-setup / A run warns when the repo's setup is stale
@pytest.mark.parametrize("gone", [".claude/cla-orchestration.md", ".claude/rules/cla-economy.md"])
@pytest.mark.parametrize("stamp", ["2.7.0", "2.8.0"])
def test_check_warns_when_a_rules_file_is_gone_though_the_stamp_is_current(tmp_path: Path, gone: str, stamp: str) -> None:
    """A clone of a repo whose ignore rules drop the second file, or a deleted copy: the short
    file then points at nothing, and a current stamp used to hide it."""
    plugin = _plugin(tmp_path / "plugin", version="2.7.0")
    root = _repo(tmp_path, plugin)
    _set_stamp(root, _stamp_bytes(stamp))
    assert _run(plugin, "check", root).returncode == 0
    (root / gone).unlink()
    out = _run(plugin, "check", root)
    line = out.stdout.strip()
    assert out.returncode == 1, line + out.stderr
    assert line.startswith(f"setup incomplete: {gone} missing or empty") and line.endswith("; run /cla:cla-setup"), line
    # An empty file or a folder at the path is no rules file either.
    (root / gone).write_bytes(b"")
    assert _run(plugin, "check", root).returncode == 1
    (root / gone).unlink()
    (root / gone).mkdir()
    assert _run(plugin, "check", root).returncode == 1
    (root / gone).rmdir()
    # The render script is not needed to notice it.
    (plugin / "skills" / "cla-setup" / "scripts" / "render_economy_rules.py").unlink()
    assert _run(plugin, "check", root).returncode == 1


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_a_missing_render_script_breaks_neither_check_nor_the_old_stamp(tmp_path: Path) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    _set_stamp(root, _stamp_bytes("2.6.0"))
    (plugin / "skills" / "cla-setup" / "scripts" / "render_economy_rules.py").unlink()
    checked = _run(plugin, "check", root)
    assert checked.returncode == 1 and checked.stdout.startswith("setup stamp stale: "), checked.stdout + checked.stderr
    written = _run(plugin, "write", root)
    assert written.returncode == 1 and "render_economy_rules.py cannot be loaded" in written.stdout, written.stdout
    assert (root / _STAMP).read_bytes() == _stamp_bytes("2.6.0")


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_check_reads_a_symlinked_stamp_as_unreadable(tmp_path: Path) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin, rules=False)
    target = tmp_path / "t.json"
    target.write_bytes(_stamp_bytes("2.7.0"))
    _symlink(root / _STAMP, target, is_dir=False)
    out = _run(plugin, "check", root)
    # write refuses a link, so the line names the link to remove before the rerun.
    assert out.returncode == 1 and out.stdout.strip() == (
        "setup stamp unreadable: cla.io/setup-stamp.json: it is a symbolic link; remove the link at "
        "cla.io/setup-stamp.json first, then run /cla:cla-setup"), out.stdout

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "setup-stamp.json").write_bytes(_stamp_bytes("2.7.0"))
    root2 = tmp_path / "repo2"
    root2.mkdir()
    _symlink(root2 / "cla.io", outside, is_dir=True)
    out = _run(plugin, "check", root2)
    assert out.returncode == 1 and out.stdout.strip() == (
        "setup stamp unreadable: cla.io/setup-stamp.json: cla.io/ is a symbolic link; remove the link at "
        "cla.io/ first, then run /cla:cla-setup"), out.stdout


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_check_reads_a_stamp_behind_a_junctioned_folder_as_unreadable(tmp_path: Path) -> None:
    try:
        import _winapi
        create = _winapi.CreateJunction
    except (ImportError, AttributeError):
        pytest.skip("directory junctions exist only on Windows")
    plugin = _plugin(tmp_path / "plugin")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "setup-stamp.json").write_bytes(_stamp_bytes("2.7.0"))  # current, were it read
    root = tmp_path / "repo"
    root.mkdir()
    create(str(outside), str(root / "cla.io"))
    out = _run(plugin, "check", root)
    assert out.returncode == 1, out.stdout + out.stderr
    assert out.stdout.strip() == ("setup stamp unreadable: cla.io/setup-stamp.json: cla.io/ resolves outside "
                                  "the repo (a link or junction); remove the link at cla.io/ first, then "
                                  "run /cla:cla-setup"), out.stdout
    assert sorted(p.name for p in outside.iterdir()) == ["setup-stamp.json"], "check writes nothing"


def _import_stamp():
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import setup_stamp
    finally:
        sys.path.remove(str(_SCRIPTS))
    return setup_stamp


# requirement: cla-setup / Setup records the plugin version it ran from
@pytest.mark.parametrize("sibling", [
    "LABEL = 'x'\n",  # loads, but has no RULES and no render
    "LABEL = 'x'\nRULES = 'r'\nclass NotWritten(Exception): pass\n"
    "def render():\n    raise RuntimeError('render broke')\n",
], ids=["missing names", "render raises another error"])
def test_a_broken_render_script_is_a_not_written_line_not_a_traceback(tmp_path: Path, sibling: str) -> None:
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin)
    _set_stamp(root, _stamp_bytes("2.6.0"))
    (plugin / "skills" / "cla-setup" / "scripts" / "render_economy_rules.py").write_text(sibling, encoding="utf-8")
    out = _run(plugin, "write", root)
    assert out.returncode == 1 and "Traceback" not in out.stderr, out.stdout + out.stderr
    assert out.stdout.startswith("cla.io/setup-stamp.json: NOT written, the economy rules text cannot be rendered ("), out.stdout
    assert (root / _STAMP).read_bytes() == _stamp_bytes("2.6.0")


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_a_deeply_nested_stamp_is_unreadable_and_a_deep_manifest_is_not_checked(tmp_path: Path) -> None:
    deep = "[" * 100000 + "]" * 100000
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin, rules=False)
    _set_stamp(root, deep.encode())
    out = _run(plugin, "check", root)
    assert (out.returncode, out.stdout.strip()) == (
        1, "setup stamp unreadable: cla.io/setup-stamp.json: it is not JSON; run /cla:cla-setup"), out.stderr
    deep_manifest = _plugin(tmp_path / "deep", manifest=deep)
    out = _run(deep_manifest, "check", root)
    assert out.returncode == 2 and out.stdout.startswith("setup stamp not checked: the plugin manifest "), out.stdout
    assert "cannot be read" in out.stdout


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_a_stamp_that_cannot_be_looked_at_is_unreadable_with_the_reason_not_missing(
        tmp_path: Path, monkeypatch) -> None:
    setup_stamp = _import_stamp()
    plugin = _plugin(tmp_path / "plugin")
    root = _repo(tmp_path, plugin, rules=False)
    _set_stamp(root, _stamp_bytes("2.7.0"))
    real_stat, real_lstat = os.stat, os.lstat

    def deny(real):
        def call(path, *a, **k):
            if os.fspath(path).endswith("setup-stamp.json"):
                raise PermissionError(13, "denied")
            return real(path, *a, **k)
        return call

    monkeypatch.setattr(setup_stamp.os, "stat", deny(real_stat))
    monkeypatch.setattr(setup_stamp.os, "lstat", deny(real_lstat))
    code, line = setup_stamp.check(root, plugin / ".claude-plugin" / "plugin.json")
    assert (code, line) == (1, "setup stamp unreadable: cla.io/setup-stamp.json: [Errno 13] denied; run /cla:cla-setup")


# requirement: cla-setup / Setup records the plugin version it ran from
def test_an_unexpected_os_error_in_write_names_its_type(tmp_path: Path, monkeypatch, capsys) -> None:
    setup_stamp = _import_stamp()

    def boom(*_a, **_k):
        raise PermissionError("locked")

    monkeypatch.setattr(setup_stamp, "write", boom)
    assert setup_stamp.main(["write", "--root", str(tmp_path)]) == 1
    assert capsys.readouterr().out == "cla.io/setup-stamp.json: NOT written, PermissionError: locked\n"


# requirement: cla-setup / Setup records the plugin version it ran from
def test_a_non_os_error_during_replace_names_a_temp_file_it_could_not_remove(
        tmp_path: Path, monkeypatch, capsys) -> None:
    setup_stamp = _import_stamp()
    target = tmp_path / "setup-stamp.json"
    target.write_bytes(_stamp_bytes("2.6.0"))

    def interrupted(*_a, **_k):
        raise KeyboardInterrupt

    def refuse(*_a, **_k):
        raise PermissionError("locked")

    monkeypatch.setattr(setup_stamp.os, "replace", interrupted)
    monkeypatch.setattr(setup_stamp.os, "unlink", refuse)
    with pytest.raises(KeyboardInterrupt):
        setup_stamp._replace(target, _stamp_bytes("2.7.0"))
    err = capsys.readouterr().err
    assert err.startswith("cla.io/setup-stamp.json: the temporary file ") and "could not be removed (locked)" in err, err
    assert target.read_bytes() == _stamp_bytes("2.6.0")


# ---------------------------------------------------------------- the prose that runs it


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


# requirement: cla-setup / A run warns when the repo's setup is stale
@pytest.mark.parametrize("path", [_CHAIN_MERGE, _SPEC_TO_PR], ids=["chain Bootstrap", "spec-to-pr"])
def test_each_start_step_runs_check_warns_and_goes_on(path: Path) -> None:
    text = _flat(path)
    assert 'skills/cla-setup/scripts/setup_stamp.py" check --root "$(git rev-parse --show-toplevel)"' in text
    assert "run /cla:cla-setup" in text
    # Exit 2 prints the script's own line; any other exit is never read as a verdict.
    assert "Exit 2 → print" in text and "which starts `setup stamp not checked:`" in text
    assert "`setup stamp not checked: <the last stderr line>`. Never say it is current, because" in text
    assert "the run goes on" in text
    # The no-output case comes first, so a crash's exit 1 with only a traceback is not read as a
    # stale warning.
    assert text.index("no stdout line") < text.index("Exit 1 → print"), "the no-output case must come first"


# requirement: cla-setup / A run warns when the repo's setup is stale
def test_the_chain_bootstrap_checks_once_and_spec_to_pr_reports_it() -> None:
    bootstrap = _flat(_CHAIN_MERGE).split("## Bootstrap (once, before the chain starts)", 1)[1].split("\n## ", 1)[0]
    assert "**Setup stamp, warn only.** Once per run" in bootstrap
    assert "(the permissions comparison only;" in bootstrap
    spec_to_pr = _flat(_SPEC_TO_PR)
    assert "carry it to the Handoff Issues section" in spec_to_pr
    assert "`--check-permissions` runs only the permissions comparison and exits." in spec_to_pr


# requirement: cla-setup / Setting up a repo's cla.io tree and economy rules file
def test_the_contract_names_the_stamp_as_an_unasked_write_after_the_rules_file() -> None:
    skill = _flat(_CLA_SETUP)
    assert "item 7a's rules files and item 7b's setup stamp, which the plugin owns whole" in skill
    assert "carry on with item 7b" in skill and "### 7b. The setup stamp" in skill
    blocks = _BLOCKS.read_text(encoding="utf-8")
    assert blocks.index("render_economy_rules.py") < blocks.index('setup_stamp.py" write --root "$ROOT"')


# requirement: cla-setup / Setup records the plugin version it ran from
def test_the_setup_guard_does_not_protect_the_stamp() -> None:
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import setup_guard
    finally:
        sys.path.remove(str(_SCRIPTS))
    with pytest.raises(ValueError):
        setup_guard.kind_of(_STAMP.as_posix())
