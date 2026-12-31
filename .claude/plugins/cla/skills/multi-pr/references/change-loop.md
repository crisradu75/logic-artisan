# change-loop — Phase 3 per-change procedure + resume mechanics (full)

Phase 3's procedure for driving each change to done-and-merged, plus the resume mechanics.

## Per-change loop

For each change in the confirmed order:

1. **Resume check.** Before invoking `/cla:spec-to-pr`, check whether this change is already done. `<run notes>` is this chain's notes file, the one holding its `## Chain start` line (`SKILL.md` Phase 2). For an archived change (`openspec/changes/<name>/` gone), first run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" resume --notes <run notes> --id <name> --base <base-branch>`. It reads the PR by the row's `pr_number` and compares its head with the recorded `head_sha`, so a reused branch name cannot pass an older PR off as this one (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md`, "Find which leftover local branches merged"). Take the first row that matches:

   | Change state | Action |
   |---|---|
   | Archived, `OK resume merged` (merged into `<base-branch>` at the recorded `head_sha`) | Record `status: merged` and the `merge_commit` its first line names. Delete its branch on GitHub if it is still there (`chain-merge.md` "Record the head", after `OK resume merged`). Done: mark its task complete, go to the next change. |
   | Archived, `OK resume open`, row `status` `open — rejected remedy held: <finding>` | Not done; keep the status (step 3). A later change needs it merged → Tier A halt (step 3), blocker (d). None does → go to the next change; the final report lists it. |
   | Archived, `OK resume open` (open at the recorded `head_sha`), row `status` `enforced` | No later change needs it merged → Done: mark its task complete, go to the next change. One does → step 5 with the recorded `head_sha`: per `chain-merge.md` "Record the head", a moved head is never merged, and neither is one with no recorded `head_sha`. |
   | Archived, `OK resume open`, any other `status` | The session died between step 3 and step 4b, so step 4's findings and step 4a's rows are lost. **Never infer them fixed.** The reason is `findings lost on resume`: a change a later one needs merged is a Tier A halt (step 3); an independent one is left open with that reason in its row. |
   | Archived, `PR closed without merging` | A later change needs it merged → Tier A halt (step 3). None does → not done: write that reason in its row, report it, and go to the next change. |
   | Archived, `merged at a head this run did not check` | Write that reason in its row. It does not count as merged (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/cleanup.md`, "Merged outside this run's checks"). A later change needs it merged → Tier A halt (step 3). None does → go to the next change. |
   | Archived, any other result: no notes row or no PR on it, `recorded PR not found` (reason `PR not found`), another reason exit 1 prints, or `chain check could not run: <first line>` on exit 2 | Not done, with that reason in its row. A later change needs it merged → Tier A halt (step 3). None does → go to the next change. **Never step 2,** because spec-to-pr on an archived change would propose a new change from the bare name. |
   | Not archived, with an open PR and a recorded `head_sha` | Before step 2, `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" resume --notes <run notes> --id <name> --base <base-branch>`. Only `OK resume open` goes on. `OK resume merged` → record `status: merged` and the `merge_commit` its first line names, and delete its branch as in the row above; it is Done (mark its task complete) and is not handed back. A different head is `head moved since review`; that, any other reason exit 1 prints, and `chain check could not run: <first line>` on exit 2 are each a Tier A halt if a later change needs it merged, else left open with that reason. |
   | Not archived, anything else | Step 2. |

   A change not yet archived is never Done, whatever its PR state, with one exception: `OK resume merged` in the row above, where it merged at the recorded head and is not handed back. Otherwise it is mid-flight.

2. **Capture a real start timestamp** — `date -u +%Y-%m-%dT%H:%M:%SZ` via Bash, a genuine wall-clock reading, not a guess — and record it against this change in the per-run running-notes file, with `status: running` in its row. Then **run `/cla:spec-to-pr` on this change**, passing through the Phase 1 caps: `Skill(cla:spec-to-pr, args="<name> --unattended --review-rounds N --pr-rounds N --test-rounds N")`. Let it run its full Propose → Review → Implement → Test → Ship → Revise → Archive → Handoff cycle uninterrupted — do not intervene mid-phase.

   **Inherited-obligation clause.** Before invoking, collect the `## Carried obligations` rows whose *owed by* column names THIS change. **Read every running-notes file, not just this run's** (`ls cla.io/retro/multi-pr-run-notes-*.md` and grep the set), because the files are dated and an earlier session's rows may sit in another one, which is the resume path this exists for. A change name is unique across `openspec/changes/`, so selecting by *owed by* picks up no unrelated row.

   Each row becomes one `<token> — <failure>` entry, all in one argument: `Skill(cla:spec-to-pr, args="<name> --unattended --inherits '<entry>; <entry>' --review-rounds N --pr-rounds N --test-rounds N")` (`<inherits>` per `${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/SKILL.md`). No rows owed by this change → omit the flag. This is the only place the rows are read back, so a row never turned into a flag bought nothing. The `;`-separated entries number the rows owed by this change plus the cites the recheck below hands on; step 3 counts the verdict lines against it.

   **Re-position HEAD first.** When the previous change left HEAD on any feature branch, move it before invoking, or Ship's preflight fails loudly on "any other branch". In the primary clone: `git checkout <base-branch>`, then `git pull`. In a dedicated worktree that checkout fails (the primary clone holds `<base-branch>`), so cut the change's branch directly instead: `git fetch origin <base-branch>`, then `git checkout -b <branch> origin/<base-branch>` (`<branch>` per spec-to-pr's own resolution); Ship's preflight then takes its "already on `<branch>`" arm. A failed pull or fetch here halts the run (`chain-merge.md`, "Bring the local base up to date").

   **Recheck cites, after re-positioning HEAD, once per change.** A later change was written before the earlier merges, so a `path:line` cite in its `tasks.md` or `design.md` may now point at moved or deleted code. Skip it only when the chain-start `<sha>` equals `origin/<base-branch>` (nothing merged yet). Do not skip by position, since a resume's first change may follow merged ones.

   **Never run it twice on one change.** `--fix` rewrites cites to merged-tree line numbers, and a second run would move them again. So first grep **every** `cla.io/retro/multi-pr-run-notes-*.md` for this change's `cite recheck:` record. Found → reuse its rows for `--inherits` and do not run the script. A record holding only `started` means a run was cut off after it may have rewritten cites: do not run it again; record `cite recheck: unchecked — interrupted` and continue. Not found → take `<sha>` from the `## Chain start` line chosen by "Record the chain-start commit once" in `references/discover-and-gate.md`, write `cite recheck: started <sha>` in this change's row, then run from the repo root:

   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/skills/multi-pr/scripts/check_cite_drift.py --since <sha> --ref origin/<base-branch> --fix openspec/changes/<name>
   ```

   Replace the `started` record with `cite recheck: <sha>`, the script's stderr summary and every row it printed, **before** invoking `/cla:spec-to-pr`. Then:

   - **Exit 0:** nothing to hand on. `--fix` has rewritten each drifted cite. Those edits ride into this change's PR, because Ship stages the change directory. `unchecked` rows stay in the record and are not handed on.
   - **Exit 1:** each `gone` or `ambiguous` row becomes one more `--inherits` entry: `<path> — cite <cite> is <status> after earlier merges, so it is HONOURED only once the cite names the code it meant or its task no longer needs it`. The token is the cited file's path, because Step 2b greps for it and a corrected cite no longer holds the old number. The cite in the failure half tells two entries for one file apart. Keep `;` and `'` out of the entry: `<inherits>` splits on `;`.
   - **Exit 2:** the check did not run cleanly. Record `cite recheck: unchecked — <its stderr>`, keeping any rows it printed, and continue. Rows printed before a failed write are still handed on, and the stderr names the files already written. Review still reads the cites, as it did before this check existed.
   - **No `## Chain start` line names this change** (a chain started before this check existed): record `cite recheck: unchecked — no chain start` and continue. Never substitute today's `origin/<base-branch>`.

3. **Record the head, then read the Handoff report.** When `/cla:spec-to-pr` returns, read its `Stopped:` and `Scope finding:` lines first, as the block below says. A run with a `Stopped:` line never gets `pr-open`: if it opened a PR, still record its `branch`, `pr_number` and `head_sha` ("Record the head"), so a resume and the cleanup list find that PR, and set the status the block below gives it. Once it returns with a PR open and no `Stopped:` line, first read the Handoff Test row's full-gate line (`full gate: green|red on <sha>` or `skipped (<reason>)`) and record the gated commit as `gated_sha`, with its green or red result, in this change's run-notes row, since the pre-merge gate in `chain-merge.md` reads them from the notes, not from context; then record this change's `branch`, `pr_number` and `head_sha` in the running notes, per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` "Record the head", and set its `status` to `pr-open`. Record the head again after every later `/cla:spec-to-pr` call on this change in steps 3–4, since that call may have pushed. Two failure tiers, handled differently:

   **The report's `Stopped:` and `Scope finding:` lines** (the report fields of `/cla:spec-to-pr`'s "Interface"; the run was `--unattended`, so it asked nothing):
   - `Stopped: scope` or `Stopped: investigation-first` → the change cannot be implemented as written: blocker (f) of "Mid-chain blockers" below.
   - Any other `Stopped:` line (`archive`, `git state`, `permissions`, `working tree`, `change`, `flags`) → Tier A, below, with the status `halted — <that line>`.
   - Each `Scope finding:` line → a labelled GitHub issue, as "Mid-chain blockers" says of a non-blocker; the run went on at full scope, so the chain continues.

   **Tier A — structural failure (halt the chain here).** Ship never opened a PR (branch collision, permission decline, push failure), Archive didn't reach the PR (its push verification failed, or its validation stopped the run with `Stopped: archive`), `git_state` returned non-zero and wasn't cleanly resolved, any other `Stopped:` line above, or, later, step 5 could not merge a change a later one needs merged. The change is then not safe to depend on: stop, surface the Handoff report and the specific failure, and touch no later change in the sequence.

   **A halt still owes a full status enumeration,** because Phase 4 never runs on this path and a partially applied chain must not read as a cleanly stopped one. Before stopping, print every change in the planned sequence under exactly one of:

   - **Shipped** — PR number, and whether it merged.
   - **Halted here** — this change, its structural failure and the branch/PR state it left behind.
   - **Never attempted** — the changes after it, named, and stated as untouched (no branch, no PR, nothing to undo), which is what makes a re-invoke safe.
   - **Outstanding obligations** — every `## Carried obligations` row owed by a never-attempted change, reprinted in full, since no shipped PR carries them.

   Then list every entry under `## Spec proof` in the running notes, with its lines, merged or not.

   **Tier B — content findings (fix, don't halt).** Revise applied, deferred or left open blocking findings; Test needed retries; a review round exhausted its cap with residue. This is normal operation: proceed to step 4.

   **Under every policy, including spec-to-pr's own triage, do not run step 5's merge for this change while either of these stands, because nobody accepted the risk it carries:**
   - **A non-empty "Rejected remedies, still open"** in the Handoff report (read the section, not the glyph: it arrives as an ordinary `warn`). The defect is real and unfixed. Resolve it by re-deciding the remedy and fixing it. Otherwise leave the PR open, write `status: open — rejected remedy held: <finding>` in its row (step 4b keeps it, and a resume never reads it as Done), and hold it for the final report, where the user may accept it explicitly (it then becomes a Deferred-Known-Issue with a rationale). Do not ask mid-chain unless a later change needs this one merged (then it is a Tier A halt, blocker (d)). It is the one exception to filing a non-blocker as a GitHub issue ("Mid-chain blockers" below), because only the user's decision resolves it. Never merge past it because the policy is loose.
   - **A review that did not happen:** a dispatched reviewer that still replied `no diff reviewed` after its re-dispatch, or did not return at all (`revise fan-out shortfall`). It clears once that reviewer has been dispatched again on the PR's diff, has reported, and its blocking findings are settled.

   Either one left unresolved leaves the PR open and named in the batch report; a change a later one needs merged is then a Tier A halt.

   **Confirm each handed-on cite is gone from the change.** Step 2b's grep on a path always matches, so a `HONOURED` verdict alone does not show a dead cite was fixed. After `/cla:spec-to-pr` returns, run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/multi-pr/scripts/check_cite_drift.py --list <change-dir>` on the change's directory as the PR head holds it: `openspec/changes/archive/<date>-<name>/` once archived. It prints every cite, one per line with any leading `./` removed, and a count on stderr. Compare each handed-on cite with its `./` removed too.
   - **A non-zero exit** means the confirmation did not run, for example on the wrong directory. Fix the path and run it again; never read its empty output as "all gone".
   - **A handed-on cite still listed** is a Tier B finding, fixed through step 4, unless its Review verdict line says `HONOURED` because the code it means is still at those lines, edited in place.
   - **A handed-on cite rewritten into a form `--list` does not recognise** (`#L12`, `:12,14`, an en-dash range) is not shown fixed: read it.

   **Count the inherited-obligation verdict lines against the entries you passed.** When step 2 passed `--inherits`, the Handoff report carries one `HONOURED / VIOLATED / NOT ADDRESSED` line per entry. **Fewer lines than entries is a Tier B finding, not a pass,** because the run did not answer for an obligation. Resolve it through step 4: re-run the change with the same `--inherits` (spec-to-pr's "Resume / dry-run" runs Step 2b even when the probe skips Review), record the head again (`chain-merge.md` "Record the head"), then fix each non-`HONOURED` entry. A `VIOLATED`/`NOT ADDRESSED` line spec-to-pr already applied as a Critical needs nothing more here: this check is for the missing line.

4. **No-unresolved-issues enforcement (under the blocking-findings default and the full-severity policy; not under spec-to-pr's own triage).** If the Handoff report's "Deferred Known Issues" or **"Rejected remedies, still open"** sections are non-empty — or, under the full-severity policy only, "Deferred to TODO.md" holds Suggestion-level or non-blocking residue — don't accept that as final. Under the default, Suggestions stay recorded in `TODO.md` and are not fixed here:
   - For each deferred finding in scope (blocking findings, plus Suggestions and non-blocking findings under the full-severity policy), actually fix it: read the finding, make the Edit, and re-verify narrowly (re-run the specific test/check the finding was about, not the whole suite yet).
   - Stage and commit the fix on the **same feature branch** (`fix: resolve deferred findings`, following `/cla:spec-to-pr`'s own commit-message-shape convention), after the standard `git_state` check. Push it, then run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/_shared/scripts/chain_check.py" fix-pushed --notes <run notes> --id <name>`, the three commit checks in `chain-merge.md` "Record the head", which make it the new `head_sha`. A failed check leaves the finding unresolved, with the reason its first line prints (`fix not committed` or `push not verified`, or `chain check could not run: <first line>` on exit 2): a change a later one needs merged is a Tier A halt (step 3); an independent one is left open with that reason in its row.
   - Re-run the change's full gate (this repo's own build/lint/test commands from `cla.io/project-facts.md`, plus its local-infra-dependent hard gate if the change touches the tables/surfaces it covers) before considering the change done. Under `Full gate: final-commit-only` in `cla.io/project-facts.md` (`/cla:spec-to-pr` Test), re-verify narrowly only: the full run is `/cla:spec-to-pr`'s post-Archive gate, which the pre-merge gate in `chain-merge.md` reuses when the head is the gated commit or that commit plus Handoff's two closing commits. A fix committed here moves the head past that run, so such a change a later one needs merged gets a fresh full gate at the merge; one that nothing needs is left open, and the chain report names it as not fully gated at its final head. If `cla.io/project-facts.md` lacks a fact this skill needs and this skill's overlay exists, the overlay may still hold the fact from an older setup: tell the user "run /cla:cla-setup to move it".
   - **If the change has already merged** (say the policy tightened mid-chain), do not push to `<base-branch>`, because a direct push skips review: follow `chain-merge.md`, "A fix needed after a merge".
   - A deferred finding genuinely out of scope for this change (a design change, or another change's work) is not a blocker ("Mid-chain blockers" below): file it as a labelled GitHub issue with the finding and its options, name it in the running notes and the final report, and continue. Never accept it silently or downgrade it back to "deferred is fine".

4a. **Record the obligations this change creates for later changes in the chain.** Runs once per change, after step 4 and before step 5, so it sees the change as it FINALLY is.

   **Derive from what the change became, not from what it proposed,** because its own Review and step-4 fix rounds are where these obligations get created. Three sources:
   - the blocking findings this change's Review and Revise rounds applied that ADDED a stored field, column, response key or required behaviour;
   - the change's final diff, `git diff origin/<base-branch>...HEAD --stat`, read only for the files where it added persisted state or a response shape;
   - **every finding step 4 set aside as out of scope for this change, belonging to a different change.** It names the downstream change outright, and neither other source shows it (not applied, no diff).

   An obligation is any such addition **this change does not itself consume**. For each, append a row under a `## Carried obligations` heading in the per-run running-notes file:

   ```
   | <grep token> | created by <this change> | owed by <downstream change> | <the one-line failure if it is dropped> |
   ```

   - **The token is a literal string a later `grep` will match**: the field name as spelled in code, not a description.
   - **Name the downstream change explicitly**, or write no row: "whoever ships the UI" cannot be carried.
   - **Zero obligations is written as its derivation, never the bare word,** because a bare `none` is satisfied by typing it. Write the counts the three sources produced, each with its command:

     ```
     | none | <this change> | — | derived from <A> applied blocking findings, <B> file(s) in `git diff origin/<base-branch>...HEAD --name-only`, <C> out-of-scope deferrals |
     ```

   Done when `## Carried obligations` names this change, with ≥1 row or a counted `none`.

4b. **Validate the live spec set — BEFORE the merge, not after.**

   ```
   openspec validate --specs
   ```

   It covers what changed after spec-to-pr's Archive validated: step 4's fix rounds and any hand-resolved conflict in a materialized spec. Run it here, while **the branch is alive and the PR is open**, because step 5's merge deletes the branch and leaves nothing to fix on. Read the output as `${CLAUDE_PLUGIN_ROOT}/skills/spec-to-pr/references/archive.md` §3 says ("Reading `openspec validate --specs`"), with one difference: a `✗ spec/<cap>` here is a **Tier A structural failure** (step 3), because the next change's archive would abort on it; fix on this change's open branch and re-verify before step 5. A tooling fault is reported as one, not as a broken spec.

   **Passing → write `status: enforced` to this change's row.** It is the marker step 1 reads on a resume. Without it, a resumed chain cannot tell whether step 4's fixes and step 4a's rows were done, so it never merges the change. A row holding `open — rejected remedy held: <finding>` (step 3) keeps that status instead.

5. **Merge (only a change a later change needs merged).** Once the change is genuinely done (Tier A clean, Tier B findings resolved per step 4, live spec set clean per step 4b), read its edges under `## Sequence` in the running notes. Neither edge (no later change `depends_on` it, and it moved no shared environment state) → leave its PR open for the user and go to step 6.

   Otherwise run the pre-merge checks, the merge and its confirmation exactly as `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/chain-merge.md` states, from "Pre-merge checks" through "If the merge call fails". The full gate there is this repo's own build/lint/test commands from `cla.io/project-facts.md`, plus its local-infra hard gate if the change touches what it covers. Every `chain_check.py` call there takes this chain's notes file as its `<run notes>`, never another chain's. That file's outcomes, for this skill:
   - **`MERGED` confirmed** → record `merge_commit` in the running notes; only then mark the task complete.
   - **The reason is `conflicts`** → the base moved while this change was in flight. `git fetch origin <base-branch>`, then **merge** `origin/<base-branch>` into the feature branch (never a rebase or force-push), resolving per `${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/conflict-resolution.md` (name each side from its table before resolving, and check each resolved file's staged diff, `git diff HEAD --cached -- <file>`, against that intent before the merge commit). Re-run step 4b's `openspec validate --specs` on the merged tree, commit, push, and make that commit the new `head_sha` by `chain_check.py fix-pushed`, the three commit checks in "Record the head". Record in the running notes that the base moved and which files conflicted. Then run the pre-merge checks again from the top; their full gate runs on the merged tree. The hand-resolved merge is gated but not re-reviewed, so write `conflicts resolved, not re-reviewed` in the row's notes; the final report names it.
   - **Any other reason, or a refused merge** → this change cannot merge, and a later change needs it merged. That is a **Tier A halt** (step 3): print step 3's status enumeration, naming the reason, and start no later change. Never retry a merge hoping for green.

6. **Capture a real end timestamp** — `date -u +%Y-%m-%dT%H:%M:%SZ` via Bash — closing the window opened in step 2, so it spans the whole per-change loop (the `/cla:spec-to-pr` run, any step 4 fix round and step 5's merge). Record the delta in the running notes next to this change's Phase 1c prediction, and mark its task `completed`.

7. **Report progress:** the measured minutes against the Phase 1c prediction for this change's bucket (e.g. "operator-x: 72 min actual vs ~90 min predicted (large-extend)"), then the remaining-chain estimate as a range, nudged toward the run's trend so far. The user has no other way to gauge a long unattended run; a ballpark is enough.

Move to the next change in the sequence — **in the same message as step 7's report.**

This seam is where a chain stops silently: step 7's report and the next change's step-1 resume check
go in the same message (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/turn-liveness.md`).

## Mid-chain blockers

After the Phase 1b gate, "a blocker" is this closed list and nothing else, and each is surfaced as a
plain-text question (`${CLAUDE_PLUGIN_ROOT}/skills/_shared/references/runtime-rules.md`, "Asking the
user a question"):

- (a) a dependency cycle;
- (b) a prerequisite the chain cannot supply;
- (c) an irreversible or billed action outside what the gate authorised;
- (d) a Tier A structural halt;
- (e) local infra still unreachable after the self-remediation attempt, under the hard-block policy;
- (f) a change that cannot be implemented as written.

Everything else (a pre-existing bug a task surfaces, a reviewer re-opening an owner decision, a
product follow-up, a scope-trim suggestion that does not block the change in flight) becomes a
labelled GitHub issue holding the analysis and options, is named in one status line, and the chain
continues. The one exception is an open rejected remedy, which is held for the final report instead
(step 3).

**A background command the harness reaps for low memory is not a blocker either.** Retry the same
command after a bounded backoff (about 60 s, then about 180 s; two retries), record the attempts in
the running notes, and ask only once both retries fail. Confirming an unattended chain at the gate is
the standing authorisation for that bounded retry: it is what the harness's "do not start it again on
your own" notice is waiting for.

## Resume behavior

Re-invoking `/cla:multi-pr` (same arguments, or empty for auto-discover) after an interruption picks up where it stopped:
- Phase 1's discovery excludes already-archived changes.
- Step 1's resume check catches a change mid-flight, compares its head with any recorded `head_sha`, and hands it back to `/cla:spec-to-pr`, whose own probe ("Resume / dry-run") finds where it left off. **Re-build `--inherits` from step 2's clause on every such re-invocation,** because a resumed invocation is retyped from a summary and drops the flag most easily; spec-to-pr answers the entries even when its probe skips Review. Its cite entries come from the change's recorded `cite recheck:` rows, never from a new run of the script, whose `--fix` has already moved the cites.
- **The running notes are local working state:** gitignored, never added or committed. A resume without them (another machine, or the file deleted) falls back to GitHub state: step 1's chain check finds no row, so it marks no archived change Done and merges nothing. **It then stops before running any not-yet-shipped change that has an earlier change in the sequence** (an archived `depends_on` counts as one), since what an earlier change owes it is unknown. The stop prints step 3's status enumeration, says why, and names the two ways on: resume on the machine that holds the notes, or run the remaining changes one at a time with `/cla:spec-to-pr`.
- **Skip Phase 1's question gate only on a genuine same-session resume;** a fresh session always re-asks, because the user's earlier gate answers, merge authorization included, covered only the earlier run.
