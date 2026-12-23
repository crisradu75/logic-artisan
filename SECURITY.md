# Security policy

## Scope

The shipped plugin under [`.claude/plugins/cla/`](.claude/plugins/cla/), above all its guard hooks
and the git `pre-push` hook.

## What the hooks are, and are not

The guard hooks catch mistakes. They sandbox nothing and are not a security boundary: they read the
text of a tool call, so a determined or confused command can get past them
([DEVELOPER-GUIDE §8](DEVELOPER-GUIDE.md#8-the-guardrails-youll-meet)).

- **A command a hook should have stopped and did not is a bug.** Open a public
  [issue](https://github.com/crisradu75/logic-artisan/issues).
- **A way to make a hook run attacker-controlled code, or to leak a secret, is a vulnerability.**
  Report it privately.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting: open this repository's **Security** tab and choose
**Report a vulnerability**. Do not put the details in a public issue or pull request.

Say which release you run, your operating system, and the steps that reproduce it.

## Supported versions

Only the latest release tag (`cla--v*`) is supported. A published tag is never moved, so a fix ships
as a new version.
