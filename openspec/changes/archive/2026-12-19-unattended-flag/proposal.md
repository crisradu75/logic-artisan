## Why

Leftovers from the skill-interfaces change, verified against the tree:

- `spec-to-pr` strips its flags "wherever it sits", so a description that names a flag
  (`add a --dry-run option`) loses the word and turns the flag on.
- The mutation gate's prompt-free backup route is keyed on `--unattended`, so an attended run must
  take the `git checkout -- <path>` restore that the destructive-git hook prompts on.
- `spec-to-pr` puts `diagnose`'s `confirmed cause:` line only in the Handoff report, which reaches
  neither git history nor the PR; `lite-pr`'s Ship hand-off to `commit-push-pr` never names the line.
- `spec-to-pr`'s `<branch>` placeholder names `branch_name()` without its arguments.

## What Changes

- `spec-to-pr` reads flags only before or after the change name or description (owner decision);
  a flag name inside a description stays text and the Mode line names it; a flag at the very start
  or end still counts as a flag. Every in-plugin caller (`autopilot`, `multi-pr`'s
  change loop) puts its flags after the name, so all still work; a test checks each call's shape.
- The backup route is open to attended runs too, and its backup is re-copied after each further edit to the fix; `lite-pr` and `multi-lite` call it the backup route.
- `spec-to-pr` Handoff writes a `Confirmed cause:` sentence into the PR body, always via
  `--body-file` so the copied text never runs in the shell; `lite-pr` Ship hands
  the line to `commit-push-pr` for the commit message.
- `<branch>` names `branch_name(<change-name>, <repo root>)`.

Skipped: `diagnose` auto-triggered with no flag runs attended. Owner decision: no flag means
attended, and every in-plugin caller (spec-to-pr Test, lite-pr's unattended arm) passes it.

## Capabilities

### Modified Capabilities

- `change-workflow`: where flags are read; where a confirmed cause lands.

## Impact

Shipped prose in `spec-to-pr` (SKILL.md, `references/handoff.md`, `references/revise.md`),
`lite-pr` (SKILL.md, `references/mutation-gate.md`) and `multi-lite`'s candidate loop;
`plugin-tests/tests/consistency/test_skill_interfaces.py`.
