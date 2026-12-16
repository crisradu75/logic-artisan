# Prompt diet: multi-lite candidates (2026-12-16)

Source: this session's six-partition audit of the repo against Anthropic's current prompting
guidance for its newest models (platform.claude.com: "Prompting best practices",
"prompting-claude-fable-5-2" ("Review prompts and harnesses designed for earlier models", "Keep
caution from piling up"), "prompting-claude-opus-5"). The owner took the decisions below on
2026-12-16 and said "execute all as you see fit".

**Path.** Next step for every item: `/cla:lite-pr`. Every item edits shipped plugin prose, which
the extraction filter would otherwise route to `spec-to-pr`. The owner approved the multi-lite route
for this batch in this session, and this doc states the path (`candidate-extraction.md` 1a: "a path
the doc or the user states always wins"). Where a spec under `openspec/specs/` states a requirement
an item changes, `lite-pr` edits that spec in place.

**Shared environment state: none.** Derivation: every item edits Markdown skill, agent and doc files
and Python tests or checkers in this repo. No item has a migration, seeded fixture data or a
provisioning step.

**Order and dependencies.** The chain is linear apart from the three skill diets:
- `ledger-rework` first. Every later item softens absolute rules, and the ledger convention decides
  what that costs.
- `economy-and-output-style` after it. It changes review sizing, so every later item gets the
  cheaper review.
- `shared-references-diet` after that. The skill diets point into `_shared/`, and this item also
  does the cross-skill dedups listed under it.
- `spec-to-pr-multi-pr-diet`, `lite-pr-family-diet` and `small-skills-diet` each depend on
  `shared-references-diet`. Their files are disjoint.
- `repo-docs-tidy` depends on all three skill diets. It edits files several items cite (`CLAUDE.md`,
  `DEVELOPER-GUIDE.md`).
- `reviewer-agents-recall` depends on `repo-docs-tidy` and runs last. It is the one item held for
  the owner gate below. Running last means its open PR blocks no later candidate.

**Merge policy: `merge-dependencies-only`.** The owner's words are an autonomy directive that names
no policy, so the default applies. The chain above is shaped so that it does the right thing. Every
candidate except `reviewer-agents-recall` has a dependent, so each merges once clean.
`reviewer-agents-recall` is the only leaf, so its PR is left open for the owner gate.

**Owner gate.** `reviewer-agents-recall` must not merge until the owner approves the before/after
comparison its PR body carries. This is a score or gate change: it moves what reviews report.

## Standing rules for every item

- **Re-verify every cite below against the tree before editing.** The audits were partly grep-based,
  and earlier items move lines.
- **Protected-area absolutes keep their rule.** Protected areas: security, safe writes to user
  files, honesty claims, money, personal data, anything shipped, guard hooks. Such a rule gains its
  scope and reason in the same sentence and is never deleted. Rewrite other absolutes as guidance
  with a reason, and delete cautions whose reason no longer holds.
- **Incident stories move to `docs/evidence.md`, under a heading naming the rule; never delete
  them.** The chain is serial, so each item appends its own headings.
- **Remove verification and re-check instructions that only re-check.** Opus 5 over-verifies with
  them. Keep a check that guards a risky or irreversible action, or that a script or merge gate needs.
- **Keep explicit instructions where the guidance says they still help.** That means report length,
  when to delegate and its caps, finishing the whole task, progress updates, and scope on small
  tasks.
- **Plain-text questions everywhere (owner decision).** No skill uses `AskUserQuestion`. A skill
  asks in plain text: the item, the options with their effects, and a recommended pick. Each item
  converts the files it owns. The shared rule lands in `shared-references-diet`.
- **`cla-economy.md` changes go into its shipped source.** That source is
  `_shared/references/economy-rules-file.md`, `orchestration-economy.md` and the review-sizing span
  of `model-routing.md`. Then regenerate the repo copy with the cla-setup renderer
  (`cla-setup/scripts/render_economy_rules.py`). Never hand-edit the copy.
- **A test that pins wording an item changes is updated in the same commit.** That includes the
  same-named batch under `plugin-tests/mutants/`. Each test below has one owning item; when the
  serial chain makes another item change a pinned line, that item updates the pin.
- **Measure word counts before and after.** Use `plugin-tests/scripts/measure_load.py` for the files
  the item touches and state both numbers in the PR body. Quote no token cost from a word count.
- **Hard limits.** No hook is retired, since that needs firing counts first. No release. Do not
  touch `.claude/worktrees/agent-ab6e8869718602aa3/` (another session's worktree).

## Candidates

### 1. ledger-rework: rule ledger lists protected-area rules only (owner decision)
Next step: `/cla:lite-pr`.
Owns: `docs/rule-ledger.md`, `plugin-tests/sweep/docs/test_rule_ledger.py`, and the `CLAUDE.md`
bullet "A shipped line with `never`, `always` or `must` gets a line in `docs/rule-ledger.md`".
Must not touch: any file under `.claude/plugins/cla/`.

1. The ledger lists only rules that guard a protected area. Each entry states the protected area and
   where the rule came from. The rule's reason lives in the shipped sentence itself.
2. Remove the 161 `not-a-rule` and 64 `guidance` entries. Review the 46 entries with origin "none
   found": keep an entry only when it guards a protected area.
3. In `test_rule_ledger.py`, drop the keyword scan (`KEYWORD` at `:34`), the exact-fragment
   once-only coupling (`:118-119`) and `MIN_FRAGMENT` (`:41`). Replace them with a light check: every
   ledger entry names a shipped file that exists and a protected area from the fixed list.
4. Rewrite the ledger header (`rule-ledger.md:3-12`) and the test docstring to match.
5. Update the `CLAUDE.md` bullet to the new convention, keeping its pointer to `docs/evidence.md`.
   Add an evidence heading for the change that cites the guidance.

Acceptance: `pytest plugin-tests/sweep` passes. A shipped line reworded from "never X" to "do X
only when Y, because Z" fails no test.

### 2. economy-and-output-style: review sizing, economy rules and output style (owner decisions)
Next step: `/cla:lite-pr`. depends_on: ledger-rework.
Owns:
- `output-styles/CLA.md` and `com.github.copilot/COPILOT.md`.
- `_shared/references/orchestration-economy.md` and `_shared/references/economy-rules-file.md`.
- In `_shared/references/model-routing.md`, the "Review sizing by risk" span only (about
  `:71-148`).
- The "Unsure means high" clause in `_shared/references/ship.md:106`.
- The regenerated `.claude/rules/cla-economy.md`.

Test pins: `consistency/test_output_style_next_step.py`, `test_review_sizing_single_source.py`,
`test_cla_setup_economy_rules_file.py`, `test_cla_setup_rules_match_config.py` (`:599-600` pin
`always security`) and `test_snapshot_rule_agrees.py`.

1. **Review sizing.** A prose diff is high risk only when it touches a protected-area rule, a guard
   hook, a checker or an agent definition. Other skill prose is low risk, with `comment-analyzer` or
   `code-reviewer` on Sonnet. "Unsure means high" stays, and "prose-dominant means high" goes
   (`model-routing.md:87-91`). Merge the duplicated "Artifact-class override" (`:129-148`) into one
   pointer sentence.
2. **Economy rule 12.** Delete the `gh pr checks` clause (`orchestration-economy.md:51`). Keep
   `gh pr view` for open or merged. Reason: a repo with no CI has nothing for it to report.
3. **Economy rule 7.** The debris snapshot runs once around the final test run, not every run.
4. **Output style `CLA.md`.**
   - `:3` becomes "Plain, direct prose; bullets for lists".
   - `:84-86` (one instruction per sentence; split the longest sentence before sending) becomes
     "split a sentence the reader must re-read".
   - Drop "Active voice; simple tenses" (about `:98`).
   - `:56-80`: the closing recap is a default, not a rule. A `[y/n]` appears only when a decision is
     actually pending, never at the end of an autonomous run. "Never pick an older open question"
     (`:72`) gains its reason: a bare `y` could approve the wrong item.
   - `:13-14` and `:40-46`: "report what was verified", not "never skip a verification step".
   - Merge the Delete and Keep lists (`:26-54`) into one short paragraph.
5. **`COPILOT.md`.**
   - `:25` "Never omit a verification step or its result" becomes "report each verification step
     you ran and its result".
   - `:21` is stated positively.
6. **Plain-text questions** in the files this item owns. `COPILOT.md` mentions `AskUserQuestion`.

Acceptance:
- The pinned tests are updated and pass.
- `test_cla_setup_rules_match_config.py` passes with the copy regenerated, not hand-edited.
- A prose-only diff to a non-protected skill section sizes as low risk by the new table.

### 3. shared-references-diet: `_shared/references` plus cross-skill dedups
Next step: `/cla:lite-pr`. depends_on: economy-and-output-style.
Owns: every file in `_shared/references/` except the span item 2 owns. It also owns these
cross-skill passages, wherever they sit:
- **Turn liveness.** The paragraphs in `multi-pr/SKILL.md:36`, `spec-to-pr/SKILL.md:169-171`,
  `multi-pr/references/change-loop.md:129-142`, `multi-lite/SKILL.md:37`,
  `multi-lite/references/candidate-loop.md:88-102`, `multi-spec/SKILL.md:29`,
  `multi-spec/references/authoring-brief.md:88-99` and `autopilot/SKILL.md:23-28` each become one
  sentence plus a pointer to `turn-liveness.md`. Keep the "status text and next tool call in the
  same message" line at each chain's seam.
- **Plugin root.** The `${CLAUDE_PLUGIN_ROOT}` paragraph in `spec-to-pr`, `multi-pr`, `multi-lite`,
  `cla-setup` (`:54-60`) and `new-worktree` (`:10-16`) shrinks by about 40 words each. It does not
  become a bare pointer: `plugin-root.md:3-4` says the short form is needed before any reference is
  opened.
- **`git add -A` restatements.** The rule is kept once in `bash-discipline.md:11-12`. Elsewhere it
  becomes a pointer: `spec-to-pr/SKILL.md:38`, `multi-pr/SKILL.md:38`,
  `spec-to-pr/references/archive.md:42,61`, `chain-merge.md`, `conflict-resolution.md`.
- **The read-only reviewer block.** Keep one copy in `subagent-brief.md`. Elsewhere it becomes a
  pointer: `review-change/references/dispatch.md:29,62,98` and `lite-pr/SKILL.md:134`.

Test pins: `consistency/test_blocking_filter_single_source.py`, `test_chain_merge_shared.py`,
`test_reviewer_dispatch.py`, `test_git_state_worktree_route.py`, `test_instruction_files_writing.py`,
`test_overlay_limits_and_untrusted_text.py` and `test_orchestrators_state_turn_liveness.py`.
`test_reviewer_dispatch.py:37-40,237-239` pins the untrusted-text security rule, which stays.

Findings:
- **`test-quality-gates.md`.**
  - `:30-103` (alarm volume, about 900 words): cut to the rule, the three-item checklist and one
    example.
  - Delete the recap at `:276-303`.
  - Merge the planting rules restated at `:142-274`.
  - Move the dated stories at `:136-140`, `:181-187` and `:264-274` to evidence.
- **`subagent-brief.md`.**
  - `:113-183`: keep one git-verb block and drop the "Two different losses" and "Where an exception
    goes" paragraphs.
  - `:275-335`: keep the quoted block plus one sentence.
  - `:337-362`: trim the prose around the quoted block, which is an honesty rule and stays.
  - `:97-104`: soften to "if you believe the remedy is wrong, return `remedy-rejected`".
- **`model-routing.md`** outside the review-sizing span: `:170-225` (the session-model branches and
  the escalate-up rule, stated three times) becomes one section. The cost rationale moves to
  evidence. Trim the intro at `:3-30`.
- **`chain-merge.md`.**
  - `:123-208`: shrink the CI-watch narration.
  - `:219-225` and `:261`: plain wording with the reason. Keep the `ALLOW_PR_MERGE=1` rule, since a
    guard hook depends on it.
  - `:241-248`: state `ALLOW_DESTRUCTIVE_GIT` once.
  - `:34-43` "do not re-run hoping for 0" stays.
- **`ship.md`.**
  - `:5-21`: becomes "run `ship_check.py`, act on the first line", keeping the exit-2 stop.
  - `:34`: drop the "never skip" clause.
  - `:44-48` (`Measured-by`): rule, format and two exits only, as an honesty rule.
- **`bash-discipline.md:29-41`** duplicates `conflict-resolution.md` section 2. Delete it and keep
  the pointer.
- **`runtime-rules.md` sections 2-4** (head/tail, batching: default model behaviour) become one line
  each.
- **`skill-authoring.md`** is guidance for this repo's own authors and nothing loads it at runtime.
  Move it to `DEVELOPER-GUIDE.md` or `docs/`, and fix the reference at `spec-to-pr/SKILL.md:215`.
- **`past-offenses.md`** merges into `spec-to-pr/references/design-tradeoffs.md`. Fix
  `spec-to-pr/SKILL.md:14,215`.
- **The shared plain-text question rule** goes in `runtime-rules.md` or a small new reference.
  Source: `shape-decision/references/question-form.md:40-42` (the four-option cap cannot carry pros,
  cons and a recommendation). The rule is: ask in plain text with options, their effects and a
  recommended pick. Convert `precheck.md` and `turn-liveness.md` to it.
- **`turn-liveness.md`:** a plain-text question to the user is a legitimate turn end. It replaces
  the `AskUserQuestion` case.
- **`git_state.py:39`** has a docstring naming `AskUserQuestion`. Update it to "ask the user".

Read first (not yet read in full): `blocking-findings.md`, `required-permissions.json`, the
`_shared/*.py` docstrings this item cites, `README.md:70-85`.

Acceptance:
- `measure_load.py` shows `_shared/references` down by at least 3,500 words.
- Every rule removed from a duplicate still exists once and is reachable by pointer.
- The pinned tests pass.

### 4. spec-to-pr-multi-pr-diet: spec-to-pr and multi-pr skills and references
Next step: `/cla:lite-pr`. depends_on: shared-references-diet.
Owns: `skills/spec-to-pr/**` and `skills/multi-pr/**`, except the passages item 3 owns.
Test pin: `consistency/test_chain_obligation_carry.py`.

Findings:
- **Revise (`spec-to-pr/references/revise.md`).**
  - `:55-73`: shrink the opt-in Workflow script to 3 lines and move it to a reference.
  - `:93-123`: collapse the round-N sibling enumeration and drop the re-run of the agent's grep,
    which is double work.
  - `:165,171,173`: state INT-CAP and INT-SYC "done needs defect-gone evidence" once.
  - `:183-204`: keep the mutation recipe, since it protects files, but cut the repetition at
    `:198-204`.
  - `:9-13`: state the base-drift honesty line once.
  - `:127,136,142`: state "a blocking finding never exits unaddressed" once.
  - `:39`: drop the routing recital and point to `model-routing.md`.
- **`spec-to-pr/SKILL.md`.**
  - `:37`: "Skip TaskCreate here; the checkboxes are the task list".
  - `:39`: becomes "a non-zero exit means the repo state is unknown, so ask; exit 1 is
    fail-closed".
  - `:46`: add "except the structural faults named below".
  - `:47`: becomes "do not … (publishing is outside this skill)", naming the pre-push hook.
  - `:141,149`: define the merge-base plus status recipe once.
  - `:169`: becomes "run Propose to Handoff without confirmation; pause only for the exceptions
    below".
  - `:215`: trim the references list.
- **`multi-pr/SKILL.md`.**
  - `:42`: state merge-before-next once and make `:66,70,87` pointers.
  - `:64-71,81-87`: cut the invariants stubs that restate references.
  - `:39`: `ALLOW_DESTRUCTIVE_GIT` gains its reason (an unattended prompt stalls).
- **`change-loop.md`.**
  - `:9` resume check: becomes a decision table.
  - `:13-21,53-58`: drop the restated `--inherits` semantics.
  - `:49-51`: merge into one rule.
  - `:73,84-90`: keep the counted-none rule and cut its rationale.
  - `:100-114`: becomes 3 bullets.
  - `:123-127`: becomes 2 lines.
  - `:171` against `SKILL.md:93-95`: state resume once.
- **`archive.md`.**
  - `:36-40`: the validate outcomes duplicate `change-loop.md:106-110`. Give them one home.
  - `:5-14`: merge with `SKILL.md:113`.
  - Delete `:70-72`.
- **`handoff.md`.**
  - `:7-27,16-25,31-37`: state the report sections, Deferred headings and PR-body format once.
  - `:66-68`: keep the merge-line gating and make `SKILL.md:200` a pointer.
  - `:74-84`: becomes 2 lines.
  - Delete `:100`.
- **`discover-and-gate.md`.**
  - `:29-46,120-134,137,149`: move the incidents to evidence.
  - `:19`: becomes "run this check once before Phase 2; otherwise a missing cited section surfaces
    mid-run".
  - `:138,153-161`: trim.
  - `:141-147`: keep here and make `SKILL.md:67-71` a pointer.
- **`cleanup.md`.**
  - `:11-15`: becomes 3 lines plus the hook pointer. `:9`, the deletion-safety listing, stays.
  - `:17,19`: state no `-D` and no `ALLOW_DESTRUCTIVE_GIT` once, with the reason.
- **Plain-text questions** in `spec-to-pr/SKILL.md`, `archive.md`, `scope-asks.md`,
  `multi-pr/SKILL.md`, `change-loop.md` and `discover-and-gate.md`.

Read first (not yet read in full): `design-tradeoffs.md`, `implement-delegate.md`,
`implement-checks.md`, `workflow-diagram.md`, `branch-and-pr-base.md`, `concurrent-runs.md`,
`scope-asks.md`, `test-notes.md`.

Acceptance:
- `measure_load.py` shows the two skills down by at least 4,000 words.
- Every protected rule is still present once.
- The pinned test passes.

### 5. lite-pr-family-diet: lite-pr, multi-lite, multi-spec, review-change
Next step: `/cla:lite-pr`. depends_on: shared-references-diet.
Owns: `skills/lite-pr/**`, `skills/multi-lite/**`, `skills/multi-spec/**` and
`skills/review-change/**`, except the passages item 3 owns.
Test pins: `consistency/test_multi_lite_policy_names_agree.py`, `test_run_notes_stay_local.py`,
`tests/skills/lite-pr/test_lite_pr_rules.py`, and the
`test_verdict_seconding_trigger.py` lines that pin review-change text, if any.

Findings:
- **`review-change/references/checklist.md`.**
  - `:218-226`: INT-CAP and INT-SYC become 2 sentences, "a finding closes on quoted evidence the
    defect is gone".
  - `:80-88`: keep the grounding rule and drop the rhetoric; the empirical-fidelity part becomes 2
    sentences.
  - `:82`: shorten to about 40%.
  - `:3,28,31,38`: "make review-behaviour changes here".
  - `:239`: keep the rule and cut the justification.
  - `:241-242`: "keep the report to one screen".
  - `:117-132`: tighten. NOT ADDRESSED stays Critical.
  - Keep the `<!-- enumerates-checks -->` markers.
- **`review-change/references/dispatch.md`.**
  - `:15,26,60,96`: say "COMPLETE text, do not re-read" once.
  - `:52-54,121-123`: state `[Open]` once.
  - `:44,113`: the hidden-claims paragraph becomes a pointer to `checklist.md:58`.
  - `:13`: becomes a pointer to `model-routing.md`.
- **`lite-pr/SKILL.md`.**
  - `:132`: move the reviewer dispatch paragraph to `references/review-dispatch.md` and leave 3
    lines.
  - `:145,150`: drop the self-read of the diff; keep "one pass, second only for a protected-area
    fix".
  - `:103,108,159`: state the stop list once, in Autonomy.
  - `:42,53`: "post the plan as text (ExitPlanMode would be an approval gate)".
  - `:59,62`: state positively.
  - `:87`: "treat any path not clearly docs as source-affecting".
  - `:161-171`: cut the duplicate sibling comparison.
  - Delete `:77` (the TaskCreate nudge).
  - `:118`: becomes a pointer to `git_state.py`.
- **lite-pr references.**
  - `references/review-fix-weight.md`: the story goes to evidence; keep the one-line report rule in
    `SKILL.md`.
  - `state-the-cause.md:3-10`: keep bullets 1 and 4.
  - `regression-test-first.md`: merge into `_shared/references/test-quality.md`, which item 3 has
    already landed; the pointer edit is this item's.
  - `measured-by.md:9-15`: move the incident numbers to evidence and keep the rule.
  - `red-gate.md:7,22`: "for long logs read the first error and the summary".
- **multi-lite.**
  - `SKILL.md:32-49` against `85-93`: one statement per rule.
  - Resume is stated in `candidate-loop.md` step 2, `SKILL.md:48,81-83` and `candidate-loop.md:106`:
    keep step 2.
  - `phase4-and-log.md:5-9`: delete.
  - `phase4-and-log.md:19`: point to the step outputs.
- **multi-spec.**
  - `SKILL.md:22,28`: "Commit and push each change right after validating it; this limits loss to
    one change".
  - The push post-check appears in `SKILL.md:31-32`, `phases.md:44-50` and `authoring-brief.md:86`:
    keep it in `phases.md`.
  - `phases.md:15,40` against `plan-schema.md:3`: one copy.
  - `plan-schema.md:46-48`: 2 sentences.
  - `review-gate.md:22`: drop the history.
  - `review-gate.md:62-70`: becomes a pointer.
  - `authoring-brief.md:64-65`: drop the agent's second warning; the orchestrator's post-check stays.
- **Plain-text questions** in `lite-pr/SKILL.md`, `multi-lite/SKILL.md`,
  `multi-lite/references/candidate-extraction.md` (the Phase 1c gate), `multi-spec/SKILL.md`,
  `multi-spec/references/phases.md` and `review-change/references/checklist.md`.

Acceptance:
- `measure_load.py` shows the four skills down by at least 3,000 words.
- The `<!-- enumerates-checks -->` markers are intact.
- The pinned tests pass.

### 6. small-skills-diet: the other 14 skills
Next step: `/cla:lite-pr`. depends_on: shared-references-diet.
Owns the following, except the passages item 3 owns:
- `skills/cla-setup/**`, `annotate/**`, `autopilot/**`, `checkpoint/**`, `codify-learnings/**`,
  `diagnose/**`, `feedback/**`.
- `new-worktree/**`, `project-review/**`, `report-upstream/**`, `right-model/**`,
  `save-permissions/**`, `shape-decision/**`, `spec-to-pr-retro/**`.

Test pins: `consistency/test_cla_setup_spec_map_scaffold.py` and
`tests/skills/report-upstream/test_report_upstream_spec.py`.

Findings:
- **Questions (owner decision: plain text everywhere).**
  - `autopilot`, `cla-setup`, `report-upstream`, `diagnose`, `feedback` and `right-model` stop
    using `AskUserQuestion` and point to the shared rule from item 3.
  - `shape-decision/references/question-form.md:40-42` keeps its reason and points to the shared
    rule.
  - If the `report-upstream` spec requires the tool, edit it in place.
- **cla-setup.**
  - `:99-120,199,280-286,334-346`: state the never-clobber contract once. It stays, as a user-file
    rule.
  - `:101-112`: becomes "Guard with `[ -e ]` because a bare `>` truncates an existing file".
  - `:294`: "It should exit 0".
  - `:222-230`: delete the justification.
  - `:79-98,300-325`: trim the fallback prose; keep the protected-file verify.
- **autopilot.**
  - `:32-33`: "No release or deploy: both need a separate yes".
  - `:146`: keep the rule and add its reason.
  - `:141`: drop "when in doubt".
  - `:186-196`: move the Copilot section to a reference.
  - `:109-123`: becomes a pointer to `chain-merge.md`.
- **save-permissions.**
  - `:32,40,42`: "use the merge script; a Write rewrite risks losing entries".
  - Delete `:28` and `:44`.
- **project-review.**
  - `:12-16,24,30,36,46,58-66`: one "read each step's reference first" line.
  - `:24`: "complete this before Step 2 because each agent takes its output".
  - `:36`: "dispatch all five in one message".
  - `:42`: becomes a pointer to `model-routing.md`.
  - `review-agents.md:22,28`: "should", with the reason.
  - `baseline-checks.md:7,20`: becomes 3 lines.
- **shape-decision.**
  - Delete `:20`.
  - `:30-57,67,73`: keep the axes and drop the quote ceremony and the two-pass cold check.
  - `:49`: "carry earlier facts forward so a settled concern is not asked again".
- **annotate.**
  - `:100-103`: soften.
  - `:200-234`: state the document-never-written rule once. It stays, as a user-file rule.
  - `:122-134`: "report what was built, the URL and how to stop it".
- **diagnose.**
  - Delete `:13-24`.
  - `:156-173`: one line; the lockstep note moves to `DEVELOPER-GUIDE`.
  - `:60-62,95-97`: state the fallback (report and hand back) instead of a hard stop.
- **codify-learnings.**
  - Delete `:105-109`.
  - `:129-134`: drop the count check.
  - `routing.md:65-103`: keep 6-8 prompts.
- **report-upstream.**
  - Delete `:134-142`.
  - `:42-44`: keep as one sentence, as an honesty rule.
- **new-worktree.**
  - `:18,47-52,101-105`: "run the steps as written; investigate only when an output looks wrong".
  - `:20-33,79-90`: drop the recovery tips and the history.
  - `:107-112`: becomes a pointer.
- **feedback.**
  - `:10-25,56-63`: state `notes.md` ownership once.
  - `:25`: "create the file first so a crash loses nothing".
  - Delete `:34-38` and the stale `:56,61`.
- **checkpoint.**
  - Merge `:19-25` and `:89-95`.
  - `:24`: add "because the file may be committed".
- **right-model.**
  - Delete `:71-73`.
  - `:16-20,37-47`: trim.
- **spec-to-pr-retro.**
  - `:42`: "Edits go to skill prose only; specs and scripts have their own proof checks".

Read first (not yet read in full):
- annotate's two references and `diagnose/references/strategies.md`.
- The cla-setup references: `facts-file`, `overlay-reconcile`, `openspec-rules`,
  `ledgers-and-run-notes`, `spec-map-scaffold`.
- `project-review/references/aggregate-and-report.md`, `review-criteria.md`, and
  `review-agents.md` from `:80` on.
- `new-worktree/references/path-casing.md`.

Acceptance:
- `measure_load.py` shows these skills down by at least 2,500 words.
- The never-clobber and document-never-written rules are each present once, with their reason.
- The pinned tests pass.

### 7. repo-docs-tidy: CLAUDE.md, DEVELOPER-GUIDE, README
Next step: `/cla:lite-pr`. depends_on: spec-to-pr-multi-pr-diet, lite-pr-family-diet,
small-skills-diet.
Owns:
- `CLAUDE.md` (except the ledger bullet item 1 changed).
- `DEVELOPER-GUIDE.md`.
- `.claude/plugins/cla/README.md`.
- `.claude/skills/release/SKILL.md` (duplicate lines only).
- The `docs/evidence.md` index.

1. `CLAUDE.md`:
   - Keep "run each gate once" only in the table row.
   - Move the four "When a batch is run…" bullets to the mutation docs (`plugin-tests/mutants/`
     README or `DEVELOPER-GUIDE`), leaving a pointer.
   - Check 4 ("break the fix by hand") stays for blocking-finding fixes and guard-hook rewrites, as
     written. Only trim its wording.
   - Re-check the session-model sentence against `model-routing.md` as item 3 left it.
2. `DEVELOPER-GUIDE.md:29`: point to `CLAUDE.md` for `-n 4`. Update §11 for any file items 3-6
   moved or deleted (`skill-authoring.md`, `past-offenses.md`, `review-fix-weight.md`). Check the
   counts it states.
3. README:
   - `:408-412`: move the stale "hook wiring first ships in `cla--v2.3.0`" note to the changelog.
   - `:44,130-133`: move the long guard descriptions out of table cells.
   - Update any skill or reference it names that moved.
4. A published tag is never moved: it stays in `CLAUDE.md` and `release/SKILL.md`, as a protected
   rule. Remove only verbatim duplicates beyond those.
5. Run the docs sweep (`pytest plugin-tests/sweep`) once and fix what this batch broke.

Acceptance: the docs sweep passes, and every doc pointer resolves.

### 8. reviewer-agents-recall: reviewers report every real defect, tagged (owner decision; OWNER GATE)
Next step: `/cla:lite-pr`. depends_on: repo-docs-tidy.
Owns:
- `.claude/plugins/cla/agents/*.md` and `com.github.copilot/agents/*.agent.md`.
- The caller-side filter text in the skills that read reviewer output: `lite-pr` review, `spec-to-pr`
  Revise, and `_shared/references/blocking-findings.md` if needed.
- `openspec/specs/review-agents/spec.md` lines that state reporting rules.

Test pins: `consistency/test_copilot_agents_agree.py`, plus any agent-text test found by grep.

1. All five reviewers (`code-reviewer`, `silent-failure-hunter`, `comment-analyzer`,
   `pr-test-analyzer`, `type-design-analyzer`) report every real defect, each tagged
   `confidence: grounded|suspected`, and still cite the line. Remove the precision-first lines:
   - `code-reviewer.md:40` (skip pre-existing problems), `:46-47` ("worse than a miss: say nothing")
     and its severity anchoring.
   - `comment-analyzer.md:42,51` ("Critical is reserved").
   - The "Confidence" sections of `silent-failure-hunter.md:43-45`, `pr-test-analyzer.md:~39-41`
     and `type-design-analyzer.md:~40-42`.

   Pre-existing problems are reported with a `pre-existing` tag. "An empty list is a valid result"
   stays.
2. The caller filters. Only grounded blocking findings block a merge or count as blocking in a fix
   round. Suspected and pre-existing findings go to the report (or `TODO.md` per the repo's
   convention).
3. `doc-sweeper.md:14,32,44,47,50,52` and `fact-gatherer.md:47-61`: calm the wording and give the
   reason. Keep the footer contract. Cut the body "When to invoke" sections
   (`fact-gatherer.md:20-28`, `doc-sweeper.md:16-27`) to one example each.
4. `repo-reviewer.md:14-15`: keep the untrusted-text rule (security) and add the reason.
5. Copilot agent files stay in sync with `agents/`. `test_copilot_agents_agree.py` passes.
6. **Before/after comparison (the owner gate).**
   - Pick 5 merged PRs from `git log` whose review found defects. Use the PR bodies and the
     `cla.io/retro` run notes to find them.
   - Run the old agent text (from base) and the new text against each diff, with the same model and
     the same diff files.
   - Put a table in the PR body: findings per PR by confidence, known real defects caught (old vs
     new), and new false positives judged by hand.
   - Leave the PR open. Do not merge it.

Acceptance: the PR body carries the comparison table, and the PR is open and unmerged at the end
of the run.
