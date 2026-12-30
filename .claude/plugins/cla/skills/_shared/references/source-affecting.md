# Source-affecting paths

The one definition of which changed paths send a change to the test gate. `/cla:lite-pr` and
`/cla:spec-to-pr` read it in their Test phase, and the chain skills' merge gate follows it through
them. The phase that cites this file says how it takes the changed paths.

**A changed path is source-affecting unless it is clearly docs.** Treat any path not clearly docs
as source-affecting, whatever its suffix, because a closed list of source suffixes would skip the
gate in any language it omits.

**A docs file, Markdown included, is not clearly docs when the gate checks it**, because a change to a file the gate reads can fail that gate and would then merge untested. Run the gate when either holds: a grep of the gate commands in `cla.io/project-facts.md`, the config files they load (a linter's or test runner's config) and the test tree shows a line naming the file, or a pattern or path argument that selects it (a mention in prose or a comment does not count); or a gate command is a tool that checks that file type (prettier, markdownlint, a spell, prose or link checker, or a pre-commit hook that runs one), including one you can see is reached through a wrapper.

**A docs file is also not clearly docs when the product itself loads it**, at build time or at run time, because a change to it changes what the product does: any path with a `src` component (`src/content/post.md`, `src/prompts/system.md`), and a file elsewhere that product code reads or a build step compiles into the product, such as a template, a prompt, or the text of a skill or agent. A README or a docs page that is only packaged or published as documentation (a `readme` field in a package manifest, a docs site built from `docs/`) is not loaded by the product.

Otherwise that file is clearly docs.

**A run ledger this plugin appends to (`cla.io/retro/spec-to-pr-runs.jsonl`, `cla.io/retro/lite-pr-runs.jsonl`) counts as a docs file here**, and
both tests above still apply to it. Every run commits a line there, so without this a docs-only change would always look
like source.

When no changed path is source-affecting, there is nothing to gate.
