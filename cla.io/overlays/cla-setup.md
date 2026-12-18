# cla-setup — rules for this repo

## Item 12: propose new `project-tokens.local.md` entries

This repo is the plugin's source repo: it holds `plugin-tests/scripts/check_no_project_tokens.py`,
which reads `cla.io/project-tokens.local.md`. Nothing reads that list in any other repo, which is why
this step lives here and not in the shipped skill.

- At item 9, also read `cla.io/project-tokens.local.md`, if present, for the token guard's current
  list.
- At item 12, if item 8 surfaced a new, distinctive app/package/service name (or other compound
  repo-specific token) not yet in `cla.io/project-tokens.local.md`, draft the addition: distinctive
  compound tokens only, never generic words that legitimately appear in portable prose, because a
  generic token trips the token guard on portable prose. Grep the plugin tree for each candidate
  before proposing it.
- At item 13, show the proposed additions, each with its one-line justification. An accepted
  addition writes `cla.io/project-tokens.local.md`, so pass it to the post-run check as
  `--approved`.
