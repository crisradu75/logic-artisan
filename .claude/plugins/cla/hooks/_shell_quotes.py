"""A second reading of a command whose quotes `strip_quoted_spans` pairs wrongly.

`strip_quoted_spans` pairs every `'` first and every `"` after, over the whole
text. An apostrophe the shell reads as plain text (`--body "It's ready"`, a
comment, a heredoc line, `\\'`, `$'it\\'s'`) then pairs with a quote further on
and blanks the commands between, so a merge or a force-push there was allowed
with no prompt. A `\\"` does the same to double quotes, and so does a string
inside a substitution inside a string (`"$(cd "$D" && git push -f)"`).

`reread` walks the text once, left to right, pairing quotes as the shell does. It
gives the quote-stripped twin directly (`Reading.scanned`), and two texts for the
guards that strip or parse quotes themselves: the command with the few quote
characters rewritten that would leave the two passes out of step after the string
they stand in (`level`), and the code of the substitutions those passes misread
(`inner`). All of it is read IN ADDITION to the command, never instead
of it: a shell this walk does not follow (cmd, or PowerShell where a backslash
escapes nothing) is still read as before, so a prompt the first reading gives is
never lost.

Known misses, each needing a later quote to pair with: a PowerShell `` `" ``
inside a string (in Bash that backtick opens a substitution), a PowerShell
`<# ... #>` comment, and a stray quote after a PowerShell string that ends in a
backslash (a folder path); in Bash, a `${X:-"..."}` that sits in double quotes, a
heredoc delimiter with a `$` or a line break in it, a heredoc line that ends in a
backslash before the closing word, `<<` in arithmetic when a later line holds
only its right side, a script a shell gets from a heredoc it is not on the line
of (`(cat <<E ...) | bash`, a file saved and then run), a shell on that line whose
name is quoted (`"$SHELL" <<E`), sits in a group behind the pipe
(`cat <<E | (true && bash)`) or has a `&&`, `||` or `;` in a `$(...)` between it and
the `<<`, a quote after a `case` pattern's `)` in a `$(...)`, and the
text after an unclosed quote.

Standard library only; imports `_shell_text` alone.
"""

from __future__ import annotations

import bisect
import functools
import re
from typing import NamedTuple

from _shell_text import strip_quoted_spans


class NotRead(Exception):
    """The text nests past `_MAX_DEPTH`, or its heredocs cost past `_MAX_COPIED`,
    so it was not read in full."""


class Reading(NamedTuple):
    """What `reread` gives; the module docstring says what each is. `scanned` and
    `level` have the length of the text read, and `inner` may be empty."""

    scanned: str
    level: str
    inner: str


# How deep `$(...)` inside double quotes, and scripts in heredocs, are read: each
# level reads its text again.
_MAX_DEPTH = 24
_CODE_STOP = re.compile(r"[\\'\"#()<\n@$`]")
_TEXT_STOP = re.compile(r"\\|\"|`|\$\(")
_TICK = re.compile(r"\\.|`", re.S)
_ANSI = re.compile(r"\$'(?:[^'\\]|\\.)*'", re.S)
_SINGLES = re.compile(r"'[^']*'")
_HERE_STRING = re.compile(r"@(['\"])[ \t]*\r?\n")
_OPERATOR = re.compile(
    r"""<<-?[ \t]*((?:'[^'\n]*'|"[^"\n]*"|\\[^\s]|[^\s;&|<>()'"\\`$])+)"""
)
_QUOTED_PART = re.compile(r"'[^']*'|\"[^\"]*\"")
_DELIMITER_QUOTING = re.compile(r"""['"\\]""")
# A shell as a whole unquoted word of the command, or as the last part of a path: a
# heredoc on that command is a script, whatever runs the shell (`sudo`, `docker exec`,
# `wsl`). A shell's name inside a title or a file name is not. Another interpreter's
# source has quotes of its own, so it is read as text.
_RUNS_A_SHELL = re.compile(
    r"(?i)(?<![\w.~$-])(?:bash|sh|zsh|dash|ksh|mksh|ash|fish|csh|tcsh|su|ssh|eval|pwsh|powershell|cmd|iex)"
    r"(?:\.exe)?(?![\w./\\:=-])|\$\{?(?:SHELL|BASH|0)\b"
    r"|(?<![\w./-])(?:\.|source)[ \t]+(?:/dev/|<\()"
    r"|\bsudo[ \t]+(?:-[ugh][ \t]+\S{1,80}[ \t]+|-\w{1,20}[ \t]+){0,5}-\w{0,9}[si]"
)
# `bash -c "cd x && $(cat <<E`, and `eval "...`: the string is still open, so its `&&` ends nothing.
_OPEN_SCRIPT = re.compile(r"(?:[ \t]-\w{0,9}c|\beval)[ \t]+\"[^\"]*\Z")
_QUOTED = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")
_SEPARATOR = re.compile(r";|&&|\|\||(?<![<>&|])&(?![>&])")
_CLOSES_A_GROUP = re.compile(r"[ \t]*(?:[})]|(?:fi|done|esac)\b)")
# What a shell removes the backslash of when it passes an unquoted heredoc on.
_PASSED_ON = re.compile(r"\\(?=[$`\\])")
# Characters read again for heredocs in one command: past it, many heredocs would
# outlast the time a hook has, and a hook that runs out of time allows the command.
_MAX_COPIED = 50_000_000
_NOT_A_LINE_BREAK = re.compile(r"[^\r\n]")
_BEFORE_A_WORD = frozenset(" \t\r\n;&|(")
_IN_WORD = re.compile(r"(?<=\w)'(?=\w)")


class _Reader:
    """One walk over `text`. `scanned` holds its characters with every text the
    shell does not run blanked; `out` holds them with the quotes levelled; `spans`
    the code of each substitution that stands in a string or a heredoc."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.scanned = list(text)
        self.out = list(text)
        self.spans: list[tuple[int, int]] = []
        self.prose: list[tuple[int, int]] = []  # comments and heredoc text
        self.closing: dict[tuple[bool, bool, str], list[tuple[int, int]]] | None = None
        self.copied = 0
        self.no_here_string: set[str] = set()
        self.no_tick = False

    def code(self, i: int, end: int, nested: bool, depth: int) -> int:
        """Walk shell code from `i`; return where it stopped: past the `)` that
        closes a `$(...)` in a text (`nested`), or `end`."""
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
                    self.out[i + 1] = self.scanned[i + 1] = "_"
                joins = text.startswith("\n", i + 1)  # a line continuation is no character
                if joins and (i == fresh or (i != glued and text[i - 1] in _BEFORE_A_WORD)):
                    i = fresh = i + 2
                else:
                    i = glued = i + 2
            elif ch == "'":
                close = text.find("'", i + 1, end)
                if close < 0:
                    return end
                self.data(i + 1, close)
                i = close + 1
            elif ch == '"':
                start = i
                i = self.string(i + 1, end, depth)
                if i < 0:
                    return end
                self.level(start, i, start + 1, i - 1)
            elif ch == "$":
                if text.startswith("$'", i):
                    ansi = _ANSI.match(text, i, end)
                    if ansi is None:
                        return end
                    self.data(i + 2, ansi.end() - 1)
                    self.level(i + 1, ansi.end(), i + 2, ansi.end() - 1)
                    i = ansi.end()
                else:
                    i += 1
            elif ch == "@":
                i = self.here_string(i, end, depth)
            elif ch == "`":
                # At a line's end it is PowerShell's line continuation.
                close = -1 if text[i + 1 : i + 2] in ("", "\r", "\n") else self.tick(i + 1, end)
                if close >= 0:
                    self.code(i + 1, close, False, depth + 1)
                    i = close
                i += 1
            elif ch == "#":
                if i == fresh or (i != glued and text[i - 1] in _BEFORE_A_WORD):
                    stop = text.find("\n", i, end)
                    stop = end if stop < 0 else stop
                    self.lines(i + 1, stop)
                    if self.uneven(i, stop):
                        self.out[i + 1 : stop] = _NOT_A_LINE_BREAK.sub("_", text[i + 1 : stop])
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
                i += 1
                if op:
                    heredocs.append(op)
                    i = op.end()
                    for part in _QUOTED_PART.finditer(text, op.start(1), i):
                        self.data(part.start() + 1, part.end() - 1)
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

    def tick(self, i: int, end: int) -> int:
        """The offset of the next live backtick in `[i, end)`, or -1."""
        if self.no_tick:
            return -1
        for m in _TICK.finditer(self.text, i, end):
            if m.group() == "`":
                return m.start()
        self.no_tick = end == len(self.text)
        return -1

    def string(self, i: int, end: int, depth: int, quoted: bool = True) -> int:
        """Walk text the shell expands but does not run, from `i`: a double-quoted
        string, or, not `quoted`, the body of an unquoted heredoc. Its substitutions
        are code. Return past the closing quote, `end` for a body, or -1 for a
        string left open, which stays visible."""
        blanks: list[tuple[int, int]] = []
        at = i
        while True:
            m = _TEXT_STOP.search(self.text, i, end)
            if m is None:
                if quoted:
                    return -1
                blanks.append((at, end))
                break
            i = m.end()
            ch = m.group()
            if ch == "\\":
                i = min(i + 1, end)
            elif ch == '"':
                if quoted:
                    blanks.append((at, i - 1))
                    break
            else:
                close = self.tick(i, end) if ch == "`" else i
                if close < 0:
                    continue
                blanks.append((at, m.start()))
                if ch == "`":
                    self.code(i, close, False, depth + 1)
                else:
                    close = self.code(i, end, True, depth + 1) - 1
                self.spans.append((m.end(), close))
                i = at = close + 1
        for a, b in blanks:
            if quoted:
                self.data(a, b)
            else:
                self.lines(a, b)
        return i if quoted else end

    def here_string(self, i: int, end: int, depth: int) -> int:
        """Walk a PowerShell here-string (`@'`, lines, `'@`) that opens at `i`."""
        op = _HERE_STRING.match(self.text, i, end)
        if op is None or op.group(1) in self.no_here_string:
            return i + 1
        close = self.text.find("\n" + op.group(1) + "@", op.end() - 1, end)
        if close < 0:
            self.no_here_string.add(op.group(1))
            return i + 1
        if op.group(1) == "'":
            self.lines(op.end(), close + 1)
        else:
            self.string(op.end(), max(op.end(), close + 1), depth, quoted=False)
        self.level(i + 1, close + 2, op.end(), close + 1)
        return close + 3

    def bodies(self, heredocs: list[re.Match[str]], i: int, end: int, depth: int, inside: bool) -> int:
        """Walk the bodies of the `heredocs` opened on the line that ends at `i`;
        `inside` a `$(...)`, the closing word may have the `)` after it."""
        line = self.text.rfind("\n", 0, heredocs[0].start()) + 1
        while line > 1 and self.text[line - 2] == "\\":  # a line continuation
            line = self.text.rfind("\n", 0, line - 1) + 1
        at = heredocs[0].start()
        self.spend(40 * (i - line))  # searched, which costs more than a copy
        ahead = "".join(self.scanned[line:at]).replace("\\\n", "  ")
        cut = max((m.end() for m in _SEPARATOR.finditer(ahead)), default=0)
        if not _CLOSES_A_GROUP.match(ahead, cut) and not _OPEN_SCRIPT.search(self.text, line, at):
            ahead = ahead[cut:]
        behind = _SEPARATOR.split(_QUOTED.sub("''", self.text[at:i]), maxsplit=1)[0]
        runs = _RUNS_A_SHELL.search(ahead + behind) is not None
        for op in heredocs:
            word = _DELIMITER_QUOTING.sub("", op.group(1))
            close = self.closing_line(word, op.group().startswith("<<-"), inside, i, end)
            if close is None:
                continue  # `<<` that opens no heredoc, as in `1 << n`
            stop = close[0]
            expanded: list[tuple[int, int, list[str]]] = []
            if word != op.group(1):
                self.lines(i, stop)
            elif not runs or depth < 2:  # deeper, reading each script twice adds up
                first = len(self.spans)
                self.string(i, stop, depth, quoted=False)
                expanded = [(a, b, self.scanned[a:b]) for a, b in self.spans[first:]]
            if runs:
                # A script: its quotes are the shell's, except where the shell that
                # reads the heredoc has already run a substitution.
                text = self.text
                self.scanned[i:stop] = text[i:stop]
                if word == op.group(1) and _PASSED_ON.search(text, i, stop):
                    self.spend(len(text))
                    script = _PASSED_ON.sub("_", text[i:stop])
                    self.text = text[:i] + script + text[stop:]
                self.code(i, stop, False, depth + 1)
                self.text = text
                for a, b, read in expanded:
                    self.scanned[a:b] = read
            if not runs and self.uneven(i, stop):
                # What the walk left visible is the code of its substitutions.
                self.out[i:stop] = [
                    "_" if a == "#" and b not in "\r\n" else a
                    for a, b in zip(self.scanned[i:stop], self.text[i:stop])
                ]
            self.level(i, stop, i, stop)
            i = close[1]
        return i

    def spend(self, characters: int) -> None:
        """Count text read again for a heredoc, and give up past the limit."""
        self.copied += characters
        if self.copied > _MAX_COPIED:
            raise NotRead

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

    def data(self, a: int, b: int) -> None:
        """Blank a string's text."""
        self.scanned[a:b] = "#" * (b - a)

    def lines(self, a: int, b: int) -> None:
        """Blank a comment or a heredoc's text, keeping its line breaks."""
        self.prose.append((a, b))
        self.scanned[a:b] = _NOT_A_LINE_BREAK.sub("#", self.text[a:b])

    def uneven(self, a: int, b: int) -> bool:
        """True when a quote in `[a, b)` would pair with one outside it."""
        rest = _SINGLES.sub("", "".join(self.out[a:b]))
        return "'" in rest or rest.count('"') % 2 == 1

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
def reread(text: str) -> Reading | None:
    """The second reading of `text`, or None when the plain one already pairs its
    quotes as the shell does. Raises `NotRead` when it nests too deep."""
    if "'" not in text and '"' not in text:
        return None
    reader = _Reader(text)
    reader.code(0, len(text), False, 0)
    scanned = "".join(reader.scanned)
    before = strip_quoted_spans(text)
    # A comment or a heredoc body is blanked here and not in the plain reading, so
    # what counts is text it hides, or a string it splits.
    if all(a == b or (b == "#" and c == a) for a, b, c in zip(before, scanned, text)) and (
        before.count('"') == scanned.count('"')
    ):
        return None
    level = "".join(reader.out)
    # The plain reading of `inner` would see the prose in it, so that is left out.
    code = list(level)
    for a, b in reader.prose:
        code[a:b] = _NOT_A_LINE_BREAK.sub("_", text[a:b])
    inner = "\n\n".join(
        "".join(code[a:b]) for a, b in reader.spans if before[a:b] != scanned[a:b]
    )
    return Reading(scanned, level, inner)
