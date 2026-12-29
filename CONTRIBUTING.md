# Contributing

This file is the short list. The rules live in the places it links to.

## Read first

- [DEVELOPER-GUIDE §11](DEVELOPER-GUIDE.md#11-working-on-cla-itself-this-repo): the layout, every
  script, and how to add a skill or a guard hook.
- [CLAUDE.md](CLAUDE.md): the rules for working in this repo, including the
  [five checks before shipping a change](CLAUDE.md#before-shipping-a-change-five-checks).

## Set up

- Start sessions with `./cla` (`cla.cmd` on Windows), so you run the plugin you are editing.
- Install the push guard once per clone. The command is in
  [DEVELOPER-GUIDE §8](DEVELOPER-GUIDE.md#8-the-guardrails-youll-meet).

## Where code goes

- Tests and dev tools live in `plugin-tests/`, never in the plugin.
- Shipped Python is stdlib-only, because a repo installs the plugin, not a requirements file.

## The gate

There is no CI, by design ([why](CLAUDE.md#no-ci--verification-is-local)); the one GitHub Action
only publishes release tags. Before opening a pull
request, run both commands:

```bash
pytest plugin-tests -q -n 4 --dist loadfile
openspec validate --specs --strict
```

[Running the tests](CLAUDE.md#running-the-tests) covers `pytest-xdist`, serial runs and one area at
a time.

## Pull requests and issues

- There are templates for bug reports, feature requests and pull requests under [`.github/`](.github/).
- The PR body carries one `Risk:` line. The format is in
  [the orchestration rules](.claude/cla-orchestration.md#review-sizing-by-risk).
- To close an issue, write `Closes #N` in the PR body. A squash merge closes no issue without a closing
  keyword such as this one.
- Deferred work goes in GitHub issues.
- A security problem follows [SECURITY.md](SECURITY.md), not a public issue.
