## Why

Three issues list rule forms the save-permissions dead-entry check leaves without a verdict, and
small leftovers in its step wording and tests (#615, #617, #637). The permissions docs settle few of
the open forms, so twelve headless `claude -p --model haiku` runs (Claude Code 2.1.353, manual
mode, prompts answered by nobody, each in a new empty folder with its own local settings) tested
them against a control rule that matched and a no-rule run that was denied.

| Rule | Call | Result |
|---|---|---|
| none / `Read(//c/.../outside/**)` | Read outside the cwd | denied / allowed (controls) |
| `Read(C:\...\outside\**)` | same | allowed |
| `Read(C:/.../outside/**)` | same | allowed |
| `read(//c/.../outside/**)` | same | denied |
| none / `Bash(touch probe.txt)` | `touch probe.txt` | denied / allowed (controls) |
| `bash(touch probe.txt)`, bare `bash` | same | denied |
| `Bash(command:touch *)` | same | denied |
| `Bash(timeout 5 touch probe.txt)`, `Bash(touch probe.txt)` | `timeout 5 touch probe.txt` | allowed |

## What Changes

- Newly refused as dead, each naming the form to use (itself checked, so a dead form is never
  suggested): `Bash` or `Read` written in another case, with or without a specifier; a `Bash` or
  `PowerShell` rule on the `command:` parameter other than `command:*` (the docs also say it is
  ignored).
- Recorded as live, where the code decides: a drive-letter path rule, in either slash form, and a
  compound suggestion whose part starts with a wrapper such as `timeout 5`.
- Left open, with the reason in the code: another tool's name in another case (untested), and
  `Bash(command:*)` (also the legacy prefix form).
- `WebSearch(x)` was already refused on the tools reference's "a bare `WebSearch` entry ... is the
  only form"; no change.
- SKILL.md step 3 lists the dead entries before stopping when nothing is new; steps 3 and 4 say to
  split between a `)` and the ` and Bash(` after it.
- Tests: the new dead and live forms, the three missing live cases, and a suggestion parse that
  survives a quoted `; use `.
- Spec delta: the refusal rests on the docs or a recorded test; the no-new-permissions stop comes
  after dead entries are shown.

**Left out:** none; every item of the three issues is handled above.
