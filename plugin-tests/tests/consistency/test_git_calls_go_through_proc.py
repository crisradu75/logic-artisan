"""Every shipped script (hooks aside) starts git and gh through `_proc.run`, with a timeout.

`_proc.py` is where the bound, the decoding and the required directory live. A
script that starts git itself again can drop any of them, and the first sign
would be a skill waiting on a hung git with no answer. So this reads every
shipped `.py` outside `hooks/` and fails on a process spawn anywhere but
`_proc.py`, except in the few files named below, which spawn something that is
not git or gh. It also fails on a `_proc.run` call that names no `timeout=`:
the helper refuses one at run time, but only on the path that reaches it.

The behaviour half, that a timeout reports as could-not-run in each script that
gained a bound, is in the scripts' own test files, each carrying the same
requirement marker.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
_PLUGIN = _REPO / ".claude" / "plugins" / "cla"
_PROC = _PLUGIN / "skills" / "_shared" / "scripts" / "_proc.py"

_SPAWNERS = {"run", "Popen", "call", "check_call", "check_output"}

# Files that spawn something other than git or gh, and what. Each spawn in them is
# still checked: its program may not be a literal "git" or "gh".
_NOT_GIT = {
    "skills/_shared/scripts/check_spec_proof.py": "openspec validate",
    "skills/spec-to-pr/scripts/probe_state.py": "openspec status",
    "skills/annotate/scripts/annotate_server.py": "the browser window",
}


def _shipped() -> list[Path]:
    return sorted(
        p for p in _PLUGIN.rglob("*.py")
        if "hooks" not in p.relative_to(_PLUGIN).parts and "__pycache__" not in p.parts
    )


def _is_os_spawn(attr: str) -> bool:
    return attr in {"system", "popen", "startfile"} or attr.startswith(("exec", "spawn", "posix_spawn"))


def _spawns(tree: ast.AST) -> list[ast.Call]:
    """Every process start: `subprocess.X` under any alias, a bare `X` imported from subprocess,
    and `os.system`, `os.popen` and the `os.exec*` / `os.spawn*` family."""
    modules, bare = {"subprocess", "_sp", "sp"}, set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            modules |= {a.asname or a.name for a in n.names if a.name == "subprocess"}
        elif isinstance(n, ast.ImportFrom) and n.module == "subprocess":
            bare |= {a.asname or a.name for a in n.names if a.name in _SPAWNERS}
    found = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Name) and f.id in bare:
            found.append(n)
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and (
                (f.value.id in modules and f.attr in _SPAWNERS) or (f.value.id == "os" and _is_os_spawn(f.attr))):
            found.append(n)
    return found


def _names_git(call: ast.Call) -> bool:
    """True when the spawn's program is a literal "git" or "gh", as a list's first item or a command string's first word."""
    if not call.args:
        return False
    first = call.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return first.value.split()[:1] in (["git"], ["gh"])
    if not isinstance(first, (ast.List, ast.Tuple)) or not first.elts:
        return False
    head = first.elts[0]
    return isinstance(head, ast.Constant) and head.value in {"git", "gh"}


# requirement: plugin-distribution / A shipped script never waits on git or gh without limit
def test_only_proc_spawns_git_or_gh_and_every_call_names_a_timeout():
    stray, untimed, scanned = [], [], 0
    for path in _shipped():
        rel = path.relative_to(_PLUGIN).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        scanned += 1
        if path != _PROC:
            for call in _spawns(tree):
                if rel not in _NOT_GIT or _names_git(call):
                    stray.append(f"{rel}:{call.lineno}")
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "run" and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "_proc"
                    and "timeout" not in {k.arg for k in node.keywords}):
                untimed.append(f"{rel}:{node.lineno}")
    assert scanned > 20, f"scanned only {scanned} files"
    assert not stray, "start git or gh through _proc.run, not subprocess:\n  " + "\n  ".join(stray)
    assert not untimed, "a _proc.run call names no timeout=:\n  " + "\n  ".join(untimed)


def _which_uses(tree: ast.AST) -> list[int]:
    """Lines that reach `shutil.which`: as an attribute, under any alias of shutil, or imported bare."""
    modules = {"shutil"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            modules |= {a.asname or a.name for a in n.names if a.name == "shutil"}
    lines = []
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "shutil" and any(a.name == "which" for a in n.names):
            lines.append(n.lineno)
        elif (isinstance(n, ast.Attribute) and n.attr == "which"
                and isinstance(n.value, ast.Name) and n.value.id in modules):
            lines.append(n.lineno)
    return lines


def test_no_shipped_file_looks_a_program_up_with_shutil_which():
    """On Windows before Python 3.12 `shutil.which` returns a copy in the working directory first,
    so a `.cmd` committed at a repo's root would be started. The hooks included: they use
    `_dispatch_lib.find_program`, the scripts `_proc.find_program`, both reading PATH only."""
    found, scanned = [], []
    for path in sorted(p for p in _PLUGIN.rglob("*.py") if "__pycache__" not in p.parts):
        rel = path.relative_to(_PLUGIN).as_posix()
        scanned.append(rel)
        found += [f"{rel}:{line}" for line in _which_uses(ast.parse(path.read_text(encoding="utf-8")))]
    assert len(scanned) > 40 and any(rel.startswith("hooks/") for rel in scanned), "the scan missed the hooks"
    assert not found, "use find_program, not shutil.which:\n  " + "\n  ".join(found)


@pytest.mark.parametrize("source, expected", [
    ("import shutil\nshutil.which('gh')", [2]),
    ("import shutil as sh\nsh.which('gh')", [2]),
    ("from shutil import which\nwhich('gh')", [1]),
    ("from shutil import copy\ncopy('a', 'b')", []),
])
def test_the_which_scan_finds_each_form(source, expected):
    assert _which_uses(ast.parse(source)) == expected


def test_each_named_exception_still_spawns_something():
    """A stale entry would let a later git spawn in that file pass as 'not git'."""
    for rel, what in _NOT_GIT.items():
        tree = ast.parse((_PLUGIN / rel).read_text(encoding="utf-8"))
        assert _spawns(tree), f"{rel} no longer spawns {what}; drop it from _NOT_GIT"


@pytest.mark.parametrize("source, expected", [
    ("subprocess.run(['git', 'status'], cwd=r, timeout=5)", True),
    ("subprocess.run(['gh', 'pr', 'view'])", True),
    ("subprocess.run([exe, 'validate'])", False),
    ("from subprocess import run\nrun(['git', 'status'])", True),
    ("from subprocess import check_output as co\nco(['gh', 'api'])", True),
    ("import subprocess as proc\nproc.Popen(['git', 'fetch'])", True),
    ("os.system('git push')", True),
    ("os.popen('gh pr view')", True),
    ("os.execvp('git', ['git', 'status'])", True),
    ("os.system('openspec validate')", False),
])
def test_the_scan_tells_a_git_spawn_from_another(source, expected):
    (call,) = _spawns(ast.parse(source))
    assert _names_git(call) is expected


# requirement: change-workflow / A resume that cannot find the repository reports nothing about the change
def test_the_resume_probe_outside_a_repository_stops_with_gits_reason(tmp_path):
    probe = _PLUGIN / "skills" / "spec-to-pr" / "scripts" / "probe_state.py"
    outside = tmp_path / "not-a-repo"
    outside.mkdir()
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp_path)}
    r = subprocess.run(
        [sys.executable, str(probe), "some-change"], cwd=outside, env=env,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 2, (r.returncode, r.stdout, r.stderr)
    assert r.stdout == "", "no phase state may be printed"
    assert "git could not find the repository root" in r.stderr and str(outside) in r.stderr


def _load(rel: str, name: str):
    import importlib.util

    spec = importlib.util.spec_from_file_location(name, _PLUGIN / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def git_hangs(monkeypatch):
    """Every git or gh start times out; anything else runs for real."""
    real = subprocess.run
    hung: list[list[str]] = []

    def fake(argv, *a, **kw):
        if Path(str(argv[0])).stem.lower() in {"git", "gh"}:
            hung.append(list(argv))
            raise subprocess.TimeoutExpired(argv, kw.get("timeout"))
        return real(argv, *a, **kw)

    monkeypatch.setattr(subprocess, "run", fake)
    return hung


# requirement: plugin-distribution / A shipped script never waits on git or gh without limit
@pytest.mark.parametrize("rel, argv, needle", [
    ("skills/_shared/scripts/ship_check.py", ["trailers"], "UNCHECKED git: 'git rev-parse --git-dir' did not finish in 60s"),
    ("skills/cla-setup/scripts/setup_guard.py", ["snapshot", "--out", "{tmp}/snap.json"],
     "UNCHECKED git: 'git rev-parse --show-toplevel' did not finish in 60s"),
    ("skills/_shared/scripts/check_spec_proof.py", [], "did not finish in 120s"),
])
def test_a_hung_git_reports_could_not_run(git_hangs, tmp_path, capsys, rel, argv, needle):
    """These calls had no bound before; a hang there now ends as exit 2, never a pass."""
    module = _load(rel, f"_hang_{Path(rel).stem}")
    spec = tmp_path / "openspec" / "specs" / "demo" / "spec.md"  # the spec checker refuses an empty tree first
    spec.parent.mkdir(parents=True)
    spec.write_text("# demo\n\n## Purpose\n\nDemo.\n\n## Requirements\n\n### Requirement: One\n\nIt SHALL work.\n\n"
                    "#### Scenario: Works\n\n- **WHEN** run\n- **THEN** works\n", encoding="utf-8")
    argv = [a.replace("{tmp}", str(tmp_path)) for a in argv] + ["--root", str(tmp_path)]
    code = module.main(argv)
    out = capsys.readouterr()
    assert code == 2, (out.out, out.err)
    assert needle in out.out + out.err
    assert git_hangs, "the fake never saw git, so nothing was tested"
    assert not (tmp_path / "snap.json").exists(), "nothing is written on a check that could not run"


# requirement: plugin-distribution / A shipped script never waits on git or gh without limit
def test_a_hung_git_is_fail_closed_in_git_state(git_hangs, tmp_path):
    """git_state's caller halts on any non-zero exit; a hang is the `None` that leads to exit 1,
    and the reason it carries names the timeout rather than reading as "no branch"."""
    module = _load("skills/_shared/scripts/git_state.py", "_hang_git_state")
    branch, why = module._current_branch(tmp_path)
    assert branch is None
    assert why == f"git rev-parse --abbrev-ref HEAD did not finish in {module.GIT_TIMEOUT}s"
    assert git_hangs
