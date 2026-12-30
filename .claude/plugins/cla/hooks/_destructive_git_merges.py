#!/usr/bin/env python3
r"""The merge rules of `ask-destructive-git.py`: a pull request merged through
`gh`'s own merge command or through `gh api`, and whether an `ALLOW_PR_MERGE=1`
prefix heads each merge.

Pure text: nothing here runs git or gh, and nothing reads the filesystem.
`warn-stacked-pr-merge.py` reads its `gh api` calls with the same patterns, so it
imports them from here.

A test that replaces `_API_READ_LIMIT` or `_API_READ_FLOOR` patches it HERE:
`_api_merges` looks both up in this module.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Loaded by path, like every hook: the sibling import below is made explicit
# rather than left to how the process happened to start.
_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from _shell_read import (  # noqa: E402
    _SEP, _command_words, _nested_word_end, _unquote, _word_end,
)

# `gh pr merge` — not destructive in the reset/force-push sense, but it is
# outward-facing and effectively irreversible: it publishes to a shared branch,
# can trigger deploys, and `--delete-branch` removes the source.
#
# It is here because AUTHORIZATION is the thing that fails, and a hook cannot
# read authorization. Observed twice in one session: two PRs merged that the
# user had asked to be *built*, not shipped — once by carrying a "merge and
# clean" instruction forward from an earlier, unrelated task. Both had to be
# reverted, one after review found it broken.
#
# So the prompt is unconditional rather than clever. When the merge IS
# authorized it costs a keystroke; when it is not, it is the only thing between
# an assumption and a shared branch. Unlike a rule stated in conversation, it
# survives compaction — which is exactly when the carry-forward mistake happens.
# Tokens between `gh` and `pr merge` are skipped so global options and their
# values match (`gh --repo owner/name pr merge`) — a value can contain `/`, so
# they are matched as generic tokens rather than a `[-\w]` word class, which
# missed exactly that shape.
#
# Separators are `_SEP` — horizontal whitespace, or a backslash line
# continuation — never a bare `\s`. `\s` matches a newline, so the skip walked
# across line breaks into an unrelated command and `gh auth status` + newline +
# `echo pr merge` fired. `_PUSH`/`_RESET` already exclude `\n` for this exact
# reason (see their comment above).
#
# But excluding the newline outright was ALSO wrong, and briefly shipped that
# way: `gh \`+newline+`pr merge` is an ordinary multi-line invocation and became
# a silent bypass. A continuation is a joined line, not a new command, so it is
# a separator; a bare newline is not.
#
# `_SEP` must be used at EVERY separator position, including between `pr` and
# `merge`. A first pass applied it to the `gh`→token and token→token positions
# and left the subcommand pair as `[ \t]`, which moved the identical bypass one
# token to the right — `gh pr \`+newline+`merge` was still silent. Same bug,
# different position, caught only by a review pass that re-probed the fix.
#
# The first `pr merge` after `gh` wins, with no lookahead. An earlier `(?!pr…)` guard was there to
# stop the skip running past the first `pr`, but taking the first match does that for free and
# the guard had its own bug: it could not skip a token that merely began with
# `pr`, so `gh --repo pr-tools/x pr merge` — and, after that was narrowed,
# `gh --repo pr pr merge` — were misses. Shortest-match-first handles both.
#
# The optional extension matches `gh.exe` / `gh.cmd`, ordinary spellings on
# this repo's primary platform, which bare `\bgh\s` missed entirely.
#
# `merge(?![\w-])` rather than `merge\b`: `\b` ends at a hyphen, so
# `gh pr merge-queue status` — a real, read-only subcommand — was prompting.
#
# Known misses, stated rather than implied: a shell alias, and a case variant
# (`GH pr merge` — PowerShell resolves commands case-insensitively). A regex
# cannot resolve an alias. Named here so the gap is a known limitation rather
# than a surprise. A merge through `gh api` is `_api_merges`, below.
# `_SEP` is defined once, above, and shared with `_PUSH`/`_RESET`. The
# extension group is case-folded: it exists because Windows is the primary
# platform, and that shell resolves `gh.EXE` as readily as `gh.exe`, so a
# case-sensitive group would have been the same inconsistency one more time.
#
# The escaped dot sits OUTSIDE the case-folding group deliberately. With it
# inside, the source text would contain a letter-colon-backslash run, which the
# conformance guard's Windows-drive-path scanner flags as a hardcoded developer
# path. Same match either way; this spelling avoids the false alarm.
_GH_NAME = r"\bgh(?:\.(?i:exe|cmd|bat|com|ps1))?"


class _GhPrMerge:
    """`gh`, any tokens, `pr merge`, found in linear time.

    As one lazy regex it walked the rest of the line again from every `gh` on it:
    22 s on an 84 KB `gh api gh api ...`, past the hook's timeout, which lets the
    call through. What one `gh` cannot reach, no later `gh` on the same run of
    tokens can, so a run is read once.
    """

    _HEAD = re.compile(_GH_NAME + _SEP)
    _RUN = re.compile(r"(?:[^\s&|;]+" + _SEP + r")*")
    _VERB = re.compile(r"(?<=[ \t\n])pr" + _SEP + r"merge(?![\w-])")

    def finditer(self, text: str):
        at = end = 0
        while (head := self._HEAD.search(text, at)) is not None:
            if head.end() > end:
                end = self._RUN.match(text, head.end()).end()
            # `merge` starts no later than `end`; one more character for its lookahead.
            verb = self._VERB.search(text, head.end(), end + len("merge") + 1)
            if verb is not None:
                yield head
            at = verb.end() if verb is not None else max(end, head.end())

    def search(self, text: str):
        return next(self.finditer(text), None)


_GH_PR_MERGE = _GhPrMerge()


# A merge through `gh api`: a `PUT` to one of three routes, or a GraphQL call of
# one of three mutations. Only `gh api` itself is found on the quote-stripped
# text; its words are then read from the raw text at the same offsets, because
# the route, the method and the query are usually quoted.
# `gh` takes options before `api` too, and PowerShell continues a line with a backtick.
# The option count is capped so that a long run of `gh -a` is not read again from each `gh`.
# One flat repeat: around `_SEP`, itself a repeat, a second one took exponential time.
_API_SEP = r"(?:[ \t]|\\\r?\n|`\r?\n)+"
_GH_API = re.compile(
    r"(" + _GH_NAME + r")" + _API_SEP + r"(?:-[^\s&|;]*" + _API_SEP + r"(?:[^\s&|;-][^\s&|;]*" + _API_SEP + r")??){0,6}"
    + r"api(?![\w-])"
)
_API_BLANKS = re.compile(_API_SEP[:-1] + "*")
_TICK = re.compile(r"(?<!\\)`")
_MAY_MERGE = re.compile(r"(?i)/merge|auto_?merge|mergePullRequest|enqueuePullRequest|\$'")
# The two halves of a merge as plain text, for a call that was read only in part.
_PUT_TEXT = re.compile(r"(?i)(?:-X|--method)[ \t=]*[\"']?PUT\b")
# The number may be joined in: `("repos/o/r/pulls/" + $n + "/merge")`.
_ROUTE_TEXT = re.compile(r"(?i)\bpulls/[^;\r\n]{1,200}?/(?:merge|ccr/auto_merge)\b")
# Quoting a word reader can lose its place in: a substitution, `$'...'`, an escaped
# quote, a `${...}` that is more than a name, and PowerShell's parentheses,
# here-strings and backtick escapes. A `(` a reader stopped at is one too.
_HARD_QUOTING = re.compile(r"[(]|\$['\"]|\\['\" \t]|\$\{\w+[^\w}]|@['\"]\r?\n|`(?!\r?\n)")
_QUOTING = re.compile(r"\$(?=\")|[\\\"'`\r\n]")
_ALL_EXPANSION = re.compile(r"\$|`(?!\r?\n)")
# A PowerShell here-string. Its text ends only at the closing mark, so an apostrophe in
# it is no quote. One left open runs to the end, so that the text is read once.
_PS_HERE_STRING = re.compile(r"@(['\"])[ \t]*(?=\r?\n).*?(?:\n\1@|\Z)", re.S)
_PS_ESCAPED_QUOTE = '`"'
_PS_CONTINUATION = re.compile(r"`(?=\r?\n)")
# How a merge route ends. Whatever comes before `pulls/` (a slash, a host, a
# variable for the repository) is the same merge. A variable may also hold everything
# up to the pull request's number or the `/merge` after it.
_API_MERGE_ENDS = ("/merge", "/merge-async", "/ccr/auto_merge")
_API_ROUTE_IN_VARIABLE = re.compile(
    r"\$(?:(?:env:)?\w+|\{[^}]*\}|\([^()]*\))(?:/(?:\d+|\$\w+|\$\{[^}]*\}))?/(?:merge|merge-async|ccr/auto_merge)"
)
_API_GRAPHQL = re.compile(r"(?i)(?:.*/)?graphql/*")
_GRAPHQL_MERGE_NAME = re.compile(r"\b(?:mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest)\b")
_GRAPHQL_MERGE = re.compile(_GRAPHQL_MERGE_NAME.pattern + r"\s*\(")
# A GraphQL string or comment: text the query sends, not a mutation it calls.
# Group 1 (a block string) or 2 is set on a string that never closes. It is matched all the same, so that the
# text is read once, and kept (`_graphql_code`).
_GRAPHQL_TEXT = re.compile(
    r'"""(?:[^"\\]|\\.|"(?!""))*(?:"""|(\\?\Z))|"(?:[^"\\\n]|\\.)*(?:"|((?=\n)|\\?\Z))|#[^\n]*', re.S
)
# `gh api`'s options that take a value. The one-letter flag that takes none is `-i`.
_API_VALUE_SHORT = "XfFHqtp"
_API_VALUE_LONG = frozenset({
    "--method", "--field", "--raw-field", "--header", "--input", "--jq", "--template",
    "--preview", "--cache", "--hostname",
})
# Characters read per command, as a multiple of its length: `gh api $(gh api $(...`
# would otherwise be walked once per level. Past it the call is taken for a merge that
# no prefix authorizes. The floor is for a short script of nested calls.
_API_READ_LIMIT = 4
_API_READ_FLOOR = 500_000


def _api_call(words: list[str]) -> tuple[list[str], str | None, list[str]]:
    """`(operands, method, field values)` of one `gh api` call's unquoted words.
    The method is the last one given, as `gh` reads it, or None."""
    operands: list[str] = []
    method: str | None = None
    fields: list[str] = []
    rest_of = iter(words)
    for word in rest_of:
        option, value = "", None
        if word == "--":
            operands += rest_of
            break
        if word.startswith("--"):
            option, eq, rest = word.partition("=")
            if option not in _API_VALUE_LONG:
                continue
            value = rest if eq else None
        elif word.startswith("-") and len(word) > 1:
            at = next((k for k, ch in enumerate(word) if k and ch in _API_VALUE_SHORT), None)
            if at is None:
                continue
            option = "-" + word[at]
            value = word[at + 1:] or None
            if value is not None and value[0] == "=":
                value = value[1:]
        else:
            operands.append(word)
            continue
        if value is None:
            value = next(rest_of, "")
        if option in ("-X", "--method"):
            method = value
        elif option in ("-f", "-F", "--field", "--raw-field"):
            fields.append(value)
    return operands, method, fields


def _expands(word: str) -> bool:
    """True when the shell fills in part of `word`, so its text is not what runs."""
    return "$" in word or "`" in word


def _is_merge_route(word: str) -> bool:
    route = word.rstrip("/").lower()
    if not route.endswith(_API_MERGE_ENDS):  # `${URL##*/}` holds a `#` that cuts nothing
        route = re.split(r"[?#]", route, maxsplit=1)[0].rstrip("/")
    if not route.endswith(_API_MERGE_ENDS):
        return False
    return "/pulls/" in "/" + route or _API_ROUTE_IN_VARIABLE.fullmatch(route) is not None


def _graphql_code(text: str) -> str:
    """`text` without its GraphQL strings and comments."""
    return _GRAPHQL_TEXT.sub(lambda m: " " if m.group(1) is None and m.group(2) is None else m.group(), text)


def _is_api_merge(words: list[str]) -> bool:
    operands, method, fields = _api_call(words)
    if any(_is_merge_route(o) for o in operands):
        if method is None:
            # A word that is all expansion may hold the method (`gh api $OPTS <route>`).
            return any(_ALL_EXPANSION.match(o) and not _is_merge_route(o) for o in operands)
        return method.strip().upper() == "PUT" or _expands(method)
    if any(_API_GRAPHQL.fullmatch(o) for o in operands):
        for field in fields:
            # The text is stripped first, so no pattern here has to read past a comment:
            # one that did took exponential time on a run of `#`.
            if field.startswith("query=") and _GRAPHQL_MERGE.search(_graphql_code(field)):
                return True
    return False


def _is_half_a_merge(words: list[str], rest: str) -> bool:
    """True when a call that reads as no merge names one half of it (a merge route,
    a `PUT` with no route, `graphql` with no query) or neither, and the text up to
    the next call holds the rest. The caller asks this only of a call whose quoting
    the word readers may have lost their place in, so that what follows went unread."""
    operands, method, fields = _api_call(words)
    if any(_API_GRAPHQL.fullmatch(o) for o in operands) and not any(f.startswith("query=") for f in fields):
        return _GRAPHQL_MERGE_NAME.search(rest) is not None
    routes = [o for o in operands if "/" in o]
    # With no method either, a call to something else (`gh api user`) was read well enough.
    unread = not routes if method is not None else operands in ([], ["api"])
    route_there = any(_is_merge_route(o) for o in routes) or (unread and _ROUTE_TEXT.search(rest) is not None)
    if not route_there:
        return False
    return _PUT_TEXT.search(rest) is not None if method is None else method.strip().upper() == "PUT"


def _query_from_command(words: list[str]) -> bool:
    """True when a GraphQL call's query comes from a command substitution."""
    operands, _, fields = _api_call(words)
    return any(_API_GRAPHQL.fullmatch(o) for o in operands) and any(
        f.startswith("query=") and ("$(" in f or "`" in f) for f in fields
    )


def _api_merges(command: str, scanned: str) -> list[int]:
    """Where each `gh api` call that merges a pull request, queues it or turns on
    its auto-merge starts in `command`, whose quote-stripped twin is `scanned`. A -1
    says the command was too long to read to its end.

    Known misses, stated rather than implied: a route that is wholly a variable
    (`gh api -X PUT "$ROUTE"`) or whose last part is one, a GraphQL query from
    a file, a variable or standard input, and `gh` or `api` typed inside quotes
    (`gh "api" ...`), as for `gh pr merge`. Asking on the first two would prompt
    on ordinary API calls."""
    found: list[int] = []
    if not _MAY_MERGE.search(command) and not _MAY_MERGE.search(_QUOTING.sub("", command)):
        return found  # no route or mutation to find, however long the script of calls
    left = max(_API_READ_LIMIT * len(command), _API_READ_FLOOR)
    # The command as PowerShell reads it, at the same offsets.
    ps = _PS_HERE_STRING.sub(lambda m: "'" + "x" * (len(m.group()) - 2) + "'", command)
    ps = _PS_CONTINUATION.sub(r"\\", ps)
    # Tried beside the other, not in its place: in a single-quoted string the backtick
    # escapes nothing.
    ps_escaped = ps.replace(_PS_ESCAPED_QUOTE, "xx")

    hard_quoting = _HARD_QUOTING.search(command) is not None

    def words_of(text: str, start: int, limit: int | None, word_end) -> tuple[list[str], int]:
        nonlocal left
        words, before = [], start
        for a, b in _command_words(text, start, limit, word_end):
            # Between two words stand only blanks and redirections, whose target is no operand.
            if "<" not in text[before:a] and ">" not in text[before:a]:
                words.append(_unquote(text[a:b]))
            before = b
        left -= before - start
        return words, before

    def merges_in(words: list[str], text: str, start: int, limit: int | None) -> bool:
        nonlocal left
        if left < 0 or _is_api_merge(words):
            return True
        if not _query_from_command(words):
            return False
        # Where the `$(...)` ends and which quotes are GraphQL's is not worth telling
        # apart, so a mutation's name anywhere after such a call asks.
        end = len(text) if limit is None else limit
        left -= end - start
        return left < 0 or _GRAPHQL_MERGE_NAME.search(text, start, end) is not None

    def reads_as_merge(text: str, start: int, limit: int | None = None) -> bool:
        # Read both ways: nested and `$'...'` quotes are clear to the second alone, and
        # some of PowerShell's, which it misreads, to the first.
        words, stop = words_of(text, start, limit, _word_end)
        if merges_in(words, text, start, limit):
            return True
        if not hard_quoting:
            return False
        nested, nested_stop = words_of(text, start, limit, _nested_word_end)
        if merges_in(nested, text, start, limit):
            return True
        # Past plain quoting alone, a reader is sure of where the call ends.
        # What stopped it, past blanks, counts as read.
        stopped = _API_BLANKS.match(text, max(stop, nested_stop)).end()
        if _HARD_QUOTING.search(text, start, stopped + 1) is None:
            return False
        rest = command[start:upto]
        return _is_half_a_merge(words, rest) or _is_half_a_merge(nested, rest)

    upto = len(command)
    tick = -1  # the next backtick; searched for again only once a call has passed it
    # Each call is read from its own name, even inside another call's words: skipping
    # one there once hid a real merge behind a call in backticks.
    calls = list(_GH_API.finditer(scanned))
    for k, m in enumerate(calls):
        start = m.end(1)
        upto = calls[k + 1].start() if k + 1 < len(calls) else len(command)
        if tick < start:
            next_tick = _TICK.search(command, start)
            tick = next_tick.start() if next_tick else len(command)
        # Every reading is tried. A backtick does not say whether the call stands inside
        # a span: an earlier stray one (a comment, PowerShell's `n) shifts the pairs, and
        # trusting them once cut a real merge short.
        merges = reads_as_merge(command, start) or (
            (tick < len(command) and reads_as_merge(command, start, tick))
            or (ps != command and reads_as_merge(ps, start))
            or (ps_escaped != ps and reads_as_merge(ps_escaped, start))
        )
        if merges:
            found.append(m.start())
        if left < 0:
            found.append(-1)  # what follows is unread, so nothing vouches for it
            break
    return found


# An inline `ALLOW_PR_MERGE=1` env-assignment prefix authorizes a merge only when it
# heads that merge's own simple command, where a shell actually treats it as an
# assignment for that command. What may sit between the start of the merge's
# segment and `gh`: the prefix, alone or among other `NAME=value` assignments.
_WS = r"(?:[ \t]|\\\r?\n)"  # a `\`-continued newline is still the same command
_MERGE_AUTH_HEAD = re.compile(
    r"\s*(?:[A-Za-z_]\w*=\S*" + _WS + r"+)*?ALLOW_PR_MERGE=1" + _WS + r"+(?:[A-Za-z_]\w*=\S*" + _WS + r"+)*"
)
_SEGMENT_SEPARATORS = "&|;\n({"


def _segment_start(scanned: str, end: int) -> int:
    """Index where the simple command containing position `end` begins: after the last
    separator before it, where a backslash-continued newline is not a separator."""
    for i in range(end - 1, -1, -1):
        if scanned[i] in _SEGMENT_SEPARATORS:
            continued = scanned[i] == "\n" and scanned[:i].rstrip("\r").endswith("\\")
            if not continued:
                return i + 1
    return 0


def _every_merge_is_authorized(scanned: str, command: str) -> bool:
    """True when every `gh pr merge` and every `gh api` merge in `command`, whose
    quote-stripped twin is `scanned`, is the command its own `ALLOW_PR_MERGE=1` prefix heads.

    The prefix authorizes the one simple command it is part of. Matching it anywhere let a
    later, unrelated segment authorize an earlier merge (`gh pr merge 27; ALLOW_PR_MERGE=1
    true`), and let one prefixed merge carry an unprefixed second one.
    """
    merges = [m.start() for m in _GH_PR_MERGE.finditer(scanned)] + _api_merges(command, scanned)
    if not merges:
        return False
    for at in merges:
        if at < 0:
            return False
        start = _segment_start(scanned, at)
        if not _MERGE_AUTH_HEAD.fullmatch(scanned[start:at]):
            return False
    return True
