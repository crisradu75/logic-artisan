"""A second reading of a command whose quotes `strip_quoted_spans` pairs wrongly.

`strip_quoted_spans` pairs every `'` first and every `"` after, over the whole
text. An apostrophe the shell reads as plain text (`--body "It's ready"`, a
comment, a heredoc line, `\\'`, `$'it\\'s'`) then pairs with a quote further on
and blanks the commands between, so a merge or a force-push there was allowed
with no prompt. A `\\"` does the same to double quotes, and so does a string
inside a substitution inside a string (`"$(cd "$D" && git push -f)"`).

`reread` walks the text once, left to right, pairing quotes as the shell does,
and rewrites only the few quote characters that would leave the two passes out
of step AFTER the string they stand in. What it returns is read IN ADDITION to
the command, never instead of it: a shell this walk does not follow (cmd, or
PowerShell where a backslash escapes nothing) is still read as before, so a
prompt the first reading gives is never lost.

Known misses, each needing a later quote to pair with: a PowerShell `` `" ``
inside a string (in Bash that backtick opens a substitution), a PowerShell
`<# ... #>` comment, and a stray quote after a PowerShell string that ends in a
backslash (a folder path); in Bash, quotes of its own inside a backtick span or a
`${X:-"..."}` that sits in double quotes, a comment inside backticks, a heredoc
delimiter with a `$` or a line break in it, a heredoc line that ends in a
backslash before the closing word, `<<` in arithmetic when a later line holds
only its right side, a quote after a `case` pattern's `)`
in a `$(...)`, and the text after an unclosed quote.

Standard library only; imports `_shell_text` alone.
"""

from __future__ import annotations

import bisect
import functools
import re

from _shell_text import _blank_keeping_substitutions, _runs_an_interpreter, strip_quoted_spans


class NotRead(Exception):
    """The text nests past `_MAX_DEPTH`, so it was not read in full."""


# How deep `$(...)` inside double quotes, and scripts in heredocs, are read: each
# level reads its text again.
_MAX_DEPTH = 24
_CODE_STOP = re.compile(r"[\\'\"#()<\n@$]")
_DOUBLE_STOP = re.compile(r"\\|\"|\$\(")
_ANSI = re.compile(r"\$'(?:[^'\\]|\\.)*'", re.S)
_SINGLES = re.compile(r"'[^']*'")
_HERE_STRING = re.compile(r"@(['\"])[ \t]*\r?\n")
_OPERATOR = re.compile(
    r"""<<-?[ \t]*((?:'[^'\n]*'|"[^"\n]*"|\\[^\s]|[^\s;&|<>()'"\\`$])+)"""
)
_DELIMITER_QUOTING = re.compile(r"""['"\\]""")
_BEFORE_A_WORD = frozenset(" \t\r\n;&|(")
_IN_WORD = re.compile(r"(?<=\w)'(?=\w)")


class _Reader:
    """One walk over `text`; `out` holds its characters with the edits made."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.out = list(text)
        # What stands inside a string's `$(...)`: the `"` of the strings there, which
        # the plain passes would pair with the outer ones, and their text.
        self.inner_quotes: list[int] = []
        self.inner_data: list[int] = []
        self.closing: dict[tuple[bool, bool, str], list[tuple[int, int]]] | None = None
        self.no_here_string: set[str] = set()

    def code(self, i: int, end: int, nested: bool, depth: int) -> int:
        """Walk shell code from `i`; return where it stopped: past the `)` that
        closes a `$(...)` in double quotes (`nested`), or `end`. Code at any
        `depth` but 0 may stand inside a double-quoted string."""
        if depth > _MAX_DEPTH:
            raise NotRead
        text = self.text
        fresh = i  # a word may start here, whatever the character before it is
        glued = -1  # and none may here: right after a backslash escape
        openers: list[bool] = []  # for each open `(`, whether it stands inside a word
        heredocs: list[re.Match[str]] = []
        while True:
            m = _CODE_STOP.search(text, i, end)
            if m is None:
                return end
            i = m.start()
            ch = m.group()
            if ch == "\\":
                if i + 1 < end and text[i + 1] in "'\"":
                    self.out[i + 1] = "_"
                joins = text.startswith("\n", i + 1)  # a line continuation is no character
                if joins and (i == fresh or (i != glued and text[i - 1] in _BEFORE_A_WORD)):
                    i = fresh = i + 2
                else:
                    i = glued = i + 2
            elif ch == "'":
                i = text.find("'", i + 1, end) + 1 or end
            elif ch == '"':
                i = self.double(i, end, depth)
            elif ch == "$":
                ansi = _ANSI.match(text, i, end) if text.startswith("$'", i) else None
                if ansi:
                    self.level(i + 1, ansi.end(), i + 2, ansi.end() - 1)
                    i = ansi.end()
                else:
                    i = end if text.startswith("$'", i) else i + 1
            elif ch == "@":
                i = self.here_string(i, end)
            elif ch == "#":
                if i == fresh or (i != glued and text[i - 1] in _BEFORE_A_WORD):
                    stop = text.find("\n", i, end)
                    stop = end if stop < 0 else stop
                    if self.uneven(i, stop, depth):
                        self.blank(i + 1, stop, live=False)
                    i = stop
                else:
                    i += 1
            elif ch == "\n":
                i += 1
                if heredocs:
                    i = self.bodies(heredocs, i, end, depth, nested or any(openers))
                    heredocs = []
            elif ch == "<":
                if text.startswith("<<<", i):
                    i += 3
                    continue
                op = _OPERATOR.match(text, i, end)
                if op:
                    heredocs.append(op)
                i = op.end() if op else i + 1
            elif ch == "(":
                openers.append(not (i == fresh or text[i - 1] in _BEFORE_A_WORD))
                i += 1
            else:
                i += 1
                if openers:
                    if openers.pop():
                        continue
                elif nested:
                    return i
                fresh = i  # past a subshell or a `case` pattern

    def double(self, start: int, end: int, depth: int) -> int:
        """Walk the double-quoted string that opens at `start`."""
        i = start + 1
        data: list[int] = []
        while True:
            m = _DOUBLE_STOP.search(self.text, i, end)
            if m is None:
                return end
            data += range(i, m.start())
            i = m.end()
            if m.group() == "\\":
                data += (i - 1, i)
                i += 1
            elif m.group() == '"':
                if depth:
                    self.inner_quotes += (start, i - 1)
                    self.inner_data += data
                    for k in (start, i - 1, *data):
                        if self.text[k] not in "\r\n":
                            self.out[k] = "_"
                else:
                    self.level(start, i, start + 1, i - 1)
                return i
            else:
                i = self.code(i, end, True, depth + 1)

    def here_string(self, i: int, end: int) -> int:
        """Walk a PowerShell here-string (`@'`, lines, `'@`) that opens at `i`."""
        op = _HERE_STRING.match(self.text, i, end)
        if op is None or op.group(1) in self.no_here_string:
            return i + 1
        close = self.text.find("\n" + op.group(1) + "@", op.end() - 1, end)
        if close < 0:
            self.no_here_string.add(op.group(1))
            return i + 1
        self.level(i + 1, close + 2, op.end(), close + 1)
        return close + 3

    def bodies(self, heredocs: list[re.Match[str]], i: int, end: int, depth: int, inside: bool) -> int:
        """Walk the bodies of the `heredocs` opened on the line that ends at `i`;
        `inside` a `$(...)`, the closing word may have the `)` after it."""
        line = self.text[self.text.rfind("\n", 0, heredocs[0].start()) + 1 : i]
        runs = _runs_an_interpreter(line)
        for op in heredocs:
            word = _DELIMITER_QUOTING.sub("", op.group(1))
            close = self.closing_line(word, op.group().startswith("<<-"), inside, i, end)
            if close is None:
                continue  # `<<` that opens no heredoc, as in `1 << n`
            stop = close[0]
            if runs:
                self.code(i, stop, False, depth + 1)  # a script: its quotes are the shell's
            elif self.uneven(i, stop, depth):
                self.blank(i, stop, live=word == op.group(1))
            self.level(i, stop, i, stop)
            i = close[1]
        return i

    def closing_line(
        self, word: str, tabs: bool, inside: bool, i: int, end: int
    ) -> tuple[int, int] | None:
        """The first line in `[i, end)` that closes a heredoc named `word`: where
        the line starts and where the word on it ends. `tabs` (`<<-`) allows tabs
        before the word, and `inside` a `)` after it. The lines are indexed once, so
        a text full of `<<` stays linear."""
        if self.closing is None:
            self.closing = {}
            at = 0
            for line in self.text.split("\n"):
                name = line.lstrip("\t")
                for stripped, text in ((False, line), (True, name)):
                    for paren, key in ((False, text.rstrip("\r")), (True, text.partition(")")[0].rstrip(" \t"))):
                        if not paren or ")" in text:
                            stop = at + len(line) - len(text) + len(key)
                            self.closing.setdefault((stripped, paren, key), []).append((at, stop))
                at += len(line) + 1
        found = []
        for paren in (False, True) if inside else (False,):
            lines = self.closing.get((tabs, paren, word), [])
            k = bisect.bisect_left(lines, (i, 0))
            if k < len(lines) and lines[k][1] <= end:
                found.append(lines[k])
        return min(found) if found else None

    def blank(self, a: int, b: int, live: bool) -> None:
        """Blank text the shell does not run, keeping line breaks, and, with
        `live` (an unquoted heredoc), the substitutions it does run."""
        kept = _blank_keeping_substitutions(self.text[a:b]) if live else "#" * (b - a)
        for k, ch in enumerate(kept, a):
            if ch == "#" and self.text[k] not in "\r\n":
                self.out[k] = "_"

    def uneven(self, a: int, b: int, depth: int) -> bool:
        """True when quotes in `[a, b)` would pair with one outside it: an odd one,
        or any `"` where the text may stand inside a double-quoted string."""
        rest = _SINGLES.sub("", "".join(self.out[a:b]))
        doubles = rest.count('"')
        return "'" in rest or doubles % 2 == 1 or (depth > 0 and doubles > 0)

    def level(self, a: int, b: int, low: int, high: int) -> None:
        """Make `[a, b)` hold only quotes that pair inside it, by rewriting at
        most one `'` and one `"` in `[low, high)`."""
        span = "".join(self.out[a:b])
        if span.count("'") % 2:
            at = _IN_WORD.search(span, low - a, high - a)
            k = at.start() if at else span.rfind("'", low - a, high - a)
            if k < 0:
                return
            self.out[a + k] = "_"
            span = span[:k] + "_" + span[k + 1 :]
        rest = _SINGLES.sub(lambda m: "_" * len(m.group()), span)
        if rest.count('"') % 2:
            k = rest.find('\\"', low - a, high - a)
            k = k + 1 if k >= 0 else rest.rfind('"', low - a, high - a)
            if k >= 0:
                self.out[a + k] = "_"


@functools.lru_cache(maxsize=8)
def reread(text: str) -> tuple[str, str] | None:
    """`text` with the quotes that mislead `strip_quoted_spans` rewritten, and
    that text quote-stripped, both the length of `text`; None when it would show
    a guard nothing the plain reading does not. Raises `NotRead` when it nests too deep."""
    if "'" not in text and '"' not in text:
        return None
    reader = _Reader(text)
    reader.code(0, len(text), False, 0)
    level = "".join(reader.out)
    if level == text:
        return None
    stripped = list(strip_quoted_spans(level))
    for k in reader.inner_data:
        if text[k] not in "\r\n":
            stripped[k] = "#"
    for k in reader.inner_quotes:
        stripped[k] = '"'
    scanned = "".join(stripped)
    before = strip_quoted_spans(text)
    if all(a == b or c != d for a, b, c, d in zip(before, scanned, text, level)):
        return None  # the two differ only where a character was rewritten
    return level, scanned
