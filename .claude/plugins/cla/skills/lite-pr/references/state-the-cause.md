# Diagnose means: state a cause before editing, not pick a plausible edit

Read this from the Test phase, at the failing-gate step, before the one fix. The one-fix budget bounds how many edits you make, not whether each has a reason: a change made without a stated cause is a guess that spends the whole retry. Before the `Edit`:

- **Name the cause in one sentence, specifically enough that the fix follows from it.** "The comparison is case-sensitive but the stored value is lower-cased by the column collation" is a cause. "There's a mismatch in the auth check" is a restatement of the symptom.
- **A fix that makes the check pass without explaining why it was failing is a symptom fix.** Loosening an assertion, widening a type, adding a try/except around the failing call, or bumping a timeout all turn the suite green without touching the defect. If the only account you can give is "this makes it more robust", treat the check as still failing, so it goes to the escalation or the halt, rather than shipping the suppression.
