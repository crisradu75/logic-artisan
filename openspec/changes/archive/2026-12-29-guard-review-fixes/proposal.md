## Why

The project review of 2026-12-29 found guard misses, each confirmed by sending the command to the
dispatcher: a `cd` with no target passes; a delete through `..` gets no ask while a `mkdir` there
does; a destructive flag placed after a PowerShell backtick line break, or after a redirection that
holds an `&`, is never read; and two block guards turn an internal error into a silent allow.

Budget: protected

## What Changes

- `block-cd-in-bash` blocks `cd` with no target (`cd`, `cd;ls`, `cd&&ls`, `cd&`).
- The `..` ask also covers deletes and more writes: `rm`, `rmdir`, `unlink`, `touch`, the
  destination of `ln` and `rsync`, and PowerShell's delete and write cmdlets.
- The destructive-git guard reads past a backtick line break and past `2>&1`, `&>log`.
- `guard-bash-text` and `block-dishonest-commit` no longer swallow an internal error, so the
  dispatcher asks, as "A guard that could not run asks first" already requires.
- The firing log is capped and is not written through a linked folder. Two guard headers lose text
  that described this repo's own setup.
- Tests for each, and for inputs no test fed these guards. Docs: CHANGELOG, plugin README,
  DEVELOPER-GUIDE guard tables.

- A push from a clone with no `pre-push` hook tells the agent so, with no prompt (owner decision
  2026-12-29: a note, not an ask). It costs one git call per push.

**Left out:**
- The other spellings in the open issue on destructive-git misses (a short flag with a redirection
  glued on, wrapper redirects, drive-path cases): unchanged, the issue stays open.
