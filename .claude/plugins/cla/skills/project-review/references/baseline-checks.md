# Baseline Checks

Checks the orchestrator runs before launching review agents. They produce the **Baseline Facts** table every agent receives as pre-verified input.

Run this repo's own commands from `cla.io/project-facts.md` ("Dev / build / test commands"; run `/cla:cla-setup` when it is missing or stale) as they are; the test suite carries the repo's cross-file invariants, so the review does not hand-check them.

## 1. Build health
Run this repo's own build command (from `cla.io/project-facts.md`).
- **PASS:** exits 0. **FAIL:** capture the first errors (file:line + message) and which project.

## 2. Lint
Run this repo's own lint command (from `cla.io/project-facts.md`).
- **PASS:** no errors. **FAIL:** count + first offenders + which project.

## 3. Unit tests
Run this repo's own test command (from `cla.io/project-facts.md`).
- **PASS:** all pass. **FAIL:** failing test name(s) + assertion + which project.
- **A suite the repo excludes from the aggregate** (one needing live local infra, per `cla.io/project-facts.md`) is recorded as **SKIP** unless that infra is already up and you run it; a FAIL there is high-severity.

## Not checked here — smoke-test string drift
Whether an edit-time hook already guards smoke/e2e-script string drift (and what it does vs. doesn't cover) is repo-specific — `cla.io/overlays/project-review.md` says so if this repo has one. Whether the whole smoke/e2e flow is still *current end-to-end* stays a qualitative call for the Validation dimension regardless.

---

## Output Format: Baseline Facts Table

```
### Baseline Facts (pre-verified)

| Check | Status | Details |
|-------|--------|---------|
| Workspace build | PASS/FAIL | {"exits 0" or first errors + project} |
| Workspace lint | PASS/FAIL | {"clean" or count + first offenders} |
| Workspace tests | PASS/FAIL | {"all pass" or failing tests + project} |
| {this repo's excluded live-infra suite, if any} | PASS/FAIL/SKIP | {"not run (no local stack)" or result} |
```

Print any FAIL to the user immediately:
```
[Project Review] ⚠ {check}: {details}
```

Then include the full table in every agent prompt.
