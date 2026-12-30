## Why

`hooks/_destructive_git_rules.py` was the largest shipped file, about 1,400 lines holding the rules
of five unrelated verb families. A reader changing one rule had to load all of them, and an edit to
one family sat beside code it must not touch.

Budget: protected

## What Changes

- The file becomes seven modules: one per verb family (push, working-tree discards, branch delete
  and stash, history, merges), one for what they share, and one for the reason strings.
- `_destructive_git_rules.py` is removed, and its three importers name the new modules.
- Tests, the two mutation batches that name the file, and the shipped comments that cite it follow.

This is a pure move: no pattern, message, function body or order of checks changes. Only comments
that pointed "above" at a rule now in another module are reworded to name it.

No spec delta (`skip_specs: true`): no prompt, note or exit code changes, which a run of the old and
the new guard over the commands in its own tests confirms.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Shipped hooks: `ask-destructive-git.py`, `_destructive_git_probes.py`, `warn-stacked-pr-merge.py`
(imports), `_shell_read.py` and `_shell_text.py` (comments), and the new modules. Tests and mutation
batches under `plugin-tests/`. No new dependency. A repo that installs the plugin sees no change.
