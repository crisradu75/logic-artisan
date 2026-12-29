"""Mutant batch for `tests/hooks/test_warn_stacked_pr_merge.py`.

Run: python3 plugin-tests/mutate.py plugin-tests/mutants/hooks/test_warn_stacked_pr_merge.py

`hooks/warn-stacked-pr-merge.py` warns, and never blocks, when `gh pr merge --delete-branch` hits a
branch that open child PRs are based on (gh closes the children before any retarget). A warning hook
fails in two directions that both cost something: silent when it should speak (a child PR is closed
for good) and speaking when it should not (the warning is tuned out). The mutants re-break one
return path at a time:

- reading the command: which spellings of `gh pr merge` and of the delete flag count, which
  spellings of "do not delete" cancel it, and which bare integer is the PR number;
- reading a branch deletion through `gh api`: the method, the route, the repository and host it
  names, and what only the shell can fill in;
- resolving the branch: an explicit PR number asks GitHub, no number asks git in the session's own
  directory;
- a check that could not run: every failure on the way says so, and none blocks;
- the time limit, one for all the calls;
- the warning itself: it names every child, and goes to stderr.

How GitHub's answers are read is `_shared/scripts/_github.py`'s, and tested there.

One plantable-looking edit is NOT in the batch because no input can tell it from the original:
dropping the `||` alternative of the split pattern (a `|` alone already splits at the first bar of
`||`). An unobservable mutant in a batch is a survivor by construction.

Anchors sit within one physical line, or take the file's own line ending. Paths resolve from this
file.
"""

from pathlib import Path

DEV = Path(__file__).resolve().parents[2]  # <repo>/plugin-tests
PLUGIN = DEV.parent / ".claude" / "plugins" / "cla"
HOOK = PLUGIN / "hooks" / "warn-stacked-pr-merge.py"
TARGETS = [DEV / "tests" / "hooks" / "test_warn_stacked_pr_merge.py"]

_SPEC = [
    # ---- reading the command ----------------------------------------------------------------
    ("`gh pr merge` is matched without a word boundary before `gh`",
     'r"\\b(?i:gh)(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge\\b"',
     'r"(?i:gh)(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge\\b"'),
    ("`gh pr merge` is matched case-sensitively",
     'r"\\b(?i:gh)(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge\\b"',
     'r"\\bgh(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge\\b"'),
    ("`gh.exe` and friends are not recognised",
     'r"\\b(?i:gh)(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge\\b"',
     'r"\\b(?i:gh)\\s+pr\\s+merge\\b"'),
    ("`gh pr merge` matches a longer subcommand",
     'r"\\b(?i:gh)(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge\\b"',
     'r"\\b(?i:gh)(?:\\.(?i:exe|cmd|bat|com|ps1))?\\s+pr\\s+merge"'),
    ("`-d` / `--delete-branch` is matched inside another word",
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-[smr]*d\\S*(?=\\s|$))")',
     '_DELETE_BRANCH = re.compile(r"(?:--delete-branch(?=\\s|=|$)|-[smr]*d\\S*(?=\\s|$))")'),
    ("a value flag before `d` is read as a boolean cluster",
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-[smr]*d\\S*(?=\\s|$))")',
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-[A-Za-z]*d\\S*(?=\\s|$))")'),
    ("a clustered `-sd` is not recognised",
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-[smr]*d\\S*(?=\\s|$))")',
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-d\\S*(?=\\s|$))")'),
    ("the short `-d` is not recognised",
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-[smr]*d\\S*(?=\\s|$))")',
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$))")'),
    ("`--delete-branch` matches a longer long flag",
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch(?=\\s|=|$)|-[smr]*d\\S*(?=\\s|$))")',
     '_DELETE_BRANCH = re.compile(r"(?:^|\\s)(?:--delete-branch|-[smr]*d\\S*(?=\\s|$))")'),
    ("`--delete-branch=false` still warns",
     '    if re.search(r"--delete-branch=(?:false|0|no)\\b", cmd):',
     "    if False:"),
    ("`--delete-branch=0` still warns",
     '    if re.search(r"--delete-branch=(?:false|0|no)\\b", cmd):',
     '    if re.search(r"--delete-branch=(?:false|no)\\b", cmd):'),
    ("`--delete-branch=no` still warns",
     '    if re.search(r"--delete-branch=(?:false|0|no)\\b", cmd):',
     '    if re.search(r"--delete-branch=(?:false|0)\\b", cmd):'),
    ("`--delete-branch=falsey` is read as false",
     '    if re.search(r"--delete-branch=(?:false|0|no)\\b", cmd):',
     '    if re.search(r"--delete-branch=(?:false|0|no)", cmd):'),
    ("a command needs `gh pr merge` OR the delete flag, not both",
     "    if not _GH_MERGE.search(cmd) or not _DELETE_BRANCH.search(cmd):",
     "    if not _GH_MERGE.search(cmd) and not _DELETE_BRANCH.search(cmd):"),
    ("a PR number is read inside a longer token",
     '_PR_NUMBER = re.compile(r"(?:^|\\s)(\\d+)(?:\\s|$)")',
     '_PR_NUMBER = re.compile(r"(\\d+)(?:\\s|$)")'),
    ("a PR number is read at the start of a longer token",
     '_PR_NUMBER = re.compile(r"(?:^|\\s)(\\d+)(?:\\s|$)")',
     '_PR_NUMBER = re.compile(r"(?:^|\\s)(\\d+)")'),
    ("the merge target is looked for in the whole rest of the command",
     '    sub = re.split(r"\\s*(?:&&|\\|\\||;|\\|)\\s*", cmd[m.end():], maxsplit=1)[0]',
     "    sub = cmd[m.end():]"),
    ("a number after `&&` is read as the target",
     '    sub = re.split(r"\\s*(?:&&|\\|\\||;|\\|)\\s*", cmd[m.end():], maxsplit=1)[0]',
     '    sub = re.split(r"\\s*(?:\\|\\||;|\\|)\\s*", cmd[m.end():], maxsplit=1)[0]'),
    ("a number after `;` is read as the target",
     '    sub = re.split(r"\\s*(?:&&|\\|\\||;|\\|)\\s*", cmd[m.end():], maxsplit=1)[0]',
     '    sub = re.split(r"\\s*(?:&&|\\|\\||\\|)\\s*", cmd[m.end():], maxsplit=1)[0]'),
    ("a number after a pipe is read as the target",
     '    sub = re.split(r"\\s*(?:&&|\\|\\||;|\\|)\\s*", cmd[m.end():], maxsplit=1)[0]',
     '    sub = re.split(r"\\s*(?:&&|\\|\\||;)\\s*", cmd[m.end():], maxsplit=1)[0]'),
    ("a command without `gh pr merge` has a target",
     "    if not m:",
     "    if False:"),
    # ---- main(): the entry checks -----------------------------------------------------------
    ("a non-object payload is read as one",
     "    if not isinstance(payload, dict):",
     "    if False:"),
    ("a non-dict tool_input is read as a dict",
     '    cmd = tool_input.get("command", "") if isinstance(tool_input, dict) else ""',
     '    cmd = tool_input.get("command", "")'),
    ("a non-string command is searched",
     "    if not isinstance(cmd, str) or not cmd:",
     "    if not cmd:"),
    ("every command goes on to the GitHub calls",
     '    if _wants_stacked_check(cmd):',
     '    if True:'),
    # ---- a branch deletion through `gh api` -------------------------------------------------
    ("an API call that deletes no branch is checked",
     '    if route is None:\n        return None',
     '    if route is None:\n        return None, "repos/o/r/git/refs/heads/x"'),
    ("a method that is not DELETE counts",
     '    elif method.strip().upper() != "DELETE" and not _expands(method):',
     '    elif False:'),
    ("a lower-case method does not count",
     '    elif method.strip().upper() != "DELETE" and not _expands(method):',
     '    elif method != "DELETE" and not _expands(method):'),
    ("a method written as a variable does not count",
     '    elif method.strip().upper() != "DELETE" and not _expands(method):',
     '    elif method.strip().upper() != "DELETE":'),
    ("a call with no method counts",
     '        if not any(_ALL_EXPANSION.match(o) and o != route for o in operands):\n            return None',
     '        pass'),
    ("`--hostname H` is not read",
     '        if word == "--hostname":',
     '        if False:'),
    ("a call in a wrapped or quoted substitution is read by one reader only",
     '            for word_end in (_word_end, _nested_word_end):',
     '            for word_end in (_word_end,):'),
    ("PowerShell's reading is not tried",
     '    texts = list(dict.fromkeys((command, ps, ps.replace(_PS_ESCAPED_QUOTE, "xx"))))',
     '    texts = [command]'),
    ("a call inside backticks is read past its span",
     '        readings = [(command, tick.start())] if tick else []',
     '        readings = []'),
    ("a redirection's target is read as an operand",
     '                    if "<" not in text[before:a] and ">" not in text[before:a]:',
     '                    if True:'),
    ("a command too long to read is taken as read",
     '                if left < 0:',
     '                if False:'),
    ("a route the quoting hides is taken as absent",
     '            seen.append(_UNREAD)',
     '            pass'),
    ("a variable branch is looked up as it is written",
     '    elif _expands(branch):',
     '    elif False:'),
    ("`{branch}` is looked up as it is written",
     '    if branch in _BRANCH:',
     '    if False:'),
    ("`{owner}` is looked up as it is written",
     '    if owner in _OWNER:',
     '    if False:'),
    ("a variable repository is looked up as it is written",
     '    if not (_NAME.fullmatch(owner) and _NAME.fullmatch(name)) or (host and _expands(host)):',
     '    if False:'),
    ("the host in a full URL is ignored",
     '    if url_host:',
     '    if False:'),
    ("api.github.com is taken for the host",
     '"github.com" if url_host.lower() == "api.github.com" else url_host',
     'url_host'),
    ("an escaped branch name is looked up escaped",
     '    return urllib.parse.unquote(branch), github',
     '    return branch, github'),
    ("the deletion is looked up in the checkout's repository",
     '    children = gh.open_pulls_onto(head, repo)',
     '    children = gh.open_pulls_onto(head)'),
    # ---- the branch of a merge --------------------------------------------------------------
    ("an explicit PR number is not looked up",
     '    elif number:',
     '    elif False:'),
    ("the PR's base is read for its branch",
     'gh.pull(int(number)).head_ref',
     'gh.pull(int(number)).base_ref'),
    ("a non-string cwd is passed through",
     '    cwd = cwd if isinstance(cwd, str) and cwd else None',
     '    cwd = cwd or None'),
    ("the payload cwd is ignored",
     '    cwd = cwd if isinstance(cwd, str) and cwd else None',
     '    cwd = None'),
    ("a git without `-C` asks about the hook's own directory",
     '["git", *(["-C", cwd] if cwd else []), "rev-parse", "--abbrev-ref", "HEAD"],',
     '["git", "rev-parse", "--abbrev-ref", "HEAD"],'),
    ("a failed git still names a branch",
     '    branch = r.stdout.strip() if r.returncode == 0 else ""',
     '    branch = r.stdout.strip()'),
    ("a detached HEAD is treated as a branch",
     '    if not branch or branch == "HEAD":',
     '    if not branch:'),
    ("an empty answer is treated as a branch",
     '    if not branch or branch == "HEAD":',
     '    if branch == "HEAD":'),
    ("a git that cannot run is not caught",
     '    except (OSError, subprocess.SubprocessError) as exc:',
     '    except KeyError as exc:'),
    # ---- the warnings, and the check that could not run -------------------------------------
    ("no children still warns",
     '    if not children:',
     '    if False:'),
    ("the children are named without separators",
     '    listed = ", ".join(',
     '    listed = " ".join('),
    ("the warning goes to stdout",
     '        f"child re-show this branch\'s whole diff and conflict.",\n        file=sys.stderr,',
     '        f"child re-show this branch\'s whole diff and conflict.",\n        file=sys.stdout,'),
    ("a check that failed says nothing",
     '            reasons.append(str(exc) if own else f"{type(exc).__name__}: {exc}")',
     '            pass'),
    ("a command that could not be read says nothing",
     '        reasons.append(str(exc))\n    for check',
     '        pass\n    for check'),
    ("a check that could not run blocks",
     '            file=sys.stderr,\n        )\n    return 0',
     '            file=sys.stderr,\n        )\n    return 2 if reasons else 0'),
    ("the calls share no time limit",
     '_github.Reader(cwd or str(Path.cwd()), deadline=deadline)',
     '_github.Reader(cwd or str(Path.cwd()))'),
    ("each check has a time limit of its own",
     '            _warn_if_stacked(cwd, deadline, **check)',
     '            _warn_if_stacked(cwd, time.monotonic() + _TIME_LIMIT_SECONDS, **check)'),
]

# Multi-line anchors take the file's own line ending, so the batch runs on LF and CRLF checkouts.
_NL = "\r\n" if b"\r\n" in HOOK.read_bytes() else "\n"
MUTANTS = [(name, HOOK, old.replace("\n", _NL), new.replace("\n", _NL), TARGETS) for name, old, new in _SPEC]
