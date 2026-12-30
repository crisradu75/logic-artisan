## Trigger

Security and data model: a new step merges pull requests, and a ledger gains a shape and fields.

## Decisions

**1. The writer works out the wall minutes; the caller only reads a clock twice.**
- Rejected: the skill writes the minutes, because a model gets date arithmetic wrong.
- Rejected: requiring the start time, because a value lost in a long run would cost the whole record.

**2. Token counts have two known sources, `subagents` and `session`, and an unknown count is left out.**
- Rejected: free source names, because two spellings would split one total.
- Rejected: an estimate, because the retro compares these numbers.

**3. The lite record holds five phases, their reasons and the review findings per round.**
- Rejected: flags, mode, asks and round caps, because nothing would read them.

**4. A lite run that opened no pull request writes no record.**
The line could only stay uncommitted on the base branch, where it blocks the next pull of a chain or is staged into the next run's commit.
- Rejected: `spec-to-pr`'s rule (append, leave uncommitted, say so), for that reason. The cost is that the summary counts only runs that opened a pull request, and it says so.

**5. The reader adds a key only when a record carries its data.**
- Rejected: always printing the new keys, because output for older records must stay byte-identical.

**6. The reader takes the lite ledger beside each spec-to-pr ledger and checks its lines against the writer's shape.**
- Rejected: a second retro skill, because a short summary does not need one.
- Rejected: naming each skipped line, because a repo may hold many lines from before the ledger was retired.

**7. A run ledger counts as a docs file for the test gate.**
Otherwise every docs-only change would carry a source path, and a chain would refuse to merge it in a repo that names no tests.
- Rejected: leaving it, for that reason.

**8. The merge step is one shared file that names the chain's sections and states only what differs.**
- Rejected: copying the steps, because two copies of merge checks drift.
- Rejected: a new script, because the chain's checker already compares the heads; a one-row notes file feeds it.

**9. The head to merge is the commit the run recorded at its own last push.**
- Rejected: reading it from GitHub as a chain does, because a commit pushed in between would pass as the run's own.

**10. The full gate always runs on the final commit, even for a docs-only change.**
- Rejected: the chain's two shortcuts (no source changed, or a green run followed only by bookkeeping commits), because this step must refuse unless the gate ran on the head itself. The cost: a repo that asks for one full gate pays for a second when it uses the flag.

**11. The guard's prompt is the user's confirmation, and the step never pre-answers it.**
- Rejected: taking the flag as the authorization, because the user has not seen the finished pull request when they type it.
- Rejected: a question in chat before the prompt, because it would ask twice.

**12. `--merge` with `--unattended` stops before any phase.**
- Rejected: ignoring one of the two, because the run would end differently from what was asked.

**13. A pull request whose review ran in an earlier session is not merged.**
- Rejected: trusting the resume check, because it has no record of open findings.

**14. The record says nothing about the merge.**
It is committed before the merge so that it merges too. `--merge` among its flags means asked for, not done.
- Rejected: a merge field, because it would need a commit on the base branch afterwards.
