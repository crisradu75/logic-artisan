#!/usr/bin/env python3
"""Add permission entries to the project's ``.claude/settings.local.json`` allowlist.

    python3 "${CLAUDE_PLUGIN_ROOT}/skills/save-permissions/scripts/merge_permissions.py" '<entry>' ['<entry>' ...]
    python3 "${CLAUDE_PLUGIN_ROOT}/skills/save-permissions/scripts/merge_permissions.py" < entries.txt
    python3 "${CLAUDE_PLUGIN_ROOT}/skills/save-permissions/scripts/merge_permissions.py" --list-dead

Run from the project root: the file is ``.claude/settings.local.json`` under the working
directory, and no other path can be named. The entries are the arguments, or, with no argument,
one entry per line on stdin; either way surrounding whitespace is trimmed from each entry, and
blank stdin lines are dropped.

WHAT IT DOES, in this order:
  1. Refuse every new entry of a form that can never match a tool call (``dead_reason``), naming
     each with the form or forms that match; nothing is written then (exit 3).
  2. Load the file. A missing file counts as ``{}``; a UTF-8 byte order mark is accepted.
  3. Create a missing ``permissions`` object and a missing ``allow`` list.
  4. Set-union ``allow`` with the new entries and sort by code point.
  5. Write the JSON (2-space indent, ASCII escapes, one trailing newline) to a new temporary file
     beside the original, then replace the original with it in one step (``os.replace``). The
     temporary file is removed if anything fails, so the original is either whole or replaced.
     A replaced file keeps the original's permission bits.
  6. Read the file back and check every new entry is in its ``permissions.allow``. A miss (a
     file that is gone counts as empty), or a file that no longer reads, exits 1 with a message
     starting ``written but not confirmed:``.

DEAD ENTRIES. ``dead_reason`` flags only the forms Claude Code's permissions documentation, or a
recorded headless test of Claude Code, shows never match or are skipped on load: a path rule on
``Write``, ``NotebookEdit``, ``MultiEdit``,
``Glob`` or ``Grep`` other than ``*``; an ``mcp__`` rule with parentheses; a tool-name wildcard not
anchored at ``mcp__<server>__``; a rule that does not end at its closing parenthesis; a
``WebFetch`` rule without ``domain:`` (``WebFetch(*)`` excepted); a ``WebSearch`` rule with a
specifier other than ``*`` (the tools reference names a bare ``WebSearch`` as the only form); and a
``Bash`` rule for a whole compound command, such as ``Bash(git add . && git commit -m x)``,
because Claude Code splits a command at ``&&``, ``||``, ``;``, ``|``, ``|&`` and ``&`` and matches
each subcommand on its own. It also flags ``Read`` or ``Edit`` with ``path:`` or ``file_path:``,
which their gitignore syntax reads as a folder literally named that. Two forms are flagged on a
test's evidence: ``Bash`` or ``Read`` written in another case, such as ``bash(ls)`` or a bare
``bash``, and a ``Bash`` or ``PowerShell`` rule on the ``command:`` parameter, such as
``Bash(command:rm *)``.

A form neither settles is not flagged, because a wrong flag would block a valid grant, which is
worse than a dead entry kept:
  * a compound ``Bash`` rule holding a wildcard, an expansion, a grouping, a redirect, a comment, a
    backslash, a line break, a quote left open, a shell keyword or a colon in its first word, whose
    reading by Claude Code is undocumented or may differ from this script's small tokenizer;
  * another tool's name in another case, such as ``edit(./x)``: only ``Bash`` and ``Read`` were
    tested;
  * ``Bash(command:*)`` and ``PowerShell(command:*)``: also the legacy prefix form for commands
    starting ``command``, whose reading is open.

A path rule with a drive letter, such as ``Read(C:\\...)`` or ``Read(C:/...)``, is live and not
flagged: a headless test matched both against a read of that folder. The skill still writes
``//c/...``, the form the docs show.

A rule for a subcommand led by a wrapper Claude Code strips, such as ``Bash(timeout 5 a)``, is
live: a headless test matched it against ``timeout 5 a``, so a compound suggestion keeps it whole.

``--list-dead`` (the one option besides ``-h``; it must be the only argument and names no file)
prints one line per dead entry already in ``permissions.allow``, or a line saying there is none,
and writes nothing. An entry starting with a dash is refused as a usage error, so a misplaced or
misspelt option is never saved as a permission. A junction at ``.claude/`` is refused like a
symbolic link.

It stops, writing nothing and leaving the file byte-identical, when the file is not UTF-8 or not
valid JSON, the top level is not an object, ``permissions`` is not an object, ``allow`` is not a
list or holds anything but strings, the file cannot be read, or the write fails. Every such
message starts ``stopped, nothing written:``. Every other setting in the file is kept; the whole
file is re-serialised, so its spacing may change.

SYMBOLIC LINKS. A symbolic link at ``.claude/`` or at the settings file is refused ("is a symbolic
link") and nothing is written through it or over it: replacing it would either write outside the
project or turn a link the user set up into a plain file. ``cla-setup``'s
``render_economy_rules.py`` follows the same rule for ``.claude/``, ``.claude/rules/`` and its file.

NAMED LIMITS, each the same as the inline snippets this replaced:
  * A read-only settings file is replaced on POSIX, where renaming over it needs only a writable
    folder; on Windows the replace fails and the script exits 1 with the file unchanged.
  * A hard-linked settings file is split: the project gets the new file, and every other name for
    the old one keeps the old content.
  * Nothing is fsynced: after a power loss the file is whole, but may be the old version.

This replaced two inline merge snippets (a Python one and a PowerShell one) that the skill told
the agent to copy; prose that must be copied exactly is fragile, and the guards lived twice.

EXIT CODES:
  0 = written and read back (stdout: how many entries were new, and the allowlist's size); with
      ``--list-dead``, the list was printed
  1 = stopped, nothing written (stderr says why); or, with ``written but not confirmed:``, the
      file was replaced but the read-back did not find every new entry
  2 = usage: no entry given, an entry that is empty once trimmed or starts with a dash (``-`` or
      any Unicode dash), stdin unreadable as UTF-8, or ``--list-dead`` or ``-h`` with another
      argument; nothing written
  3 = a new entry can never match (stderr names each, with the form or forms that match); nothing
      written

Output is UTF-8 whatever the console or pipe encoding, so a non-ASCII path prints as itself. A
character UTF-8 cannot encode, such as a lone surrogate, prints as a backslash escape such as
``\\ud800``; the escaped text matches no real path, so it is never copied into a rule.
"""

from __future__ import annotations

import json
import os
import re
import stat
import sys
import tempfile
import unicodedata
from pathlib import Path

SETTINGS = Path(".claude") / "settings.local.json"
STOPPED = "stopped, nothing written"
UNCONFIRMED = "written but not confirmed"
LIST_DEAD = "--list-dead"

# A path rule on these tools is accepted but never matched; the value is the tool whose rule does.
_PATH_RULE_USES = {"Write": "Edit", "NotebookEdit": "Edit", "MultiEdit": "Edit", "Glob": "Read", "Grep": "Read"}
# A spec that starts with a parameter name (``path:``, ``file_path:``, ``pattern:``), not a path.
# Two or more characters, so a drive letter such as ``C:`` is not one.
_PARAM_SPEC = re.compile(r"\s*[a-z_]{2,}\s*:")
# Read and Edit take a gitignore path, so these parameter names make the rule a path under a folder
# literally named ``path:`` or ``file_path:``. Bash's ``command:*`` is not here: an allow rule reads
# it as the legacy prefix form, which can match.
_PATH_PARAM = re.compile(r"\s*(file_path|path)\s*:")
# An allow rule may glob a tool name only after a literal, glob-free ``mcp__<server>__``.
_ANCHORED_MCP_GLOB = re.compile(r"mcp__[^*]+__")
# A Bash spec holding any of these is not judged as a compound command: a wildcard could absorb a
# quoted separator, and an expansion, grouping, redirect (``2>&1``), comment, escape or line break
# could make Claude Code read the line differently from this small tokenizer, or not split it.
_UNJUDGED_BASH = frozenset("*$`(){}<>#\\\n\r")
# A segment starting with one of these is part of a shell construct, not a simple command.
_SHELL_KEYWORDS = frozenset(
    "! [[ case coproc do done elif else esac fi for function if in select then time until while".split())
# Tool names a rule matches only in this exact case. Headless runs of Claude Code 2.1.353, with the
# same rule in this case as the control that matched, found ``read(//c/...)``, ``bash(touch x)``
# and a bare ``bash`` matching nothing. Other tools were not tested, so their names stay open.
_CASE_TESTED = ("Bash", "Read")
# A rule on the command parameter. The docs say Claude Code ignores ``Bash(command:rm *)``, in a
# passage on deny and ask rules; a headless allow run with ``Bash(command:touch *)`` matched nothing
# where ``Bash(touch probe.txt)`` matched. ``command:*`` is excluded (see the module docstring).
_COMMAND_PARAM = re.compile(r"\s*command\s*:")


class Stop(Exception):
    """A refusal: nothing was written."""


def _form_for(name: str) -> str:
    """The rule form that can match for tool ``name``, with placeholders, never itself dead."""
    name = _canonical(name) or name
    if not name.strip():
        return "<Tool>(<what to allow>)"
    if "*" in name and not _ANCHORED_MCP_GLOB.match(name):
        return "mcp__<server>__*"
    if name.startswith("mcp__"):
        return name
    if name in _PATH_RULE_USES:
        return f"{_PATH_RULE_USES[name]}(<path>)"
    if name in ("Read", "Edit"):
        return f"{name}(<path>)"
    if name == "WebFetch":
        return "WebFetch(domain:<host>)"
    if name == "WebSearch":
        return "WebSearch"
    return f"{name}(<what to allow>)"


def _canonical(name: str) -> str | None:
    """The tested tool name ``name`` spells in another case, else None."""
    return next((t for t in _CASE_TESTED if name != t and name.lower() == t.lower()), None)


def _instead(why: str, fixed: str) -> str:
    """``why``, then ``fixed`` as the form to use, or, when ``fixed`` is dead too, its own reason.

    The chained text never quotes ``fixed``, so the reason holds ``; use `` once, before the form.
    """
    inner = dead_reason(fixed)
    return f"{why}; use {fixed}" if inner is None else f"{why}, and {inner}"


def _compound_parts(spec: str) -> list[str] | None:
    """The subcommands of a Bash spec that is surely a compound command, else None.

    Only a plain list of two or more non-empty simple commands joined by ``&&``, ``||``, ``;``,
    ``|``, ``|&`` or ``&`` outside quotes counts; anything this cannot read with certainty is None,
    because a wrong answer would refuse a live rule.
    """
    # A first word holding a colon may be a parameter or the legacy prefix form (``git-lfs:x``),
    # whose allow-rule reading is open; ``command:`` is judged before this is called.
    if _UNJUDGED_BASH.intersection(spec) or re.match(r"\s*[^\s:]+:", spec):
        return None
    parts: list[str] = []
    start = i = 0
    quote = ""
    while i < len(spec):
        ch = spec[i]
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch in ";&|":
            parts.append(spec[start:i])
            # A two-character separator: &&, || or |&.
            i += 2 if spec[i:i + 2] in ("&&", "||", "|&") else 1
            start = i
            continue
        i += 1
    if quote:
        return None
    parts.append(spec[start:])
    parts = [p.strip() for p in parts]
    if len(parts) < 2 or not all(parts) or any(p.split()[0] in _SHELL_KEYWORDS for p in parts):
        return None
    return parts


def dead_reason(entry: str) -> str | None:
    """Return why ``entry`` can never match a tool call, with the form that does; else None."""
    if "(" in entry:
        name, _, spec = entry.partition("(")
        if not entry.endswith(")"):
            return f'Claude Code skips it on load: a rule must end at its closing ")"; use {_form_for(name)}'
        spec = spec[:-1]
    else:
        name, spec = entry, None
    if "*" in name and not _ANCHORED_MCP_GLOB.match(name):
        return "a tool-name wildcard is skipped unless it starts with mcp__<server>__; use mcp__<server>__* or the exact tool name"
    if name.startswith("mcp__") and spec is not None:
        return f"Claude Code skips an mcp__ rule with parentheses; use {name}"
    canon = _canonical(name)
    if canon:
        return _instead(f"a tool name matches only in its exact case, and {name} is not {canon}",
                        canon + entry[len(name):])
    if spec is None:
        return None
    if name in ("Bash", "PowerShell") and _COMMAND_PARAM.match(spec):
        rest = spec.split(":", 1)[1].strip()
        if rest != "*":
            return _instead("Claude Code ignores a rule on the command parameter",
                            f"{name}({rest or '<command>'})")
    if name in _PATH_RULE_USES and spec.strip() != "*":
        path = "<path>" if _PARAM_SPEC.match(spec) else spec
        return f"a {name}(path) rule never matches; use {_PATH_RULE_USES[name]}({path})"
    if name in ("Read", "Edit") and _PATH_PARAM.match(spec):
        return f"{name} takes a gitignore path, not a parameter name; use {name}(<path>), such as {name}(//abs/path/**)"
    if name == "WebFetch" and spec.strip() != "*" and not re.match(r"\s*domain\s*:", spec):
        return "a WebFetch rule matches only domain:<host>; use WebFetch(domain:<host>)"
    if name == "WebSearch" and spec.strip() != "*":
        return "a WebSearch rule takes no specifier; use WebSearch"
    if name == "Bash":
        parts = _compound_parts(spec)
        if parts:
            # A wrapper-led part (``timeout 5 a``) is kept whole: such a rule matched in a test.
            rules = " and ".join(f"Bash({p})" for p in parts)
            return f"Claude Code matches each subcommand of a compound command on its own, so a rule for the whole line never matches; use {rules}"
    return None


def _entries(argv: list[str]) -> list[str]:
    if argv:
        entries = [a.strip() for a in argv]
        if not all(entries):
            raise ValueError("an entry is empty")
        return _no_option(entries)
    if sys.stdin is None or sys.stdin.isatty():
        raise ValueError("give the new entries as arguments, or one per line on stdin")
    raw = sys.stdin.buffer.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"stdin is not UTF-8 ({exc})") from None
    entries = [line.strip() for line in text.splitlines() if line.strip()]
    if not entries:
        raise ValueError("no entry on stdin")
    return _no_option(entries)


def _starts_with_dash(e: str) -> bool:
    # A hyphen, a minus sign, or any Unicode dash (en dash, em dash...), which a pasted option can carry.
    return bool(e) and (e[0] in "-−" or unicodedata.category(e[0]) == "Pd")


def _no_option(entries: list[str]) -> list[str]:
    """Refuse an entry that starts with a dash: no permission rule does, so it is a misplaced option."""
    for e in entries:
        if _starts_with_dash(e):
            raise ValueError(f"{e!r} starts with a dash: it is not a permission, and {LIST_DEAD} must be the only argument")
    return entries


def _is_junction(path: Path) -> bool:
    """A Windows junction, which ``is_symlink`` does not report but which also points elsewhere."""
    is_junction = getattr(path, "is_junction", None)  # Python 3.12+
    if is_junction is not None:
        return is_junction()
    try:
        tag = getattr(os.lstat(path), "st_reparse_tag", 0)  # Windows only; 0 elsewhere
    except OSError:
        return False
    # Only a mount-point tag is a junction; other reparse points, such as cloud-sync placeholders,
    # are ordinary folders and must not be refused.
    return tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)


def _check_parent(p: Path) -> None:
    if p.parent.is_symlink():
        raise Stop(f"{p.parent} is a symbolic link")
    if _is_junction(p.parent):
        raise Stop(f"{p.parent} is a junction")
    if p.parent.exists() and not p.parent.is_dir():
        raise Stop(f"{p.parent} is not a directory")


def _load(p: Path) -> dict:
    if p.is_symlink():
        raise Stop(f"{p} is a symbolic link")
    if not p.exists():
        return {}
    if not p.is_file():
        raise Stop(f"{p} is not a regular file")
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise Stop(f"cannot read {p} ({exc})") from None
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except ValueError as exc:  # UnicodeDecodeError and JSONDecodeError both
        raise Stop(f"{p} is not valid JSON ({exc})") from None
    if not isinstance(data, dict):
        raise Stop(f"{p} does not hold a JSON object")
    return data


def _allow(data: dict, p: Path) -> list[str]:
    """Return ``permissions.allow`` (empty when absent), refusing a shape other than the expected one."""
    perms = data.get("permissions", {})
    if not isinstance(perms, dict):
        raise Stop(f"permissions in {p} is not an object")
    allow = perms.get("allow", [])
    if not isinstance(allow, list):
        raise Stop(f"permissions.allow in {p} is not a list")
    if not all(isinstance(e, str) for e in allow):
        raise Stop(f"permissions.allow in {p} holds an entry that is not a string")
    return allow


def merge(data: dict, new: list[str], p: Path) -> tuple[list[str], int]:
    """Return (the merged allowlist, how many entries were new). Mutates ``data``."""
    allow = _allow(data, p)
    merged = sorted(set(allow) | set(new))
    data.setdefault("permissions", {})["allow"] = merged
    return merged, len(set(new) - set(allow))


def _list_dead(p: Path) -> int:
    try:
        _check_parent(p)
        allow = _allow(_load(p), p)
    except (OSError, Stop) as exc:
        print(f"{STOPPED}: {exc}", file=sys.stderr)
        return 1
    dead = [(e, r) for e in allow for r in [dead_reason(e)] if r]
    for entry, reason in dead:
        print(f"dead: {entry} -- {reason}")
    if not dead:
        print(f"no dead entries in {p}")
    return 0


def _confirm(p: Path, new: list[str]) -> str | None:
    """Read the written file back; return why it does not hold every new entry, else None."""
    try:
        saved = set(_allow(_load(p), p))
    except (OSError, Stop) as exc:
        return f"the file no longer reads ({exc})"
    missing = [e for e in dict.fromkeys(new) if e not in saved]
    if missing:
        return f"{p} lacks {', '.join(missing)}"
    return None


def _mode_for(p: Path) -> int:
    try:
        return p.stat().st_mode & 0o7777
    except FileNotFoundError:
        umask = os.umask(0)
        os.umask(umask)
        return 0o666 & ~umask
    except OSError as exc:
        raise Stop(f"cannot read the permission bits of {p} ({exc})") from None


def write_atomic(p: Path, text: str) -> None:
    mode = _mode_for(p)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix="." + p.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text.encode("utf-8"))
        os.chmod(tmp, mode)
        os.replace(tmp, str(p))
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # An entry is printed back in messages and may be copied into a rule, so print it as UTF-8, not
    # in a Windows pipe's ANSI code page, which would escape a non-ASCII path. Escaping stays only as
    # the last resort against a traceback (a lone surrogate).
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    if argv[:1] in (["-h"], ["--help"]):
        if len(argv) > 1:
            print(f"usage error, nothing written: {argv[0]} takes no other argument", file=sys.stderr)
            return 2
        print(__doc__)
        return 0
    if argv[:1] == [LIST_DEAD]:
        if len(argv) > 1:
            print(f"usage error, nothing written: {LIST_DEAD} takes no entry", file=sys.stderr)
            return 2
        return _list_dead(SETTINGS)
    try:
        new = _entries(argv)
    except ValueError as exc:
        print(f"usage error, nothing written: {exc}", file=sys.stderr)
        return 2
    dead = [(e, r) for e in dict.fromkeys(new) for r in [dead_reason(e)] if r]
    if dead:
        lines = "".join(f"\n  {entry} -- {reason}" for entry, reason in dead)
        print(f"{STOPPED}: {len(dead)} new entr{'y' if len(dead) == 1 else 'ies'} can never match:{lines}",
              file=sys.stderr)
        return 3
    p = SETTINGS
    try:
        _check_parent(p)
        data = _load(p)
        merged, added = merge(data, new, p)
        try:
            p.parent.mkdir(exist_ok=True)
        except OSError as exc:
            raise Stop(f"cannot create {p.parent} ({exc})") from None
        try:
            write_atomic(p, json.dumps(data, indent=2) + "\n")
        except OSError as exc:
            raise Stop(f"could not write {p} ({exc})") from None
    except OSError as exc:  # a check above that touched the disk and failed
        print(f"{STOPPED}: {exc}", file=sys.stderr)
        return 1
    except Stop as exc:
        print(f"{STOPPED}: {exc}", file=sys.stderr)
        return 1
    problem = _confirm(p, new)
    if problem:
        print(f"{UNCONFIRMED}: {problem}", file=sys.stderr)
        return 1
    print(f"added {added} new permission(s); allowlist now has {len(merged)} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main())
