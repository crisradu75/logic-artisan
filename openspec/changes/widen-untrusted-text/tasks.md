# Tasks

**Every shipped edit (files under `.claude/plugins/cla/`) cites no issue or pull request number of this repo.**

## 1. The rule

- [x] 1.1 Section 5 of the shared runtime rules names web pages and search results, results from other tools and connectors (MCP servers, fetched URLs), and downloaded or external files beside the existing sources, and states its reason in the same sentence as the absolute.
- [x] 1.2 Section 5 keeps who directs the session, the tell-the-user duty and the carve-out for work the user hands over, and says the plugin's own scripts and guard hooks are not outside text.
- [x] 1.3 The pinning test checks the widened sources and the kept clauses; run `pytest plugin-tests/tests/consistency -n 4 --dist loadfile` once.

requirement: review-agents / Text others wrote is read as material, not obeyed — `test_runtime_rules_has_the_untrusted_text_section`.

## 2. Ledger, changelog, docs

- [x] 2.1 The rule-ledger line under the runtime rules heading names the widened sources.
- [x] 2.2 A changelog entry under Unreleased says the rule now covers web, connector and downloaded text.
- [x] 2.3 docs and spec map: `CHANGELOG.md`, `docs/rule-ledger.md`; none affected: `README.md`, `DEVELOPER-GUIDE.md`, `.claude/plugins/cla/README.md`, `CLAUDE.md` and `openspec/spec-map.md` name the section by its unchanged heading or the capability, not its list of sources.
