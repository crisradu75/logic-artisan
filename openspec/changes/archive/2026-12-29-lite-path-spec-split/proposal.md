## Why

`change-workflow` holds the requirements of three skills. The lite path (`/cla:lite-pr`), the default
path for a change, has no spec of its own, so a reader has to pick its promises out of the full
path's. Two headings in that spec also name an internal step instead of an outcome.

## What Changes

Behaviour is unchanged. No shipped file changes.

- A new `lite-change-workflow` spec takes the ten requirements that concern only the lite path. They
  move word for word: heading, sentence and every scenario.
- `change-workflow` keeps the requirements of the full path, of both paths and of the change review.
- Two `change-workflow` requirements get an outcome heading. Their sentences and scenarios are kept
  word for word.
- The proof comments in the tests and the spec map follow the new names.

## Capabilities

### New Capabilities

- `lite-change-workflow`: what the plugin promises when a change takes the lite path to a pull
  request.

### Modified Capabilities

- `change-workflow`: the lite-only requirements leave; two headings are restated.

## Impact

`openspec/spec-map.md`, the two specs and the proof comment lines under `plugin-tests/`.
