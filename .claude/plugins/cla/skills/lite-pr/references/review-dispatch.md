# Dispatching lite-pr's reviewers

Read this from Review, before the dispatch. `SKILL.md` holds the diff-review sentence that goes in each prompt, the reviewers' names and each reviewer's `model:`; the reviewer table is in "Review sizing by risk" in `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/model-routing.md`.

**The narrow agents.** Add `pr-test-analyzer` when tests change, and `type-design-analyzer` on a new invariant-bearing type, each routed per `model-routing.md`. Both take the same prefix as the three main reviewers (`cla:`, or `pr-review-toolkit:` on a protected-area diff); `plugin-dev:skill-reviewer` keeps its own.

**Save the diff first.** Save the diff to a file outside the working tree: the session scratchpad, or when none is listed a `mktemp` file passed as a native path (`cygpath -w` in Git Bash on Windows). Delete it when the round ends.

**Brief each one per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief.md`** (scope / task / do-not-touch / report / done-when). They run in parallel over one working tree, where two agents editing one file overwrite each other with no warning, so each brief says the agent reports findings and edits nothing.

**Launch them in parallel in one message.** Pass each reviewer the diff described by file and symbol plus the absolute path of its diff file, not the raw diff pasted inline.

**Give `code-reviewer` the spec-aware ask** on the first pass only, when `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/spec-aware-review.md` says it applies: the spec paths that file lists, beside its diff file, and the ask from that file verbatim. Its `spec (…)` findings are triaged like any other.

**Ask each reviewer for the report shape** in slot 4 of `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/subagent-brief.md`: on a diff the caller judges to touch a protected area, the per-hunk `path:line — verdict` list before the findings.
