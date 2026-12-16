# Routing, the ladder, and the failure prompts

The one reference for `codify-learnings`: where a fix lands, how far a re-offense climbs, whether
the plugin can be edited here, and the prompts that catch failures a skim would miss.

## The ladder

| Rung | What lands there | Reach |
|---|---|---|
| `checklist` | a prompt under "Failure prompts" below | retro time only — no work session reads it |
| `doc` | memory, an instruction file (`CLAUDE.md`, `AGENTS.md`), `cla.io/project-facts.md`, `cla.io/overlays/<skill>.md`, a `SKILL.md` | every session that loads it; advisory |
| `hook` | a hook, `.claude/settings.json` | every matching tool call; enforced |
| `script` | a script, or build/lint/test config | every run; the failure becomes impossible |

- **A lesson lands where work sessions load it** — `doc` or higher. `checklist` is only for a check
  that can be made at retro time and never mid-session.
- **A new lesson** enters at the lowest rung that would have prevented it, usually `doc`.
- **A re-offense** climbs one rung above the artifact that failed. Restating it louder on the same
  rung is the failure this ladder exists to stop.
- **A re-offending rule a hook can detect** — a command shape, a path pattern, a branch name —
  becomes a hook, with its firing count stated (the first failure and each repeat count). Make it
  block (`exit 2`) when a violation is always wrong; make it warn (`exit 0` and a message) when it
  has legitimate exceptions the hook cannot tell apart. Widening an existing hook comes before
  writing a new one.
- **A `doc` rule that re-offends with nothing mechanical to enforce:** narrow the trigger (a
  sharper sibling failure earns its own rule), or graduate its one mechanical sub-case to a hook,
  or move it to a home with better reach (memory ↔ an instruction file). Log a move as a lateral, not a
  climb: the lesson has now failed at two artifacts.
- **When a lesson graduates**, delete the lower-rung text it duplicates in the same fix — a prompt
  below, an instruction-file line, a memory entry — unless that text covers more than what graduated.

## Which home

- **About this repo** → its instruction file, `CLAUDE.md` or `AGENTS.md`
  (the shared `instruction-files.md` reference, linked from SKILL.md, says which, and to read both); `cla.io/project-facts.md` when it is a fact a skill reads (a
  command, a path); `cla.io/overlays/<skill>.md` when it is a rule about how one skill runs here.
  Git, cloud sessions and reviewers see all three.
- **About how this user personally likes to work** → memory, and nothing else goes there. Memory
  lives outside the repo, so a repo lesson written there is invisible to everyone but this machine.
- **About the plugin's portable procedure** → the plugin, if it is writable here; otherwise
  `/cla:report-upstream`.

## Is the plugin writable here?

Check; do not assume. The two cases differ in one stable way: a plugin loaded from a working tree
(`--plugin-dir`, the plugin's own source repo) sits **inside** the repo; an installed one is a
read-only, version-keyed cache **outside** it, where an edit fails or is discarded at the next
update — while reporting as applied.

1. Repo root: `git rev-parse --show-toplevel`.
2. Plugin root: the absolute path of this file, or of the skill's `SKILL.md`, cut at
   `.../plugins/cla`.
3. Plugin root inside the repo root → **writable**. Outside, or either path unknown →
   **read-only**.

| Target | Writable | Read-only |
|---|---|---|
| `cla.io/**`, repo `CLAUDE.md` or `AGENTS.md`, `.claude/settings*.json`, memory | edit | edit |
| a `SKILL.md`, `references/**`, `hooks/**`, `lib/**`, any plugin script | edit | `/cla:report-upstream` |

Read-only still keeps the lesson: send a portable fix upstream, not into a local overlay, which
reaches no other repo and leaves the prose that missed unchanged.
Say in the fix's line that it is going upstream.

## Failure prompts

Prompts for Step 1, not destinations. Each names a failure that is easy to live through without
noticing.

- **Done without proof.** Was a change declared done, or a count or diagnosis stated, without the
  command that shows it (the repo's own build, lint and test commands in `cla.io/project-facts.md`)?
  Did finding a cause take more than two turns, when a deterministic loop (`/cla:diagnose`) would
  have found it sooner?
- **Not asked for, or not asked.** Did you do work the user did not ask for, ask something the files
  already answered, or silently decide something only the user could?
- **Secondary source first.** Did you reason from a docstring, memory, a summary or a sub-agent's
  finding when one read of the primary source (published docs, the code, `git show
  <branch>:<path>`) would have settled it?
- **Unauthorised action.** Did you delete, force, reset, commit, push, merge or publish without
  the user's authorisation for that artifact? An earlier yes does not carry to later work.
- **Blast radius.** Did a change reach further than you checked: a caller in another directory,
  a sibling copy of the same claim, a doc or count still describing the old behaviour, another
  platform or shell?
- **Silent failure.** Did something return a plausible wrong value, swallow an error, take a
  fallback on an unexpected value, or a threshold or heuristic fail on real inputs?
- **Pushback and friction.** Did the user push back with a question, repeat a correction, or remind
  you of a documented rule? Were tool calls denied, or a hook wrong to fire or stay silent? A
  question like "why would X matter?" means your model is wrong: rebuild it. A repeated reminder
  means the rule is not load-bearing: escalate it.
- **Not written down.** Did the user explain something, or did you find something by grepping,
  that belongs in an instruction file or a `SKILL.md`? Did the user state a working preference you will
  need again (memory)?
