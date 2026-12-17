# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- save-permissions: drive-letter rules such as `Read(C:\…)` are not checked for being dead, because the docs don't say how a rule's own path is normalised (8 exist in one real setup).
- save-permissions: a Bash rule for a whole compound command is not checked; spotting one needs a shell parser.
- save-permissions: undocumented forms (`WebSearch(x)`, mis-cased tool names, `Bash(command:rm *)`) are neither live- nor dead-listed.
- `merge_permissions.py` help: the "Output is UTF-8…" paragraph sits between exit codes 2 and 3; move it below the exit-code list.
- `test_save_permissions_spec.py`: the `backslashreplace` last resort (a lone surrogate) is no longer tested.
- save-permissions SKILL.md: the "never copy `\uXXXX`" rule appears only in step 4, but step 3 also fills replacements from `--list-dead` text.
