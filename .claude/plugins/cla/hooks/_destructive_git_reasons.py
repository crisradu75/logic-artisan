#!/usr/bin/env python3
"""The reason strings `ask-destructive-git.py` puts in its prompt, one per shape
it asks about, and one per check that could not run. Text only: the matchers
that decide which reason applies are in the rule modules beside this one, and
the order the reasons are reported in is that hook's `_reasons`.
"""

from __future__ import annotations

PUSH_GUARD_SKIP_REASON = (
    "a push that skips the pre-push guard (`--no-verify`, `core.hooksPath`, "
    "`ALLOW_PUSH_TO_MAIN=1` or `ALLOW_TAG_REWRITE=1`) — confirm the user asked to bypass it"
)

MIRROR_REASON = (
    "a mirror push (`git push --mirror`), which can delete every remote branch and "
    "tag this clone lacks, the default branch included, and git does not check "
    "those deletions with the pre-push guard"
)

# Named so `main()` can suppress THIS reason alone under `ALLOW_PR_MERGE=1`,
# without touching the force-push, reset and branch-delete checks. The narrow
# variable exists
# because `multi-pr` and `multi-lite` merge as an ordinary loop step of a long
# unattended run — an audit of every mutating command those skills emit found
# the merge prompt was the only NEW thing standing in their way. Silencing it
# with the broad `ALLOW_DESTRUCTIVE_GIT` would have disarmed force-push,
# branch-delete and
# `reset --hard` for the same commands, which is a strictly worse trade.
MERGE_REASON = (
    "a PR merge, which publishes to a shared branch and cannot be cleanly "
    "undone — confirm the user actually asked for this MERGE, not just for "
    "the work to be built"
)


DISCARD_REASON = (
    "a discard of uncommitted work — `git checkout <path>` and `git restore "
    "<path>` restore from the index, NOT from your last edit, so a file changed "
    "since it was last staged loses those changes with no reflog entry; the "
    "path(s) named here hold such changes right now"
)

# A forced checkout or switch names no path and is not a `<path>` form, so
# `DISCARD_REASON`'s wording — which asserts something about "the path(s) named
# here" — is false of it. That is the same defect `UNCHECKED_REASON` was split
# out to fix, left in the branch it was diagnosed from.
WHOLE_TREE_REASON = (
    "a FORCED checkout or switch (`-f` / `--discard-changes`), which overrides "
    "git's own refusal to clobber uncommitted changes — it resets the whole "
    "working tree and index, and overwrites untracked files colliding with the "
    "target branch; this tree holds work that would not survive it"
)

UNCHECKED_REASON = (
    "a command that can discard uncommitted work, whose safety check COULD NOT "
    "BE RUN — this reason means the hook was unable to look, not that it found "
    "work at stake"
)


def _unchecked(reason: str, why: str) -> str:
    """An unchecked reason, with why its check could not run when that is known."""
    return f"{reason} (why: {why})" if why else reason


CLEAN_REASON = (
    "`git clean`, which deletes untracked files outright — the path(s) named "
    "here hold untracked files right now, and nothing recovers them"
)


STASH_REASON = (
    "`git stash` while a merge, cherry-pick or revert is in progress — the "
    "stash resets the tree and drops MERGE_HEAD / CHERRY_PICK_HEAD / REVERT_HEAD, "
    "so the next commit silently loses one side of the operation (no conflict "
    "markers, tests can stay green). To look at another version of a file use "
    "`git show <ref>:<path>`, or do the experiment in a scratch worktree"
)

STASH_UNCHECKED_REASON = (
    "`git stash` whose safety check COULD NOT BE RUN — the hook could not tell "
    "whether a merge, cherry-pick or revert is in progress, and a stash during "
    "one drops MERGE_HEAD and loses a side of it"
)

# A deliberate skip, not a failure: probing every directory would break the
# `HOOK_WORST_CASE_SECONDS` it declares, so the hook asks instead. Saying "COULD NOT
# BE RUN" here reported a fault that never happened.
STASH_MULTI_DIR_REASON = (
    "`git stash` in more than one directory, which this hook did not probe "
    "(it checks one directory per command) — check each directory for a merge, "
    "cherry-pick or revert in progress, since a stash during one drops "
    "MERGE_HEAD and loses a side of it"
)


REBASE_REASON = (
    "a rebase (`git rebase`, or `git pull` with rebase) that rewrites commits "
    "already on a remote-tracking branch — publishing the result takes a "
    "force-push, and anyone who based work on the old commits is left holding "
    "duplicates (a rebase of local-only commits does not ask)"
)
BRANCH_RESET_REASON = (
    "`git switch -C` / `git checkout -B` over an existing branch holding commits "
    "that are on no other branch, tag, remote-tracking branch or the start point — "
    "the reset orphans them, recoverable only from the reflog and only within its "
    "expiry window"
)
HISTORY_UNCHECKED_REASON = (
    "a rebase, a `git pull` or a branch change whose safety check COULD NOT BE RUN "
    "— the hook could not tell whether it rewrites commits already on a "
    "remote-tracking branch, orphans a branch's commits or puts staged changes at "
    "risk; this reason means it was unable to look, not that it found something "
    "at stake"
)
MERGE_SWITCH_REASON = (
    "a merging branch change (`-m`, `--merge` or `--conflict`) while changes are "
    "staged — git documents that staged changes may be lost this way (recent git "
    "refuses instead); commit or stash them first"
)
