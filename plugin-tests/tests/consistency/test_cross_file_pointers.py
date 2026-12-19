"""A pointer into another file cites a title, never a step number.

A pointer such as "step 3 of `candidate-loop.md`" silently retargets when someone inserts a step
there: the sentence still reads fine and now names the wrong step. So a cross-file pointer to a
numbered list item quotes the item's bold title instead ("Ensure the right base" in
`candidate-loop.md`), and this file checks both halves: no numbered form is left, and every quoted
title names text that is really in the file it points at, so renaming a cited title fails here
instead of leaving a pointer to nothing. A pointer to a numbered heading ("Phase 5", "§2a",
"Step 2b") already cites a heading and is not checked here. `cla-setup` and `hooks/` are owned
by other work and left out.
"""

from __future__ import annotations

import re
from pathlib import Path

_PLUGIN = Path(__file__).resolve().parents[3] / ".claude" / "plugins" / "cla"
_SKILLS = _PLUGIN / "skills"
_LEFT_OUT = ("skills/cla-setup/", "hooks/")

_NUMBERED_FORMS = [
    # "step 3 of `x.md`", "steps 6 and 7 of `x.md`", "step 8a in `x.md`"
    re.compile(r"\bsteps? \d+[a-z]?(?:(?:,| and| to| or) \d+[a-z]?)* (?:of|in) `[^`]*\.md`", re.I),
    # "`x.md` step 2", "`x.md`, step 5", "`x.md` §1c step 4"
    re.compile(r"`[^`]*\.md`,? (?:§\d+[a-z]? )?steps? \d", re.I),
    # "change-loop step 4a", "cleanup step 2", "candidate-loop.md steps 2, 5"
    re.compile(r"\b(?:change-loop|cleanup|candidate-loop)(?:\.md)? steps? \d", re.I),
    # "Phase 3 step 7", "§1c step 4", "Implement step 4 of"
    re.compile(r"\b(?:phase \d+[a-z]?|§\d+[a-z]?|implement) steps? \d", re.I),
]

# '"A", "B" and "C" in `x.md`': every quoted title in the run, not only the last.
_QUOTED_POINTER = re.compile(r'((?:"[^"]{3,160}",? (?:and |or )?)+)(?:in|of) `([^`]+\.md)`')
# The reversed forms: '`x.md`, "title"' and '`x.md`'s "title"'.
_REVERSED_POINTER = re.compile(r'`([^`]+\.md)`(?:,|\'s) "([^"]{3,160})"')


def _quoted_pointers(text: str) -> list[tuple[str, str]]:
    """(title, cited file) for every title-pointer in either order."""
    found = [(title, m.group(2)) for m in _QUOTED_POINTER.finditer(text)
             for title in re.findall(r'"([^"]{3,160})"', m.group(1))]
    return found + [(m.group(2), m.group(1)) for m in _REVERSED_POINTER.finditer(text)]


def _shipped() -> list[Path]:
    files = []
    for path in sorted(_PLUGIN.rglob("*")):
        rel = path.relative_to(_PLUGIN).as_posix()
        if path.suffix in {".md", ".py"} and path.is_file() and not rel.startswith(_LEFT_OUT):
            files.append(path)
    return files


def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _resolve(citing: Path, cited: str) -> Path | None:
    cited = cited.replace("${CLAUDE_PLUGIN_ROOT}/", "")
    if cited.startswith("skills/"):
        target = _PLUGIN / cited
        return target if target.is_file() else None
    skill_dir = _SKILLS / citing.relative_to(_SKILLS).parts[0] if citing.is_relative_to(_SKILLS) else None
    if skill_dir is not None:
        local = sorted(p for p in skill_dir.rglob(Path(cited).name) if p.as_posix().endswith(cited))
        if len(local) == 1:
            return local[0]
    anywhere = sorted(p for p in _SKILLS.rglob(Path(cited).name) if p.as_posix().endswith(cited))
    return anywhere[0] if len(anywhere) == 1 else None


def _cites_numbered_headings(citing: Path, pointer: str) -> bool:
    """True when every number the pointer names is a `Step N` or `Phase N` heading of the file it
    names: that pointer already cites a heading, which a renumbered list cannot silently move."""
    cited = re.search(r"`([^`]+\.md)`", pointer)
    target = _resolve(citing, cited.group(1)) if cited else None
    if target is None:
        return False
    headings = re.findall(r"^#{1,4} (?:Step|Phase) (\d+[a-z]?)\b", target.read_text(encoding="utf-8"), re.M)
    numbers = re.findall(r"\b\d+[a-z]?\b", pointer.replace(cited.group(0), ""))
    return bool(numbers) and all(n in headings for n in numbers)


def test_no_cross_file_pointer_names_a_step_by_number():
    hits = []
    for path in _shipped():
        text = _flat(path)
        for form in _NUMBERED_FORMS:
            hits += [f"{path.relative_to(_PLUGIN).as_posix()}: {m.group(0)!r}" for m in form.finditer(text)
                     if not _cites_numbered_headings(path, m.group(0))]
    assert not hits, "cite the step's bold title instead of its number:\n" + "\n".join(hits)


def test_the_numbered_forms_catch_the_shapes_they_exist_for():
    """Each form must catch the pointer it was written for, or the check above passes vacuously."""
    for sample in ("as step 3 of `candidate-loop.md` does", "as steps 6 and 7 of `candidate-loop.md` do",
                   "(`references/cleanup.md` step 3)", "(change-loop step 4a)", "(Phase 3 step 7)",
                   "`references/discover-and-gate.md` §1c step 4", "Read by Implement step 4 of `SKILL.md`"):
        assert any(form.search(sample) for form in _NUMBERED_FORMS), sample
    pointers = _quoted_pointers('as "Aaa", "Bbb" and "Ccc" in `x.md` do; per `y.md`, "Ddd"; `SKILL.md`\'s "Eee"')
    assert pointers == [("Aaa", "x.md"), ("Bbb", "x.md"), ("Ccc", "x.md"), ("Ddd", "y.md"), ("Eee", "SKILL.md")], pointers
    for heading_pointer in ("`/cla:diagnose` Phase 5", "`ship.md` §2a", "the checklist's Step 2b"):
        assert not any(form.search(heading_pointer) for form in _NUMBERED_FORMS), heading_pointer


# Files a pointer may name that live outside the plugin, in the repo that installs it: its facts
# file and an OpenSpec change's design.md. Any other name that resolves to no single shipped file
# is a misspelled target, which would otherwise pass unchecked.
_UNRESOLVED_OK = frozenset({"cla.io/project-facts.md", "design.md"})


def test_every_quoted_title_pointer_names_text_in_its_target():
    checked, missing, unresolved = 0, [], set()
    for path in _shipped():
        for title, cited in _quoted_pointers(_flat(path)):
            target = _resolve(path, cited)
            if target is None:
                if cited not in _UNRESOLVED_OK:
                    unresolved.add(f"{path.relative_to(_PLUGIN).as_posix()} -> {cited}")
                continue
            checked += 1
            if title not in _flat(target):
                missing.append(f"{path.relative_to(_PLUGIN).as_posix()} cites {title!r} in {cited}")
    assert checked >= 25, f"only {checked} quoted pointers resolved; the scan is not reading them"
    assert not missing, "a cited title is not in its target:\n" + "\n".join(missing)
    assert not unresolved, ("a pointer names a file that resolves to no single shipped file; fix the name, "
                            "or add it to _UNRESOLVED_OK if it is outside the plugin:\n" + "\n".join(sorted(unresolved)))
