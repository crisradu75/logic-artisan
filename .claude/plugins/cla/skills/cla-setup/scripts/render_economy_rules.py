#!/usr/bin/env python3
"""Write a repo's two economy rules files, for /cla:cla-setup item 7a.

    python3 "${CLAUDE_PLUGIN_ROOT}/skills/cla-setup/scripts/render_economy_rules.py" --root "$ROOT"

THE FILES. ``.claude/rules/cla-economy.md`` loads into every session and subagent, so it is short
and points at ``.claude/cla-orchestration.md``, which sits outside ``.claude/rules/`` so that
nothing loads it until an agent reads it.

THE TEXT. The first is ``skills/_shared/references/economy-rules-file.md`` as it stands. The second
is ``orchestration-rules-file.md`` (the frame, same folder) with two sources inlined, each at the
line that holds its include marker alone: ``orchestration-economy.md`` whole at
``<!-- include: cost-rules -->``, and the lines of ``model-routing.md`` strictly between its
``<!-- economy-rules-file:review-sizing:begin -->`` and ``...:end -->`` lines at
``<!-- include: review-sizing -->``. The sources are read from this script's own plugin tree, so
the plugin root is never typed. Every carriage return is dropped from each source, trailing
newlines are dropped from each source and from the result, and each file ends with one newline:
a CRLF checkout and an LF one write the same bytes.

CHECKS BEFORE WRITING, each a ``NOT written`` refusal. All run for both files before either is
written, so a check that fails for one leaves both as they were:
  * every source is present and not empty (after dropping carriage returns and trailing newlines);
  * the begin and end lines each occur exactly once in ``model-routing.md``, begin first, with at
    least one non-blank line between them;
  * each include marker is alone on exactly one line of ``orchestration-rules-file.md``, which holds
    no other ``<!--`` line, and ``economy-rules-file.md`` holds none;
  * ``--root`` is a directory, and each file, when present, is a readable regular file (a folder
    there is not the file the plugin owns, so it is left alone rather than replaced).

SYMBOLIC LINKS. A symbolic link at ``.claude/``, at ``.claude/rules/`` or at either file is refused
("is a symbolic link") and nothing is written through it or over it, before any folder is made:
writing through one could land outside the repo, and replacing one turns a link the user set up
into a plain file. A ``.claude/`` or ``.claude/rules/`` that resolves anywhere but its own place
in the repo (a Windows junction, which is not a symbolic link to ``is_symlink()``) is refused the
same way. ``save-permissions``'s ``merge_permissions.py`` follows the same rule for
``.claude/`` and its settings file.

THE WRITE. An existing file whose bytes, with carriage returns dropped, equal the text is left
alone (``unchanged``). Otherwise the text goes to a new, uniquely named temporary file in the
file's own folder, which then replaces the file in one step (``os.replace``); on any failure the
temporary file is removed and an existing file is left whole. A replaced file keeps its
permission bits. A hand edit is replaced: the plugin owns both files whole. The orchestration file
is written first, and when that fails the rules file is left as it was, so a fresh rules file never
points at a file this run could not write.

NAMED LIMITS:
  * The two writes are not one step: when the orchestration file is written and the rules file then
    fails, the new orchestration file stays, and the exit code is 1.
  * A read-only file is replaced on POSIX, where renaming over it needs only a writable folder;
    on Windows the replace fails and the script exits 1 with the file unchanged.
  * A hard-linked file is split: the repo gets the new file, and every other name for the old one
    keeps the old content.
  * Nothing is fsynced: after a power loss each file is whole, but may be the old version.

OUTPUT on stdout, one line per file (two for ``replaced``), ``.claude/rules/cla-economy.md`` first,
the same words the skill reports:
  ``<file>: created`` | ``replaced`` (+ a line saying local edits were overwritten) |
  ``unchanged`` | ``NOT written, <reason>``
  A file left alone only because the other could not be written says so:
  ``<file>: NOT written, left as it was because <other file> cannot be written``

EXIT CODES:
  0 = each file created, replaced or unchanged
  1 = at least one file NOT written: a check failed or a write failed; that file is as it was
  2 = usage (a bad or missing argument); nothing written
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

REF = Path(__file__).resolve().parents[2] / "_shared" / "references"
RULES = Path(".claude") / "rules" / "cla-economy.md"
LABEL = ".claude/rules/cla-economy.md"
ORCHESTRATION = Path(".claude") / "cla-orchestration.md"
ORCHESTRATION_LABEL = ".claude/cla-orchestration.md"
BEGIN = b"<!-- economy-rules-file:review-sizing:begin -->"
END = b"<!-- economy-rules-file:review-sizing:end -->"
INC_COST = b"<!-- include: cost-rules -->"
INC_SIZING = b"<!-- include: review-sizing -->"


class NotWritten(Exception):
    pass


def _read(path: Path) -> bytes:
    """A source with every CR dropped and trailing newlines stripped (bash's ``$(tr -d '\\r' < f)``)."""
    try:
        data = path.read_bytes()
    except OSError:
        return b""
    return data.replace(b"\r", b"").rstrip(b"\n")


def _lines(text: bytes) -> list[bytes]:
    return text.split(b"\n")


def render(ref: Path = REF) -> bytes:
    """The text of ``.claude/rules/cla-economy.md``."""
    text = _read(ref / "economy-rules-file.md")
    if not text:
        raise NotWritten(f"a source is missing or empty under {ref.as_posix()}")
    if b"<!--" in text:
        raise NotWritten("economy-rules-file.md must hold no comment")
    return text + b"\n"


def render_orchestration(ref: Path = REF) -> bytes:
    """The text of ``.claude/cla-orchestration.md``."""
    frame = _read(ref / "orchestration-rules-file.md")
    cost = _read(ref / "orchestration-economy.md")
    model = _read(ref / "model-routing.md")
    if not frame or not cost or not model:
        raise NotWritten(f"a source is missing or empty under {ref.as_posix()}")
    mlines = _lines(model)
    if mlines.count(BEGIN) != 1 or mlines.count(END) != 1:
        raise NotWritten("model-routing.md must hold the review-sizing begin and end comments exactly once each")
    lb, le = mlines.index(BEGIN), mlines.index(END)
    if lb >= le:
        raise NotWritten("model-routing.md has the review-sizing end comment before the begin comment")
    sizing = b"\n".join(mlines[lb + 1:le]).rstrip(b"\n")
    if not sizing:
        raise NotWritten("the review-sizing span in model-routing.md is empty")
    flines = _lines(frame)
    if (flines.count(INC_COST) != 1 or flines.count(INC_SIZING) != 1
            or sum(b"<!--" in line for line in flines) != 2):
        raise NotWritten("orchestration-rules-file.md must hold each include marker alone on a line exactly once, and no other comment")
    out = []
    for line in flines:
        out.append(cost if line == INC_COST else sizing if line == INC_SIZING else line)
    # Every part was stripped of trailing newlines, so the text ends on a non-empty line.
    return b"\n".join(out) + b"\n"


# Every file this script owns, in the order it reports them; setup_stamp.py compares each.
FILES = ((RULES, LABEL, render), (ORCHESTRATION, ORCHESTRATION_LABEL, render_orchestration))


def _mode_for(path: Path, label: str) -> int:
    try:
        return path.stat().st_mode & 0o7777
    except (FileNotFoundError, NotADirectoryError):
        umask = os.umask(0)
        os.umask(umask)
        return 0o666 & ~umask
    except OSError as exc:
        raise NotWritten(f"cannot read the permission bits of {label} ({exc})") from None


def _replace(target: Path, text: bytes, mode: int) -> None:
    try:
        fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix="." + target.name + ".", suffix=".tmp")
    except OSError as exc:
        raise NotWritten(f"cannot write a temporary file in {target.parent.as_posix()} ({exc})") from None
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, str(target))
    except BaseException as exc:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        if isinstance(exc, OSError):
            raise NotWritten(f"cannot move the new text into place ({exc})") from None
        raise


def _check_folders(root: Path) -> None:
    """Refuse a linked folder. Runs before any mkdir, so no folder is made through a link."""
    rules_dir = root / RULES.parent
    real_root = os.path.realpath(root)
    for link, name in ((rules_dir.parent, ".claude"), (rules_dir, ".claude/rules")):
        if link.is_symlink():
            raise NotWritten(f"{name} is a symbolic link; left as it is")
        # A Windows junction is not a symbolic link to is_symlink(); refuse a folder that resolves
        # anywhere but its own place in the repo, so nothing is written through it.
        expected = os.path.normcase(os.path.join(real_root, *Path(name).parts))
        if link.exists() and os.path.normcase(os.path.realpath(link)) != expected:
            raise NotWritten(f"{name} resolves elsewhere (a link or junction); left as it is")


def _plan(target: Path, label: str, text: bytes) -> tuple[str, int]:
    """(``created``, ``replaced`` or ``unchanged``, the permission bits to write with). Raises NotWritten."""
    try:
        if target.is_symlink():
            raise NotWritten(f"{label} is a symbolic link; left as it is")
        if target.exists() and not target.is_file():
            raise NotWritten(f"{label} is not a regular file; left as it is")
        if not target.exists():
            return "created", _mode_for(target, label)
        try:
            current = target.read_bytes()
        except OSError as exc:
            raise NotWritten(f"cannot read the existing file ({exc})") from None
        if current.replace(b"\r", b"") == text:
            return "unchanged", 0
        return "replaced", _mode_for(target, label)
    except OSError as exc:  # a check that touched the disk and failed
        raise NotWritten(str(exc)) from None


def _refused(reasons: dict[str, str]) -> list[str]:
    """One line per file: its own reason, or that it was left alone because the other was refused."""
    lines = []
    for _rel, label, _render in FILES:
        others = " and ".join(name for name in reasons if name != label)
        reason = reasons.get(label, f"left as it was because {others} cannot be written")
        lines.append(f"{label}: NOT written, {reason}")
    return lines


def write(root: Path, ref: Path = REF) -> tuple[int, list[str]]:
    """Render, check and write both files; return the exit code and the lines to print."""
    try:
        if not root.is_dir():
            raise NotWritten(f"{root.as_posix()} is not a directory")
        texts = {label: make(ref) for _rel, label, make in FILES}
        _check_folders(root)
    except (NotWritten, OSError) as exc:
        return 1, _refused({label: str(exc) for _rel, label, _render in FILES})
    # Both files are checked before either is written.
    plans, reasons = {}, {}
    for rel, label, _render in FILES:
        try:
            plans[label] = _plan(root / rel, label, texts[label])
        except NotWritten as exc:
            reasons[label] = str(exc)
    if reasons:
        return 1, _refused(reasons)
    rules_dir = root / RULES.parent
    try:
        rules_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass  # reported by the check below
    if not rules_dir.is_dir():
        return 1, _refused({label: f"cannot create {rules_dir.as_posix()}" for _rel, label, _render in FILES})
    # Last file first: the rules file points at the orchestration file, so it is written only after it.
    done = {}
    for rel, label, _render in reversed(FILES):
        action, mode = plans[label]
        if action != "unchanged":
            try:
                _replace(root / rel, texts[label], mode)
            except (NotWritten, OSError) as exc:
                reasons[label] = str(exc)
                break
        done[label] = [f"{label}: {action}"]
        if action == "replaced":
            done[label].append(f"any local edits to {label} were overwritten; the repo's own rules go in its own instruction files")
    refused = dict(zip((label for _rel, label, _render in FILES), _refused(reasons))) if reasons else {}
    lines = []
    for _rel, label, _render in FILES:
        lines.extend(done.get(label) or [refused[label]])
    return (1 if reasons else 0), lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Write {LABEL} and {ORCHESTRATION_LABEL} in a repo.")
    parser.add_argument("--root", required=True, help="the repo root (cla-setup's $ROOT)")
    args = parser.parse_args(argv)
    code, lines = write(Path(args.root))
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
