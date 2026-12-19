---
name: save-permissions
description: "Persist every tool permission granted this conversation to .claude/settings.local.json. Run with /cla:save-permissions."
# Slash-command only (writes settings; run on request): keeps this description out of the
# always-loaded skill listing. Nothing invokes it programmatically.
disable-model-invocation: true
---

# Save session permissions

> **Copilot CLI support: unsupported.** This skill edits Claude Code's `.claude/settings.local.json`
> permission state, which Copilot CLI does not use.

Collect every tool permission the user granted during this conversation session and persist them to the project's `.claude/settings.local.json`.

A repo's overlay for this skill follows `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/overlays.md`.

The bundled script's output, read in steps 2 to 5, is UTF-8; a `\ud800` to `\udfff` in it is an escape the script printed for a character it could not show, and is never copied into a rule, a replacement or a new entry, because the escaped text matches no real path: ask the user for the real text instead.

## Steps

1. **Scan the conversation** for every tool call the user approved at a permission prompt. A call the settings already allowed ran without a prompt and was not granted this session, so it is not listed. Extract the tool name and any scope/pattern from each. Include:
   - `Bash(command)` — save the exact command; one containing `*` is a wildcard and needs the user's confirmation (step 4). A compound command (`a && b`, a pipe, `;`) is saved as one entry per subcommand, or the user is told a rule for the whole line will not match as written. A tighter wildcard such as `Bash(git log *)` is saved only when the user confirms it (step 4 gates that question)
   - `Read(<path>)` — file-tool paths use gitignore syntax, so write `Read(//abs/path/**)` for an absolute path from the filesystem root, `Read(~/dir/**)` for the home folder, `Read(/dir/**)` for the project root or `Read(./dir/**)` for a relative one; save the exact file path, or, when paths share a common prefix, that prefix with `/**` once the user confirms it (a `/**` rule is a wildcard, so step 4 asks first). On Windows a drive path is normalised before matching (`C:\Users\a` becomes `/c/Users/a`), so write `Read(//c/Users/a/**)`. A literal `[`, `]` or `*` in a path needs gitignore escaping and the permissions page does not show how to write it by hand, so ask the user for that rule. A `Glob(...)` or `Grep(...)` path rule is accepted but does not match, and a `Read(...)` rule covers them, so save none
   - `Edit(<path>)` — a `Write(<path>)` rule does not match; save `Edit(<path>)` instead, which covers writes. A bare `Write` or `Edit` with no path is saved as-is
   - `Skill(name)` — save with the skill name
   - `WebFetch(domain:...)` — save with the domain
   - `WebSearch` — save as-is
   - `mcp__*` — save the full tool name
   - Any other tool — save as `ToolName` or `ToolName(scope)` as appropriate

2. **Read** the current settings file at `.claude/settings.local.json` for its existing `allow` list. Find its dead entries by running, from the project root, `python3 "${CLAUDE_PLUGIN_ROOT}/skills/save-permissions/scripts/merge_permissions.py" --list-dead`: it prints one `dead: <entry> -- <why, and the form that matches>` line per entry already saved that can never match, and writes nothing. If it exits 1 (`stopped, nothing written: <why>`), show the message to the user and stop, because the merge in step 4 would refuse the same file. Stop and show the output just the same on any other result: another exit code, an exit 1 without that prefix (such as a traceback), `python3` not found, or output with neither a `dead:` line nor a `no dead entries` line, because the file was then not checked.

3. **Present the diff** to the user: list the NEW permissions (the ones not already in the file), and list each dead entry from step 2 apart from the new ones as "dead, cannot match; replace with <the form the script names>?", taking the entry from the allowlist read in step 2, as JSON decodes it, rather than cutting the line at ` -- `, which a command can itself hold. For a whole compound command the script names one `Bash(...)` rule per subcommand, joined by ` and `; a subcommand it judges holds no parenthesis, so each rule runs from `Bash(` to its first `)`: split only between a `)` and the ` and Bash(` after it, never at a bare ` and `, which a quoted subcommand can hold. Offer each as its own entry, all of them, and never the joined text as one entry, because that text matches no command and a dropped one keeps prompting. Fill any `<placeholder>` in that form from the dead entry or by asking the user (an escape in the script's output is never copied, as said above the steps); remove one with `Edit` on its exact line only on the user's yes, and do not remove any silently, because the file is the user's and a dead entry may be one they mean to fix by hand. A replacement the user accepts joins the new entries step 4 saves, or the grant is lost with the dead entry. If there are no new permissions and the user accepts no replacement, say so and stop, only after the dead entries are listed, because they are shown nowhere else.

4. **Merge and write with the bundled script; do not use the `Write` tool on `settings.local.json`, because re-emitting the whole allowlist by hand risks dropping or mangling an entry in the user's settings.** From the project root, pass ONLY the new entries from step 3, each as its own single-quoted argument (or one per line on stdin, through a quoted heredoc, when an entry holds a single quote):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/save-permissions/scripts/merge_permissions.py" 'Skill(...)' 'WebFetch(domain:...)'
   ```

   Exit 1 with `stopped, nothing written: <why>` leaves the file as it was (a symlinked `.claude/` or settings file is refused this way too): show the message to the user and fix the file with them rather than working around the check. An exit 1 with `written but not confirmed:` is step 5's case. Exit 2 means no usable entry reached the script (none given, one empty once trimmed or starting with a dash, or stdin not UTF-8) and nothing was written: re-run it with the entries from step 3. Exit 3 means a new entry can never match a tool call and nothing was written, the live entries included; the message names each dead entry and the form that matches, or, for a whole compound command, one `Bash(...)` rule per subcommand joined by ` and `, split only between a `)` and the ` and Bash(` after it as step 3 says, each to be passed as its own argument, never the joined text as one. Rewrite each in that form, filling any `<placeholder>` from the call this session made, and re-run, asking first when the new form is a wildcard (below); never save the dead form another way, because Claude Code would skip it on load or never match it, and keep prompting for every call it was meant to allow. Any result not described here (another exit code, an exit 1 without one of its two prefixes, such as a traceback, or `python3` not found) means the merge did not run as described: stop and show the output to the user, because the file's state is then unknown.

   Run the script without asking first for exact entries: a literal tool or skill name, or an exact path scope exercised this session. **This applies only to exact, non-wildcard entries.** A wildcard or broad pattern (`Bash(*)`, `Bash(rm *)`, `Bash(grep *)`, any `Bash(<command> *)` entry) grants every future command of that shape, harmless-looking or not, so present it as a question and get explicit confirmation before writing it, even when that command family worked this session. Do not self-classify a wildcard as "narrow enough to skip asking": there is no such exemption. When the auto-mode classifier blocks a grant, ask the user rather than retrying the wildcard in another phrasing.

5. **Check the write from the script's own result.** The script reads the saved file back before it reports: exit 0 and `added N new permission(s); allowlist now has M entries` means every new entry is in the saved allowlist, so tell the user that line. An exit 1 starting `written but not confirmed:` means the file was replaced but a new entry is missing from it, or it no longer reads: show the message to the user and do not re-run until they have looked, because something else may be writing the file.
