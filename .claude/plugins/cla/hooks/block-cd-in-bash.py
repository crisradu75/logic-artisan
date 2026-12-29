#!/usr/bin/env python3
"""PreToolUse hook: block `cd` directives inside Bash tool calls.

The `cd` shell builtin persists working directory across Bash tool calls in
this session, which silently breaks subsequent commands that assume the
project root, so never use a compound Bash `cd && cmd` — the working dir is
already the project root. This deterministic hook enforces that.

Detection: scan the Bash command for any unquoted occurrence of `cd ` as a
shell directive. Specifically block:
  - leading `cd ` / `cd\t` / `cd;` / `cd&`, and a `cd` with no target (it goes home);
    not `cd|...`: a piped `cd` runs in a subshell, and `ls|cd|pwd)` is a `case` pattern
  - ` && cd `, ` || cd `, ` ; cd `
  - newline-followed-`cd `
  - `{ cd x; }`, and `cd` after `if`, `then`, `elif`, `else`, `while`, `until` or `do`
  - `builtin cd`, `command cd`, `time cd`, `! cd`, and `cd` behind a backslash
A subshell (`( cd x && make )`, `$(cd x && pwd)`) is allowed: its change does not
persist. So are `pushd`/`popd` and PowerShell's location cmdlets, whose paired form
restores the directory.

Allow `cd` when it appears inside quoted strings (commit messages, docstrings,
echoed prose). The matcher walks the command token-by-token outside quotes. A
command where an apostrophe is plain text (`echo "it's"; cd x && echo 'y'`) is
also read as `_shell_quotes.reread` pairs its quotes.

SHADOWING IS ALSO BLOCKED, and for a different reason than the rest of this
hook. `cd() { :; }` and `alias cd=true` do not change any working directory —
they change what the WORD `cd` means, so a later `cd foo && cmd` in the same
command is a no-op and sails past the matcher above. That is not a mistake a
user makes by accident; it is the shape of deliberately routing around this
guard, which happened once in this repo's own development. A guard that can be
switched off by the thing it guards is not a guard, so the redefinition itself
is the offense — blocked whether or not a `cd` follows it.

Scope note: `git`, `rm` and `gh` are policed by sibling hooks and are shadowable
the same way. That is deliberately NOT covered here — this hook owns `cd`, and a
general "no shadowing any guarded command" check belongs in the dispatcher if the
evasion ever recurs against another guard. One real offense, one narrow fix.

IN A SUBAGENT the directive rule stands down for a Bash `cd` into a directory
below the current one. Claude Code puts `agent_id` in the hook input only for a
call made inside a subagent (or an in-process teammate), and a subagent's `cd`
does not carry over to its next call. It still applies:
  - when `agent_id` is missing, empty or not a string;
  - when the tool is not Bash: the target check below reads Bash syntax only;
  - when any `cd` target is not a plain relative path without `..` (absolute, a
    drive letter, `~`, `$`, `-`, or no target): `guard-bash-text.py` resolves
    write targets from the call's directory, so after `cd ../other-repo` a
    `cp a b` would write outside the checkout without asking;
  - when the command names `CDPATH`, which can send a plain relative target
    elsewhere;
  - when agent teams are enabled (`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`): a
    teammate carries `agent_id` too, and its docs do not say its `cd` resets;
  - when the same command runs `git` or a delete: the destructive-git and
    recursive-delete guards read paths from the call's directory, so a `cd` ahead
    of them would have them check the wrong place.
The shadowing rule applies everywhere.

Exit codes:
  0 — allow (no cd detected, cd only inside quoted text, or a subagent's cd)
  2 — block with stderr explaining the rule

This hook is best-effort: a sufficiently adversarial heredoc or process
substitution can still slip a cd past it, but the common offenses
(`cd subdir && cmd`, `cd /some/path; cmd`, leading `cd ...`) are caught.
"""

from __future__ import annotations

# What the dispatcher needs to know about this guard (`_dispatch_lib.read_declaration`).
HOOK_CLASS = "block"
# Pure text inspection, no subprocess.
HOOK_WORST_CASE_SECONDS = 0.0
# It polices the session shell's directory, which a wrapper's child shell
# (`bash -c "cd sub && make"`) does not change. Named miss: `eval "cd x"`
# does change it, and is not read.
HOOK_READS_COMMAND_ONLY = True

import json
import os
import re
import sys
from pathlib import Path

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _shell_quotes import NotRead, reread  # noqa: E402

# `cd() {`, `cd ()  {`, `function cd {`, `function cd() {`, `alias cd=...`.
# Anchored the same way as the directive matcher — start of string or after a
# shell separator — so `echo foo | grep cd()` in prose does not trip it.
_SHADOW = re.compile(
    r"(?:^|[;&|\n])\s*(?:"
    r"function\s+cd\b(?:\s*\(\s*\))?\s*\{"   # function cd {   /  function cd() {
    r"|cd\s*\(\s*\)\s*\{"                    # cd() {          /  cd ()  {
    r"|alias\s+cd="                          # alias cd=...
    r")",
    re.MULTILINE,
)


def _strip_quoted(cmd: str) -> str:
    """Blank out single-, double-, and backtick-quoted spans.

    Doesn't handle nested or escaped quotes perfectly, but covers the 99% case
    where prose / commit messages are the only `cd` sources.
    """
    stripped = re.sub(r"'[^']*'", "''", cmd)
    stripped = re.sub(r'"[^"]*"', '""', stripped)
    return re.sub(r"`[^`]*`", "``", stripped)


_WHITESPACE_RUN = re.compile(r"\s+")


def _squash_whitespace(text: str) -> str:
    """Shrink every whitespace run to one character, keeping what the matchers read.

    `_SHADOW` and the directive walk open with a separator followed by `\\s*`. On a long
    run of whitespace and newlines that restarts, and rescans the rest of the run,
    from every newline in it: quadratic, 25 s for 12000 repeats of " \\n" against
    the dispatcher's 15 s timeout, and this hook runs first, so a kill skips every
    guard behind it. Neither pattern can tell one whitespace character from many,
    except that a newline is itself a separator: so a run holding a newline becomes
    one "\\n" and any other run one space. Every match, and no match, is preserved.
    """
    return _WHITESPACE_RUN.sub(lambda m: "\n" if "\n" in m.group() else " ", text)


def shadows_cd(cmd: str) -> bool:
    """Return True iff `cmd` redefines `cd` as a function or alias."""
    return bool(_SHADOW.search(_squash_whitespace(_strip_quoted(cmd))))


# A directory change that persists, as a directive: where a command starts (the
# start, after `;` `&` `|` or a newline, or inside a `{ ...; }` group, which needs the
# space after `{`), optionally behind a compound keyword (`if`, `then`, `elif`, `else`,
# `while`, `until`, `do`) at that position, and behind `builtin`, `command`, `time` or
# `!`, all of which still run the builtin. A keyword elsewhere is prose (`echo to-do cd
# later`, a commit message in a heredoc), not a command position. A subshell
# `( cd x && ... )` or `$(cd x)` is left alone: its directory change ends with it.
# `pushd`/`popd` and PowerShell's `Push-Location` are not matched: a paired
# `Push-Location x; ...; Pop-Location` restores the directory, and CLAUDE.md names it
# as the way to run a command in another worktree.
#
# This used to be one regex, `(?:^|[;&|\n]|\{\s)\s*(?:KEYWORD\s+)*(?:PREFIX\s+)*\\?cd\s+\S`.
# A run of keywords or prefixes split by newlines (`"\n!" * 20000`, 19 s; `"\nthen" * 20000`,
# 38 s, against the dispatcher's 15 s timeout, and this hook runs first) restarted the
# whole chain at every newline: quadratic. The stdlib `re` of the oldest supported Python
# (3.8) has no atomic groups, so the same grammar is walked by hand, each (position, state)
# once: a chain that runs into a place an earlier start already walked reuses its answer.
_SEPARATOR = re.compile(r"[;&|\n]")
_BRACE_GROUP = re.compile(r"\{\s")                              # `{ cd x; }`
_COMPOUND_KEYWORD = re.compile(r"(?:then|do|else|if|elif|while|until)\s+")
_RUNS_CD_PREFIX = re.compile(r"(?:builtin|command|time|!)\s+")  # a prefix that still runs cd
# `\cd` skips an alias. A `cd` with no target counts too (it goes to the home directory):
# the word ends at whitespace, the end of the text, `;`, `&` or a redirect. Not at `|`:
# a `cd` piped onward runs in a subshell, and `ls|cd|pwd)` is a `case` pattern.
_CD_WORD = re.compile(r"\\?cd(?:\s|$|[;&<>]|\|\|)")
_SKIP_WHITESPACE = re.compile(r"\s*")


def _command_starts(text: str):
    """Every offset where a command starts: the start, after `;` `&` `|` or a newline, after `{ `."""
    yield 0
    for pattern in (_SEPARATOR, _BRACE_GROUP):
        for match in pattern.finditer(text):
            yield match.end()


def _directive_from(text: str, pos: int, memo: dict) -> bool:
    """Whether `[keyword...] [prefix...] cd <arg>` starts at `pos` (after the start's whitespace).

    State 0 may still read compound keywords, state 1 (after a prefix) may not.
    """
    state = 0
    walked = []
    while True:
        key = (pos, state)
        if key in memo:
            found = memo[key]
            break
        walked.append(key)
        if _CD_WORD.match(text, pos):
            found = True
            break
        keyword = _COMPOUND_KEYWORD.match(text, pos) if state == 0 else None
        if keyword:
            pos = keyword.end()
            continue
        prefix = _RUNS_CD_PREFIX.match(text, pos)
        if prefix:
            pos, state = prefix.end(), 1
            continue
        found = False
        break
    for key in walked:
        memo[key] = found
    return found


def cd_outside_quotes(cmd: str) -> bool:
    """Return True iff a persisting directory change appears outside quoted text in `cmd`."""
    text = _squash_whitespace(_strip_quoted(cmd))
    memo: dict = {}
    return any(
        _directive_from(text, _SKIP_WHITESPACE.match(text, start).end(), memo)
        for start in _command_starts(text)
    )


_AGENT_TEAMS_ENV = "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"
# `git`, or a delete command by any name `block-unsafe-recursive-delete.py` knows, as a
# word anywhere in the command, quoted or not: a false match only keeps the block.
_READS_CALL_DIRECTORY = re.compile(
    r"(?<![\w.])(?:git|rm|rmdir|rd|del|erase|ri|remove-item)(?![\w-])", re.IGNORECASE
)


# Every `cd` word, quoted or not, and the one form of it a subagent may run: a single
# plain or simply-quoted target, then the end of that command.
_CD_ANYWHERE = re.compile(r"(?<![\w.-])cd(?![\w.-])")
_PLAIN_CD = re.compile(
    r"cd[ \t]+(?:(?P<quote>['\"])(?P<quoted>[\w./ +@-]+)(?P=quote)|(?P<bare>[\w./+@-]+))"
    r"(?=[ \t]*(?:$|[;&|)}\r\n]|\d*>))"
)


def _stays_below_cwd(command: str) -> bool:
    """Whether every `cd` in `command` names a relative directory with no `..` part.

    A whitelist: anything else (`/x`, `C:/x`, `~`, `$d`, `-`, no target, an escape,
    a glob) does not match `_PLAIN_CD` or fails the test below. A command naming
    `CDPATH` fails too: it makes `cd other-repo` search other directories.
    """
    if "CDPATH" in command:
        return False
    for word in _CD_ANYWHERE.finditer(command):
        plain = _PLAIN_CD.match(command, word.start())
        if not plain:
            return False
        target = plain.group("quoted") or plain.group("bare")
        if target.startswith(("/", "-")) or ".." in target.split("/"):
            return False
    return True


def subagent_may_cd(payload: dict, command: str) -> bool:
    """Whether the directive rule stands down for this call (see the module docstring)."""
    if payload.get("tool_name") != "Bash":
        return False
    agent_id = payload.get("agent_id")
    if not isinstance(agent_id, str) or not agent_id.strip():
        return False
    if os.environ.get(_AGENT_TEAMS_ENV, "").strip().lower() not in ("", "0", "false"):
        return False
    return _stays_below_cwd(command) and not _READS_CALL_DIRECTORY.search(command)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0  # malformed input — don't block
    tool_input = payload.get("tool_input", {}) if isinstance(payload, dict) else {}
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return 0
    readings = [command]
    try:
        second = reread(command)
    except NotRead:
        second = None  # nested too deep: `guard_parts` reports it, and the dispatcher asks
    if second:
        readings.append(second.level)  # not `inner`: a `cd` in a `$(...)` does not persist
    if any(map(shadows_cd, readings)):
        print(
            "blocked: this command redefines `cd` as a shell function or alias. "
            "Redefining a command that a guard hook polices disables the guard for "
            "the rest of the call — if `cd` is in your way, use absolute paths or "
            "pass the working dir to the inner tool. If the guard is genuinely wrong "
            "here, say so and let the user decide; do not route around it. "
            "(hook: block-cd-in-bash.py)",
            file=sys.stderr,
        )
        return 2
    # `command` came out of `payload`, so it is a dict here.
    if not any(map(cd_outside_quotes, readings)) or subagent_may_cd(payload, command):
        return 0
    print(
        "blocked: shell command contains `cd`; the working dir is already the "
        "project root and `cd` persists across calls, breaking subsequent commands. "
        "Use absolute paths or pass the working dir to the inner tool instead "
        "(`git -C <dir>` for git). (hook: block-cd-in-bash.py)",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
