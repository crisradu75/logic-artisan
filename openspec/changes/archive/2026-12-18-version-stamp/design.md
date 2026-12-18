## Context

Trigger: security and write safety. `cla-setup` writes files a user owns in another repo, and the
change adds one more unasked write there; the warning ships to every repo that installs the plugin.

## Decisions

- **One stamp file, `cla.io/setup-stamp.json`, not a header line in the written files.** Why: one
  place answers "which plugin set this repo up", and the rules file's bytes stay a pure function of
  the plugin's rule text, so a release that changes no rule still reports the rules file
  `unchanged` and its "edit nothing here" line stays true.
  - Rejected: a version header in `.claude/rules/cla-economy.md` (rewrites the file on every
    release).
  - Rejected: a header in each seeded file (those are written only on a yes, so a header would need
    a yes per release).
  - Rejected: a line in `cla.io/project-facts.md` (a user-owned file that changes only on a yes).
- **What the stamp vouches for:** setup last ran here from plugin X, and the plugin-owned rules
  file holds X's text. `write` checks that file against a fresh render before writing, so the gate
  is mechanical, not a step order. It does not vouch for the OpenSpec rules or the facts: those are
  offered on a yes, and a declined offer must not keep the chains warning forever.
  - Rejected: gating on item 5 as well (a declined OpenSpec diff would block the stamp for good).
- **Fixed bytes:** two keys, `written_by` and `plugin_version`, LF endings, no timestamp. A copy
  that differs only by carriage returns counts as unchanged.
- **The version is read from `<plugin root>/.claude-plugin/plugin.json`, found from the script's
  own path,** never typed. It must be dot-separated numbers; anything else (a pre-release suffix
  included) or an unreadable manifest is "could not check": `check` exits 2, never 0, and `write`
  reports `NOT written`.
- **Older is numeric, part by part,** a missing part counting as 0, so 2.10.0 is newer than 2.9.0
  and 2.7 equals 2.7.0. A stamp whose version is not dot-separated numbers is unreadable, so stale.
- **Stale means missing, unreadable or older.** A newer stamp is `ahead`: not stale, no warning;
  setup rewrites it to the version it ran from and says so, because that version wrote the copies.
- **Symbolic links:** `write` refuses a link at `cla.io/` or at the stamp and writes nothing
  through or over it, as `render_economy_rules.py` does; `check` reads a link as unreadable.
- **A new script, `setup_stamp.py` (`check`, `write`, each with `--root`).** Why: version parsing,
  the link refusal and an atomic replace do not fit in a command plus one sentence. Not folded into
  `render_economy_rules.py` (which owns one file) or `setup_guard.py` (a read-only checker of the
  repo's own files), since the chains need `check` without either.
- **Where the warning appears.** The chains' shared Bootstrap, once per run; its permissions step
  now says "the permissions comparison only", so the stamp check runs once there. `spec-to-pr` has
  a start step ("Bootstrap permissions"), so it also checks and carries the line to Handoff Issues;
  inside a chain this repeats the line once per change, which costs one line and needs no
  caller-specific rule. `--check-permissions` stays the permissions comparison alone. `lite-pr` has
  no start step; adding one to the default path for a warning the chains and `spec-to-pr` already
  give is not worth it.
  - Rejected: a new hook (the owner ruled it out).
  - Rejected: stopping the run on a stale stamp (stale copies degrade guidance, they do not break a
    run).
