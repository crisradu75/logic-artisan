## 0. Baseline

- [x] 0.1 Record every hook-script input the base hooks suite sends through a subprocess, with its cwd and env, by a throwaway pytest plugin in the session scratchpad; not checked in.

## 1. The flag

- [x] 1.1 `run_dispatch()` returns the not-run flag true when the parts reader reported an unread reason, beside the errored-enforcing and misdeclared causes; the block path still returns false.
- [x] 1.2 The comments naming what the flag means (both dispatchers, the Copilot adapter, `run_dispatch`'s docstring) name the unread-parts cause and the misdeclared one.

## 2. Tests

- [x] 2.1 A test that the Bash dispatcher's `GUARD_NOT_RUN` is true for each unread cause (depth cap, reading raised, reading stopped at a cap, parts over the scan limit) and false for a fully read wrapped command and for an unwrapped one.
- [x] 2.2 A test carrying `requirement: copilot-cli / Copilot hook failures have an explicit policy`: the real adapter process denies a four-deep `bash -c` with the unread-parts reason, and still asks for a fully read wrapped command a guard asks about.
- [x] 2.3 Break the fix by hand once (drop the unread cause from the return) and confirm 2.1 and 2.2 fail; restore.
- [x] 2.4 Replay the 0.1 inputs plus synthetic unread inputs through the base and new hooks and the adapter; byte-identical exit code, stdout and stderr; the flag and the adapter's ask-to-deny differ only on unread-parts inputs.

## 3. Mutation batch

- [x] 3.1 Add planted bugs for the new return clause to `plugin-tests/mutants/hooks/test_dispatch.py`, and run the batches for the touched hooks serially, with no reviewer reading the tree; every planted bug is killed or explained.

## 4. Docs

- [x] 4.1 docs and spec map: `.claude/plugins/cla/README.md` ("Copilot CLI hook caveats": what Copilot denies), `TODO.md` (the Important unread-wrapper line and the flag-comment Suggestion removed), `CHANGELOG.md` (an Unreleased Fixed entry); none affected: `README.md`, `CLAUDE.md`, `DEVELOPER-GUIDE.md`, `openspec/spec-map.md`, `docs/rule-ledger.md`, each after a grep for the flag and the unread-parts ask finds nothing to change.
