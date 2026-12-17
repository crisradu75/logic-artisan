# autopilot: a spec for what it promises today

Budget: protected

## Why

`/cla:autopilot` merges pull requests with nobody watching, yet it is the only shipped skill with no
spec: the spec map's skill table says `none` for it. Its promises (ask everything first, merge only
with a yes, never merge an unreviewed or moved head, never release) are written only in the skill
file, so nothing outside that file says what a later edit must keep.

`/cla:multi-lite`'s description also lacks the `Triggers:` line its sibling `/cla:multi-pr` carries.

## What changes

- A new `autopilot` capability states, at outcome level, what the skill promises today: the opening
  gate and the merge yes, routing, the merge conditions, skipping dependents, no release or deploy,
  resuming from run notes, cleanup and the end report. No behaviour changes.
- Tests under `plugin-tests/tests/skills/autopilot/` carry one `requirement:` marker per
  requirement; the existing release test gains its marker.
- The spec map links the new spec from the "Run a batch of changes" workflow and from the skill
  table.
- `/cla:multi-lite`'s description gains a `Triggers:` line, worded as `/cla:multi-pr`'s is. The skill
  stays explicit-only.

## Impact

- Specs: new `autopilot` (see `specs/autopilot/spec.md`); `design.md` holds the choices.
- Shipped: one line of `multi-lite/SKILL.md` frontmatter. The autopilot skill body is untouched.
- Docs: `openspec/spec-map.md`, `CHANGELOG.md`.
