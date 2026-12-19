"""The save-permissions skill states and performs what the permission-saving spec requires.

Spec: openspec/specs/permission-saving. The skill's step 4 is one command that runs the bundled
`merge_permissions.py`; these tests run that script on temporary settings files, and run the
command exactly as the skill writes it, so what the agent would run is what is tested.
"""

from __future__ import annotations

import json
import os
import re
import runpy
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_SKILL_DIR = Path(__file__).resolve().parents[4] / ".claude" / "plugins" / "cla" / "skills" / "save-permissions"
_SKILL = _SKILL_DIR / "SKILL.md"
_SCRIPT = _SKILL_DIR / "scripts" / "merge_permissions.py"
_PLUGIN = _SKILL_DIR.parents[1]
_SETTINGS = Path(".claude") / "settings.local.json"


def _flat() -> str:
    return " ".join(_SKILL.read_text(encoding="utf-8").split())


def _run(cwd: Path, entries: list[str], prelude: str = "", stdin: str | None = None,
         env: dict | None = None) -> subprocess.CompletedProcess:
    if prelude:
        code = prelude + f"import runpy, sys\nsys.argv = [{str(_SCRIPT)!r}, *{entries!r}]\nrunpy.run_path({str(_SCRIPT)!r}, run_name='__main__')\n"
        cmd = [sys.executable, "-c", code]
    else:
        cmd = [sys.executable, str(_SCRIPT), *entries]
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        input=stdin if stdin is not None else "", env=env,
    )


def _write_settings(cwd: Path, content: str | bytes) -> Path:
    path = cwd / _SETTINGS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return path


def _left(path: Path) -> list[str]:
    return sorted(p.name for p in path.parent.iterdir())


# requirement: permission-saving / Only new permissions are listed
def test_the_skill_lists_only_new_entries_and_stops_when_there_are_none():
    text = _flat()
    assert "list the NEW permissions (the ones not already in the file)" in text
    assert "pass ONLY the new entries from step 3" in text
    # The stop comes after the dead entries are listed, so with nothing new they are still shown.
    step3 = text[text.index("3. **Present the diff**"):text.index("4. **Merge and write")]
    stop = step3.index("If there are no new permissions and the user accepts no replacement, say so and stop")
    assert step3.index("list each dead entry from step 2") < stop, step3


# requirement: permission-saving / Only new permissions are listed
def test_no_entry_is_a_usage_error_and_writes_nothing(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    before = path.read_bytes()
    for entries, stdin in (([], ""), ([], "\n  \n"), ([""], None)):
        result = _run(tmp_path, entries, stdin=stdin)
        assert result.returncode == 2, (entries, stdin, result.stderr)
        assert "nothing written" in result.stderr
    assert path.read_bytes() == before


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_an_allowlist_is_created_and_other_settings_survive(tmp_path):
    path = _write_settings(tmp_path, json.dumps({"hooks": {"Stop": []}}))
    result = _run(tmp_path, ["WebSearch"])
    assert result.returncode == 0, result.stderr
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"hooks": {"Stop": []}, "permissions": {"allow": ["WebSearch"]}}


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_new_entries_join_the_existing_ones_and_no_temporary_file_is_left(tmp_path):
    path = _write_settings(tmp_path, json.dumps({"permissions": {"allow": ["Read", "Edit"], "deny": ["X"]}}))
    result = _run(tmp_path, ["Edit", "Skill(foo)"])
    assert result.returncode == 0, result.stderr
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["permissions"] == {"allow": ["Edit", "Read", "Skill(foo)"], "deny": ["X"]}
    assert _left(path) == ["settings.local.json"]
    assert result.stdout.strip() == "added 1 new permission(s); allowlist now has 3 entries"


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_the_merge_is_sorted_by_code_point_and_written_with_two_space_indent(tmp_path):
    path = _write_settings(tmp_path, json.dumps({"permissions": {"allow": ["b", "Ä", "b"]}}))
    assert _run(tmp_path, ["B", "a", "Bash(git log *)"]).returncode == 0
    assert path.read_bytes() == (json.dumps({"permissions": {"allow": ["B", "Bash(git log *)", "a", "b", "Ä"]}},
                                            indent=2) + "\n").encode("utf-8")


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_entries_can_come_one_per_line_on_stdin(tmp_path):
    path = _write_settings(tmp_path, "{}")
    result = _run(tmp_path, [], stdin="WebSearch\r\n\n  Bash(echo 'x' *)  \n")
    assert result.returncode == 0, result.stderr
    assert json.loads(path.read_text(encoding="utf-8")) == {"permissions": {"allow": ["Bash(echo 'x' *)", "WebSearch"]}}


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_a_byte_order_mark_is_accepted(tmp_path):
    path = _write_settings(tmp_path, b"\xef\xbb\xbf" + json.dumps({"permissions": {"allow": ["Edit"]}}).encode())
    assert _run(tmp_path, ["Read"]).returncode == 0
    assert json.loads(path.read_bytes()) == {"permissions": {"allow": ["Edit", "Read"]}}


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.parametrize(
    "content,reason",
    [
        (b'{"permissions": {"allow": [', "is not valid JSON"),
        (b'{"permissions": {"allow": ["\xff"]}}', "is not valid JSON"),
    ],
    ids=["truncated", "not-utf-8"],
)
def test_a_file_that_is_not_json_is_left_exactly_as_it_was(tmp_path, content, reason):
    path = _write_settings(tmp_path, content)
    result = _run(tmp_path, ["WebSearch"])
    assert result.returncode == 1
    assert "stopped, nothing written" in result.stderr and reason in result.stderr
    assert path.read_bytes() == content
    assert _left(path) == ["settings.local.json"]


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.parametrize(
    "content,reason",
    [
        ('{"permissions": {"allow": "Read"}, "hooks": {}}', "permissions.allow in"),
        ('{"permissions": {"allow": ["Read", 1]}}', "permissions.allow in"),
        ('{"permissions": ["Read"]}', "permissions in"),
        ('{"permissions": null}', "permissions in"),
        ('["Read"]', "does not hold a JSON object"),
    ],
)
def test_a_settings_file_of_the_wrong_shape_is_refused_and_left_exactly_as_it_was(tmp_path, content, reason):
    # Before the guard, an `allow` string went through set() and came back split into characters.
    path = _write_settings(tmp_path, content)
    before = path.read_bytes()
    result = _run(tmp_path, ["WebSearch"])
    assert result.returncode == 1
    assert "stopped, nothing written" in result.stderr and reason in result.stderr
    assert path.read_bytes() == before
    assert _left(path) == ["settings.local.json"]


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_arguments_are_trimmed_like_stdin_lines(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["A"]}}')
    result = _run(tmp_path, [" A", "B\t", " C "])
    assert result.returncode == 0, result.stderr
    assert json.loads(path.read_text(encoding="utf-8")) == {"permissions": {"allow": ["A", "B", "C"]}}
    assert result.stdout.strip() == "added 2 new permission(s); allowlist now has 3 entries"


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.parametrize("step", ["read", "stat", "mkdir"])
def test_a_failing_read_stat_or_mkdir_is_a_refusal_not_a_traceback(tmp_path, step):
    cwd = tmp_path / step
    if step == "mkdir":
        cwd.mkdir()
        path = None
        target, method = "'.claude'", "mkdir"
    else:
        path = _write_settings(cwd, '{"permissions": {"allow": ["Read"]}}')
        target, method = "'settings.local.json'", {"read": "read_bytes", "stat": "stat"}[step]
    prelude = (
        "import pathlib, sys\n"
        f"_real = pathlib.Path.{method}\n"
        "def _fail(self, *a, **k):\n"
        # `stat` fails only for the mode lookup: the link and existence checks before it call
        # `stat` too on some Python versions, and those must still pass.
        f"    if self.name == {target} and ({method!r} != 'stat' or sys._getframe(1).f_code.co_name == '_mode_for'):\n"
        "        raise PermissionError('simulated failure')\n"
        "    return _real(self, *a, **k)\n"
        f"pathlib.Path.{method} = _fail\n"
    )
    result = _run(cwd, ["WebSearch"], prelude=prelude)
    assert result.returncode == 1, result.stderr
    assert result.stderr.startswith("stopped, nothing written:") and "simulated failure" in result.stderr
    assert "Traceback" not in result.stderr
    said = {"read": "cannot read .claude", "stat": "cannot read the permission bits", "mkdir": "cannot create .claude"}[step]
    assert said in result.stderr, result.stderr
    if path is not None:
        assert path.read_bytes() == b'{"permissions": {"allow": ["Read"]}}'
        assert _left(path) == ["settings.local.json"]
    else:
        assert not (cwd / ".claude").exists()


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_a_failed_replace_leaves_the_original_and_no_temporary_file(tmp_path):
    path = _write_settings(tmp_path, json.dumps({"permissions": {"allow": ["Read"]}}))
    before = path.read_bytes()
    prelude = (
        "import os\n"
        "def _refuse(src, dst):\n"
        "    raise OSError('simulated replace failure')\n"
        "os.replace = _refuse\n"
    )
    result = _run(tmp_path, ["WebSearch"], prelude=prelude)
    assert result.returncode == 1
    assert "stopped, nothing written" in result.stderr and "simulated replace failure" in result.stderr
    assert path.read_bytes() == before
    assert _left(path) == ["settings.local.json"]


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_the_temporary_file_has_a_unique_name_and_spares_a_file_of_the_old_fixed_name(tmp_path):
    path = _write_settings(tmp_path, "{}")
    stale = path.with_name("settings.local.json.tmp")
    stale.write_bytes(b"someone else's file\n")
    assert _run(tmp_path, ["Read"]).returncode == 0
    assert stale.read_bytes() == b"someone else's file\n"
    assert _left(path) == ["settings.local.json", "settings.local.json.tmp"]


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_a_replaced_file_keeps_its_permission_bits(tmp_path):
    path = _write_settings(tmp_path, "{}")
    path.chmod(0o640)  # not 0o600, which mkstemp gives a temp file anyway
    assert _run(tmp_path, ["Read"]).returncode == 0
    assert stat.S_IMODE(path.stat().st_mode) == 0o640


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.skipif(os.name == "nt", reason="a symlink needs a privilege on Windows")
def test_a_symlinked_settings_file_is_refused_and_its_target_left_alone(tmp_path):
    target = tmp_path / "elsewhere.json"
    target.write_bytes(b"{}")
    (tmp_path / ".claude").mkdir()
    (tmp_path / _SETTINGS).symlink_to(target)
    result = _run(tmp_path, ["Read"])
    assert result.returncode == 1 and "symbolic link" in result.stderr
    assert (tmp_path / _SETTINGS).is_symlink() and target.read_bytes() == b"{}"


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.skipif(os.name == "nt", reason="a symlink needs a privilege on Windows")
def test_a_symlinked_claude_folder_is_refused_as_a_link(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    cwd = tmp_path / "project"
    cwd.mkdir()
    (cwd / ".claude").symlink_to(outside, target_is_directory=True)
    result = _run(cwd, ["Read"])
    assert result.returncode == 1
    assert result.stderr.strip() == "stopped, nothing written: .claude is a symbolic link"
    assert not any(outside.iterdir())


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_a_missing_settings_file_is_created_with_the_new_entries(tmp_path):
    for cwd in (tmp_path / "with-dir", tmp_path / "no-dir"):
        cwd.mkdir()
        if cwd.name == "with-dir":
            (cwd / ".claude").mkdir()
        result = _run(cwd, ["WebSearch", "Edit"])
        assert result.returncode == 0, result.stderr
        data = json.loads((cwd / _SETTINGS).read_text(encoding="utf-8"))
        assert data == {"permissions": {"allow": ["Edit", "WebSearch"]}}


def _command() -> str:
    text = _SKILL.read_text(encoding="utf-8").replace("\r\n", "\n")
    blocks = re.findall(r"   ```bash\n(.*?)\n   ```\n", text, re.S)
    assert len(blocks) == 1, f"step 4 should hold exactly one bash block, found {len(blocks)}"
    return blocks[0].strip()


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_the_skill_command_runs_as_written(tmp_path):
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is not installed")
    command = _command()
    assert command.startswith('python3 "${CLAUDE_PLUGIN_ROOT}/skills/save-permissions/scripts/merge_permissions.py" ')
    command = command.replace("${CLAUDE_PLUGIN_ROOT}", _PLUGIN.as_posix()).replace(
        "python3 ", f"'{Path(sys.executable).as_posix()}' ", 1)
    path = _write_settings(tmp_path, json.dumps({"permissions": {"allow": ["Read"]}}))
    result = subprocess.run([bash, "-c", command], cwd=tmp_path, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "permissions": {"allow": ["Read", "Skill(...)", "WebFetch(domain:...)"]}}


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_the_skill_carries_no_inline_merge_script():
    text = _SKILL.read_text(encoding="utf-8")
    assert "```powershell" not in text and "python3 -c" not in text and "json.loads" not in text


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_the_skill_writes_only_the_local_settings_file_with_the_script_not_the_write_tool():
    text = _flat()
    assert "skills/save-permissions/scripts/merge_permissions.py" in text
    assert "do not use the `Write` tool on `settings.local.json`, because re-emitting the whole allowlist" in text
    source = _SCRIPT.read_text(encoding="utf-8")
    assert 'SETTINGS = Path(".claude") / "settings.local.json"' in source
    assert "argparse" not in source, "the script must take no option that names another file"


# requirement: permission-saving / A wildcard permission needs the user's yes
def test_a_wildcard_entry_is_confirmed_and_never_retried_in_another_phrasing():
    text = _flat()
    assert "present it as a question and get explicit confirmation before writing it" in text
    assert "Do not self-classify a wildcard as \"narrow enough to skip asking\"" in text
    assert "ask the user rather than retrying the wildcard in another phrasing" in text
    assert "This applies only to exact, non-wildcard entries" in text


# requirement: permission-saving / A path rule uses the form that matches
def test_a_file_path_rule_is_saved_in_gitignore_form_and_no_dead_glob_rule_is_saved():
    text = _flat()
    assert "`Read(//abs/path/**)`" in text and "`Read(~/dir/**)`" in text
    assert "Read(path:/" not in text, "the path: form never matches a file"
    assert "Glob(path:" not in text
    assert "does not match" in text


# requirement: permission-saving / Only permissions approved at a prompt are collected
def test_windows_paths_edit_not_write_dead_entries_and_wildcard_or_compound_bash():
    text = _flat()
    assert "`Read(//c/Users/a/**)`" in text and "`C:\\Users\\a` becomes `/c/Users/a`" in text
    assert "ask the user for that rule" in text
    assert "a `Write(<path>)` rule does not match; save `Edit(<path>)` instead" in text
    assert "merge_permissions.py\" --list-dead`" in text
    assert "dead, cannot match; replace with <the form the script names>?" in text
    assert "only on the user's yes, and do not remove any silently" in text
    assert "one containing `*` is a wildcard and needs the user's confirmation" in text
    assert "one entry per subcommand" in text


# requirement: permission-saving / Only permissions approved at a prompt are collected
def test_the_scan_covers_only_calls_approved_at_a_prompt_and_bash_is_saved_exact():
    text = _flat()
    assert "approved at a permission prompt" in text
    assert "save the exact command" in text
    assert "save as `Bash(*)`" not in text


def _dead_reason():
    return runpy.run_path(str(_SCRIPT))["dead_reason"]


# Each dead form is one the Claude Code permissions page says never matches or is skipped on load,
# with a fragment of the reason or the replacement the script must name.
_DEAD = {
    "Write(docs/**)": "use Edit(docs/**)",
    "NotebookEdit(./**)": "use Edit(./**)",
    "MultiEdit(x.py)": "use Edit(x.py)",
    "Glob(./**)": "use Read(./**)",
    "Grep(//c/x/**)": "use Read(//c/x/**)",
    "mcp__github__get_issue(owner:x)": "use mcp__github__get_issue",
    "mcp__github(x)": "use mcp__github",
    "*": "wildcard",
    "B*": "wildcard",
    "mcp__*": "wildcard",
    "mcp__gi*__get": "wildcard",
    "Bash(ls) x": 'closing ")"',
    "Bash(ls": 'closing ")"; use Bash(<what to allow>)',
    # A malformed rule's suggestion is routed by tool name, so it is never itself dead.
    "mcp__s__t(x": "use mcp__s__t",
    "Write(./x": "use Edit(<path>)",
    "Glob(src": "use Read(<path>)",
    "WebFetch(https://x": "use WebFetch(domain:<host>)",
    "B*(x": "use mcp__<server>__*",
    "(x": "use <Tool>(<what to allow>)",
    "Read(file_path:/x)": "use Read(<path>)",
    "Edit(file_path:/x)": "use Edit(<path>)",
    "Edit(path:./**)": "use Edit(<path>)",
    "Read( path :x)": "use Read(<path>)",
    "WebFetch(https://example.com/a)": "WebFetch(domain:<host>)",
    "WebFetch(url:https://example.com)": "WebFetch(domain:<host>)",
    "Read(path://c/x/**)": "Read takes a gitignore path",
    # The suggested form is never itself dead: a parameter-shaped spec is not copied over.
    "Glob(path:./src)": "use Read(<path>)",
    "Write(file_path:/x)": "use Edit(<path>)",
    "NotebookEdit(notebook_path:a.ipynb)": "use Edit(<path>)",
    "Grep(pattern:foo)": "use Read(<path>)",
    # A drive letter is a path, not a parameter name, so it is carried over as written.
    "Glob(C:\\x\\**)": "use Read(C:\\x\\**)",
    # The tools reference: "A bare `WebSearch` entry in `allow` or `deny` is the only form."
    "WebSearch(x)": "use WebSearch",
    "WebSearch(domain:example.com)": "use WebSearch",
    "WebSearch(x": "use WebSearch",
    # Claude Code splits a command at each separator and matches every subcommand on its own.
    "Bash(git add . && git commit -m x)": "use Bash(git add .) and Bash(git commit -m x)",
    "Bash(npm ci||npm i)": "use Bash(npm ci) and Bash(npm i)",
    "Bash(cd app; npm test)": "use Bash(cd app) and Bash(npm test)",
    "Bash(git log | head -5)": "use Bash(git log) and Bash(head -5)",
    "Bash(make |& tee log)": "use Bash(make) and Bash(tee log)",
    "Bash(sleep 1 & echo hi)": "use Bash(sleep 1) and Bash(echo hi)",
    "Bash(grep \"a|b\" x && echo 'c;d')": "use Bash(grep \"a|b\" x) and Bash(echo 'c;d')",
    # A quoted ` and ` inside a subcommand stays in that subcommand's rule.
    "Bash(git commit -m \"add x and y\" && git push)": "use Bash(git commit -m \"add x and y\") and Bash(git push)",
    # A quoted `; use ` stays in the suggestion: the reason holds `; use ` once, before the form.
    "Bash(echo \"; use x\" && b)": "use Bash(echo \"; use x\") and Bash(b)",
    # A wrapper-led rule is kept whole: a headless run matched `Bash(timeout 5 touch probe.txt)`
    # against `timeout 5 touch probe.txt`.
    "Bash(timeout 5 a && b)": "use Bash(timeout 5 a) and Bash(b)",
    # Headless runs: `read(...)`, `bash(...)` and a bare `bash` matched nothing where the same rule
    # in its exact case matched. The suggestion is itself judged, so a dead one is never named.
    "bash(ls)": "use Bash(ls)",
    "bash": "use Bash",
    "BASH": "use Bash",
    "read(./x)": "use Read(./x)",
    "READ(path:x)": "use Read(<path>)",
    "bash(a && b)": "use Bash(a) and Bash(b)",
    "bash(ls": "use Bash(<what to allow>)",
    # The docs say a rule on the command parameter is ignored, and a headless allow run with
    # `Bash(command:touch *)` matched nothing.
    "Bash(command:rm *)": "use Bash(rm *)",
    "Bash( command : rm *)": "use Bash(rm *)",
    "Bash(command:)": "use Bash(<command>)",
    "PowerShell(command:Get-Item *)": "use PowerShell(Get-Item *)",
    "Bash(command:a && b)": "use Bash(a) and Bash(b)",
    "bash(command:rm *)": "use Bash(rm *)",
}

# Live forms, and forms neither the docs nor a test settle, which must never be flagged.
# `Bash(command:*)` is also the legacy trailing `:*` prefix form, whose reading is open. A
# drive-letter path rule matched in a headless run, in backslash and forward-slash form. A tool name
# in another case is settled only for Bash and Read, so `edit(./x)` and `webfetch` stay open.
_LIVE = [
    "Read(C:/Users/a/**)", "Bash(command:*)", "Bash(command : *)", "edit(./x)", "webfetch", "Bash(timeout 5 a)",
    # Separators with nothing on one side: Claude Code does not split such a line.
    "Bash(&& a)", "Bash(a ||)", "WebSearch( * )",
    "Bash", "Bash(*)", "Bash(ls *)", "Bash(cat:*)", "Bash(git commit -m \"fix (x)\")", "Bash(R=1; echo $R)",
    "Bash(command:*)", "PowerShell(command:*)", "WebFetch( domain:example.com)",
    "PowerShell(Get-ChildItem *)", "Read", "Read(//c/x/**)", "Read(~/dir/**)", "Read(./Finance (2024)/**)",
    "Edit(./**)", "Edit(C:\\Users\\a\\**)", "Write", "Write(*)", "Glob", "Grep", "Grep(*)", "NotebookEdit",
    "mcp__s", "mcp__s__t", "mcp__s__get_*", "mcp__plugin_github_github__*", "WebFetch", "WebFetch(*)",
    "WebFetch(domain:example.com)", "WebFetch(domain:*.example.com)", "WebFetch(domain:*)", "WebSearch",
    "WebSearch(*)", "Skill", "Skill(cla:lite-pr)", "Skill(review-pr *)", "Agent", "Agent(Explore)",
    "AskUserQuestion", "TaskCreate", "Read(C:\\Users\\a\\**)",
    # Separators the tokenizer cannot judge with certainty: quoted, escaped, beside a wildcard, an
    # expansion, a grouping, a redirect or a comment, or inside a shell construct; a trailing one.
    "Bash(grep \"a|b\" x)", "Bash(echo 'a && b')", "Bash(find . -exec rm {} \\;)", "Bash(git add * && git commit *)",
    "Bash(echo $(a && b))", "Bash(a 2>&1)", "Bash((cd x && ls))", "Bash({ a; b; })", "Bash(a && b # c)",
    "Bash(if true; then echo; fi)", "Bash(for f in a; do echo; done)", "Bash([[ a || b ]])", "Bash(npm test &&)",
    "Bash(a;; b)", "Bash(echo \"a && b)", "Bash(echo a\\\nb && c)", "Bash(ls:* && x)", "Bash(cd /x && ls \\(y\\))",
    "PowerShell(Get-Item a; Get-Item b)",
    # A quote left open after a separator: only the open-quote guard keeps these live.
    "Bash(a && echo \"b)", "Bash(a && echo 'b)",
    # Each excluded character on its own, beside an otherwise plain compound line.
    "Bash(echo `a` && b)", "Bash(a < f && b)", "Bash(a > f && b)", "Bash(a\r&& b)", "Bash(a\n&& b)",
    "Bash(echo $HOME && b)", "Bash(a && b (c)", "Bash(a && b c))", "Bash(a && b {c)", "Bash(a && b c})",
    # A colon in the first word: a parameter or legacy prefix form, whose allow-rule reading is open.
    "Bash(git-lfs:x && y)", "Bash(Cmd:x && y)",
    # Each shell keyword leading a segment.
    *(f"Bash({kw} a && b)" for kw in
      "! [[ case coproc do done elif else esac fi for function if in select then time until while".split()),
]


# requirement: permission-saving / A permission that can never match is not saved
def test_dead_reason_flags_the_documented_dead_forms_and_no_live_one():
    dead_reason = _dead_reason()
    for entry, fragment in _DEAD.items():
        reason = dead_reason(entry)
        assert reason and fragment in reason, (entry, reason)
    for entry in _LIVE:
        assert dead_reason(entry) is None, (entry, dead_reason(entry))
    # Every reason names a form to use, and every concrete form it names is itself live.
    for entry in _DEAD:
        reason = dead_reason(entry)
        assert reason.count("; use ") >= 1, (entry, reason)
        # The fixed text before the form holds `; use ` once, so the first one starts the form; a
        # subcommand quoted in the form may hold another.
        suggestion = reason.split("; use ", 1)[1].split(", such as ")[0]
        compound = "compound command" in reason
        # A compound suggestion is split where the skill splits it, between `)` and ` and Bash(`: a subcommand
        # holds no parenthesis, but may hold a quoted ` and `.
        candidates = re.split(r"(?<=\)) and (?=Bash\()" if compound else r" or | and ", suggestion)
        forms = [f for f in candidates if re.fullmatch(r"[^\s(]+(\([^()]*\))?", f)]
        assert forms, (entry, reason)
        if compound:
            # One rule per subcommand: every part of the suggestion is a rule, none skipped.
            assert len(forms) == len(candidates) >= 2, (entry, reason)
        for form in forms:
            assert dead_reason(form) is None, (entry, form, dead_reason(form))


# requirement: permission-saving / A permission that can never match is not saved
def test_a_dead_entry_on_stdin_is_refused(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    before = path.read_bytes()
    result = _run(tmp_path, [], stdin="  Grep(./**)  \n\nWebSearch\n")
    assert result.returncode == 3 and "Grep(./**) -- " in result.stderr, result.stderr
    assert path.read_bytes() == before


# requirement: permission-saving / A permission that can never match is not saved
def test_a_non_ascii_path_prints_as_itself_through_a_non_utf8_pipe(tmp_path):
    # An escaped path copied into a rule would match nothing, so the script prints UTF-8 whatever
    # the pipe's encoding; PYTHONIOENCODING stands in for a Windows pipe's ANSI code page.
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    _write_settings(tmp_path, json.dumps({"permissions": {"allow": ["Glob(//c/日本/**)"]}}))
    result = _run(tmp_path, ["Write(//c/日本/**)"], env=env)
    assert result.returncode == 3, result.stderr
    assert "use Edit(//c/日本/**)" in result.stderr and "\\u65e5" not in result.stderr, result.stderr
    result = _run(tmp_path, ["--list-dead"], env=env)
    assert result.returncode == 0, result.stderr
    assert "use Read(//c/日本/**)" in result.stdout and "\\u65e5" not in result.stdout, result.stdout


# requirement: permission-saving / A permission that can never match is not saved
def test_a_compound_command_rule_is_refused_with_one_rule_per_command(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    before = path.read_bytes()
    result = _run(tmp_path, ["Bash(git add . && git commit -m x)", "Bash(npm test)"])
    assert result.returncode == 3, result.stderr
    assert "Bash(git add . && git commit -m x) -- " in result.stderr, result.stderr
    assert "use Bash(git add .) and Bash(git commit -m x)" in result.stderr, result.stderr
    assert "Bash(npm test) --" not in result.stderr, result.stderr
    assert path.read_bytes() == before
    # A quoted separator is one command, so the rule is saved.
    result = _run(tmp_path, ['Bash(grep "a|b" x)'])
    assert result.returncode == 0, result.stderr
    assert json.loads(path.read_text(encoding="utf-8"))["permissions"]["allow"] == ["Bash(grep \"a|b\" x)", "Read"]


# requirement: permission-saving / A permission that can never match is not saved
def test_a_character_utf8_cannot_encode_prints_escaped_without_a_traceback(tmp_path):
    # A lone surrogate is the one thing the UTF-8 output cannot encode; backslashreplace is the
    # last resort, so both streams print it as an escape and the script exits as documented.
    _write_settings(tmp_path, '{"permissions": {"allow": ["Glob(./\\ud800)"]}}')
    result = _run(tmp_path, ["Write(./\ud800)"], prelude="# lone surrogate\n")
    assert result.returncode == 3, result.stderr
    assert "Write(./\\ud800) -- " in result.stderr and "use Edit(./\\ud800)" in result.stderr, result.stderr
    assert "Traceback" not in result.stderr, result.stderr
    result = _run(tmp_path, ["--list-dead"])
    assert result.returncode == 0, result.stderr
    assert "dead: Glob(./\\ud800) -- " in result.stdout and "use Read(./\\ud800)" in result.stdout, result.stdout
    assert "Traceback" not in result.stderr, result.stderr


# requirement: permission-saving / A permission that can never match is not saved
def test_help_lists_every_exit_code_together_and_in_order(tmp_path):
    result = _run(tmp_path, ["-h"])
    assert result.returncode == 0, result.stderr
    block = result.stdout.split("EXIT CODES:", 1)[1]
    codes = re.findall(r"^\s*(\d) = ", block, re.M)
    assert codes == ["0", "1", "2", "3"], codes
    # Nothing but exit-code lines and their indented continuations sits between 0 and 3.
    lines = block.strip("\n").splitlines()
    last = next(i for i, line in enumerate(lines) if line.lstrip().startswith("3 = "))
    assert all(line.startswith("  ") for line in lines[:last + 1]), lines[:last + 1]


# requirement: permission-saving / A permission that can never match is not saved
def test_the_escape_rule_is_stated_once_for_every_step_that_reads_the_output():
    text = _flat()
    rule = "is never copied into a rule, a replacement or a new entry, because the escaped text matches no real path"
    assert text.count("is never copied into a rule") == 1, "the escape rule is stated once"
    assert rule in text
    steps = text.index("## Steps")
    assert text.index(rule) < steps, "the rule sits above the steps, where steps 2 to 5 all read it"
    assert "read in steps 2 to 5" in text[:steps]
    step3 = text[text.index("3. **Present the diff**"):text.index("4. **Merge and write")]
    assert "an escape in the script's output is never copied, as said above the steps" in step3
    # The script prints only a surrogate escape, so a real `\x64` in a path is not taken for one.
    assert "a `\\ud800` to `\\udfff` in it is an escape" in text and "\\xNN" not in text


# requirement: permission-saving / A permission that can never match is not saved
def test_a_compound_refusal_is_saved_as_one_entry_per_subcommand_never_the_joined_text():
    text = _flat()
    step3 = text[text.index("3. **Present the diff**"):text.index("4. **Merge and write")]
    step4 = text[text.index("4. **Merge and write"):text.index("5. **Check the write")]
    assert "Offer each as its own entry, all of them, and never the joined text as one entry" in step3
    assert ("split only between a `)` and the ` and Bash(` after it, never at a bare ` and `, "
            "which a quoted subcommand can hold") in step3
    assert "from the allowlist read in step 2, as JSON decodes it, rather than cutting the line at ` -- `" in step3
    assert "A replacement the user accepts joins the new entries step 4 saves" in step3
    assert ("one `Bash(...)` rule per subcommand joined by ` and `, split only between a `)` and the "
            "` and Bash(` after it as step 3 says, "
            "each to be passed as its own argument, never the joined text as one") in step4


# requirement: permission-saving / Saving keeps the rest of the settings file
def test_help_with_another_argument_is_a_usage_error(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    for argv in (["-h", "WebSearch"], ["--help", "--list-dead"]):
        result = _run(tmp_path, argv)
        assert result.returncode == 2 and "takes no other argument" in result.stderr, (argv, result.stderr)
    assert _run(tmp_path, ["-h"]).returncode == 0
    assert path.read_bytes() == b'{"permissions": {"allow": ["Read"]}}'


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.skipif(os.name != "nt", reason="a junction is a Windows folder link")
def test_a_junction_at_the_claude_folder_is_refused(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "settings.local.json").write_bytes(b'{"permissions": {"allow": ["Glob(./**)"]}}')
    cwd = tmp_path / "project"
    cwd.mkdir()
    made = subprocess.run(["cmd", "/c", "mklink", "/J", str(cwd / ".claude"), str(outside)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if made.returncode != 0:
        pytest.skip(f"could not make a junction: {made.stderr.strip()}")
    # The second prelude hides Path.is_junction (Python 3.12+) so the reparse-tag fallback runs.
    no_is_junction = (
        "import pathlib\n"
        "for _cls in pathlib.Path.__mro__:\n"  # a base class may define it too (3.13: returns False)
        "    if 'is_junction' in vars(_cls):\n"
        "        delattr(_cls, 'is_junction')\n"
        "assert not hasattr(pathlib.Path, 'is_junction')\n"
    )
    for argv, prelude in ((["WebSearch"], ""), (["--list-dead"], ""), (["WebSearch"], no_is_junction),
                          (["--list-dead"], no_is_junction)):
        result = _run(cwd, argv, prelude=prelude)
        assert result.returncode == 1, (argv, result.stdout, result.stderr)
        assert result.stderr.strip() == "stopped, nothing written: .claude is a junction", result.stderr
    assert (outside / "settings.local.json").read_bytes() == b'{"permissions": {"allow": ["Glob(./**)"]}}'
    assert sorted(p.name for p in outside.iterdir()) == ["settings.local.json"]


# requirement: permission-saving / Saving keeps the rest of the settings file
@pytest.mark.parametrize(
    "entries,stdin",
    [(["WebSearch", "--list-dead"], None), (["--list-deads"], None), (["-x"], None), ([], "WebSearch\n--list-dead\n"),
     (["—list-dead"], None), (["–x"], None), (["−x"], None)],
    ids=["list-dead-second", "misspelt", "short", "stdin", "em-dash", "en-dash", "minus-sign"],
)
def test_an_option_shaped_entry_is_a_usage_error_never_saved(tmp_path, entries, stdin):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    before = path.read_bytes()
    result = _run(tmp_path, entries, stdin=stdin)
    assert result.returncode == 2, result.stderr
    assert "starts with a dash" in result.stderr and "nothing written" in result.stderr
    assert path.read_bytes() == before


# requirement: permission-saving / Dead entries already saved are shown, not removed
def test_a_save_keeps_a_dead_entry_already_in_the_file(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Glob(./**)", "Read"]}}')
    result = _run(tmp_path, ["WebSearch"])
    assert result.returncode == 0, result.stderr
    assert json.loads(path.read_text(encoding="utf-8"))["permissions"]["allow"] == ["Glob(./**)", "Read", "WebSearch"]


# requirement: permission-saving / A permission that can never match is not saved
def test_a_dead_new_entry_is_refused_and_nothing_is_written(tmp_path):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    before = path.read_bytes()
    result = _run(tmp_path, ["Bash(ls)", "Grep(./**)", "Write(docs/**)", "Grep(./**)"])
    assert result.returncode == 3, result.stderr
    assert result.stderr.startswith("stopped, nothing written: 2 new entries can never match:")
    assert "Grep(./**) -- a Grep(path) rule never matches; use Read(./**)" in result.stderr
    assert "Write(docs/**) -- a Write(path) rule never matches; use Edit(docs/**)" in result.stderr
    assert "Bash(ls) --" not in result.stderr and result.stdout == ""
    assert path.read_bytes() == before
    assert _left(path) == ["settings.local.json"]
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    assert _run(fresh, ["mcp__*"]).returncode == 3
    assert not (fresh / ".claude").exists()


# requirement: permission-saving / Every save is checked against the saved file
@pytest.mark.parametrize(
    "written,said",
    [
        ('{"permissions": {"allow": ["Read"]}}', "settings.local.json lacks WebSearch, Skill(x)"),
        ('{"permissions": {"allow": [', "the file no longer reads"),
    ],
    ids=["entry-lost", "unreadable"],
)
def test_a_write_that_loses_an_entry_is_reported(tmp_path, written, said):
    path = _write_settings(tmp_path, '{"permissions": {"allow": ["Read"]}}')
    # The replace lands, then something else rewrites the file before the read-back.
    prelude = (
        "import os\n"
        "_real = os.replace\n"
        "def _then_clobber(src, dst):\n"
        "    _real(src, dst)\n"
        f"    open(dst, 'w', encoding='utf-8').write({written!r})\n"
        "os.replace = _then_clobber\n"
    )
    result = _run(tmp_path, ["WebSearch", "Read", "Skill(x)"], prelude=prelude)
    assert result.returncode == 1, result.stderr
    assert result.stderr.startswith("written but not confirmed:"), result.stderr
    assert said in result.stderr, result.stderr
    assert "nothing written" not in result.stderr and "added" not in result.stdout


# requirement: permission-saving / Every save is checked against the saved file
def test_the_skill_checks_the_write_from_the_script_result_and_never_saves_a_dead_form():
    text = _flat()
    assert "read the file's last lines" not in text
    assert "The script reads the saved file back before it reports" in text
    assert "An exit 1 starting `written but not confirmed:`" in text
    assert "Exit 3 means a new entry can never match a tool call and nothing was written" in text
    assert "never save the dead form another way, because" in text


# requirement: permission-saving / Dead entries already saved are shown, not removed
def test_list_dead_names_saved_dead_entries_and_writes_nothing(tmp_path):
    content = json.dumps({"permissions": {"allow": ["Read(./**)", "Glob(./**)", "Bash(ls *)", "Write(//**)"]},
                          "hooks": {}})
    path = _write_settings(tmp_path, content)
    result = _run(tmp_path, ["--list-dead"])
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "dead: Glob(./**) -- a Glob(path) rule never matches; use Read(./**)",
        "dead: Write(//**) -- a Write(path) rule never matches; use Edit(//**)",
    ]
    assert path.read_text(encoding="utf-8") == content
    assert _left(path) == ["settings.local.json"]


# requirement: permission-saving / Dead entries already saved are shown, not removed
def test_list_dead_on_a_clean_missing_or_broken_file(tmp_path):
    clean = tmp_path / "clean"
    _write_settings(clean, '{"permissions": {"allow": ["Read(./**)"]}}')
    result = _run(clean, ["--list-dead"])
    assert result.returncode == 0 and result.stdout.strip() == "no dead entries in .claude/settings.local.json".replace("/", os.sep)
    missing = tmp_path / "missing"
    missing.mkdir()
    assert _run(missing, ["--list-dead"]).returncode == 0
    assert not (missing / ".claude").exists()
    broken = tmp_path / "broken"
    path = _write_settings(broken, '{"permissions": {"allow": "Glob(./**)"}}')
    result = _run(broken, ["--list-dead"])
    assert result.returncode == 1 and "stopped, nothing written" in result.stderr
    assert path.read_bytes() == b'{"permissions": {"allow": "Glob(./**)"}}'
    result = _run(clean, ["--list-dead", "WebSearch"])
    assert result.returncode == 2 and "takes no entry" in result.stderr


# requirement: permission-saving / Dead entries already saved are shown, not removed
def test_list_dead_refuses_a_claude_path_that_is_a_file_rather_than_saying_none(tmp_path):
    (tmp_path / ".claude").write_bytes(b"not a folder")
    result = _run(tmp_path, ["--list-dead"])
    assert result.returncode == 1, result.stdout
    assert ".claude is not a directory" in result.stderr and "no dead entries" not in result.stdout
    assert (tmp_path / ".claude").read_bytes() == b"not a folder"


# requirement: permission-saving / Dead entries already saved are shown, not removed
@pytest.mark.skipif(os.name == "nt", reason="a symlink needs a privilege on Windows")
def test_list_dead_refuses_a_symlinked_settings_file(tmp_path):
    target = tmp_path / "elsewhere.json"
    target.write_bytes(b'{"permissions": {"allow": ["Glob(./**)"]}}')
    (tmp_path / ".claude").mkdir()
    (tmp_path / _SETTINGS).symlink_to(target)
    result = _run(tmp_path, ["--list-dead"])
    assert result.returncode == 1 and "symbolic link" in result.stderr
