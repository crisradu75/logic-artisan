# autopilot on GitHub Copilot

The same loop as `SKILL.md`, degraded, and say so in the opening gate:

- The plugin root is not set as a variable there: it is the folder two levels above this skill's
  own. Every plugin path in `SKILL.md` is relative to it.
- No nested skills: read `skills/lite-pr/SKILL.md` or `skills/spec-to-pr/SKILL.md` under the plugin
  root and follow it inline, in its unattended mode ("Interface" in that file), as if passed
  `--unattended`.
- No subagents: everything runs in sequence, and the session reviews its own diff. That is weaker
  than an independent reviewer; the end report says each review was a self-review.
- It may stop between items. The user says "continue", and the run notes say where it was.
- Ask questions in ordinary conversation.
