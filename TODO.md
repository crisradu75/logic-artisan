# TODO

Leftover review suggestions. The inbox is emptied by regular sweep PRs.

- merge-gates: [Suggestion][suspected] multi-lite/references/candidate-loop.md "No PR and no Stopped: line" arm trusts the report; a PR could exist.
- merge-gates: [Important][pre-existing] a .md-only PR can skip a gate that reads Markdown (chain-merge step 3, autopilot gate).
- merge-gates: [Suggestion][pre-existing] autopilot has no row status for a run with neither PR nor Stopped: line.
- guard-dispatcher: [Important][suspected][pre-existing] hooks/_dispatch_lib.py run_dispatch: ask reason capped at the full limit, so the JSON envelope can exceed Claude Code's output cap (needs a ~10k-char guard ask; no shipped guard does).
- guard-dispatcher: [Suggestion][pre-existing] hooks/_dispatch_lib.py load_hook: a guard printing while it loads corrupts the dispatcher's JSON output.
- shipped-scripts: [Suggestion][pre-existing] skills/_shared/scripts/_proc.py starts git by bare name, so Windows looks for git.exe in the working directory first.
- shipped-scripts: [Suggestion][pre-existing] openspec (probe_state.py, check_spec_proof.py) and gh in hooks/warn-stacked-pr-merge.py are still looked up in the working directory on Windows.
- setup-stamp: [Suggestion][pre-existing] cla-setup/scripts/setup_stamp.py read_stamp: `check` reads a stamp through a Windows junction at cla.io/ and can report it current.
- unattended-flag: [Suggestion][pre-existing] diagnose/SKILL.md says a --no-commit caller puts the cause in its commit message; spec-to-pr puts it in the PR body (handoff.md, which also says "line" singular where it can carry several).
