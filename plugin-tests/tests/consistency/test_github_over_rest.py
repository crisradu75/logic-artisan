"""Every GitHub step the plugin ships works where GitHub's GraphQL API is refused.

A Claude Code cloud session answers `gh api` and refuses `gh pr`, `gh issue` and `gh repo`
(`gh pr diff` excepted). So the skills use one command reference, `_shared/references/github-rest.md`,
and the two merge calls and the branch deletion sit in `chain-merge.md`, behind its checks.

Three kinds of test: the gate that keeps a refused command from coming back, the reference's
commands run for real against a fake `gh` that records what it was sent, and the text that carries
each outcome the specs require. No test calls GitHub.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
_PLUGIN = _ROOT / ".claude" / "plugins" / "cla"
_SKILLS = _PLUGIN / "skills"
_REFS = _SKILLS / "_shared" / "references"
_REST = _REFS / "github-rest.md"
_CHAIN = _REFS / "chain-merge.md"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _flat(path: Path) -> str:
    return " ".join(_read(path).split())


def _between(text: str, start: str, end: str) -> str:
    for marker in (start, end):
        assert text.count(marker) == 1, f"{marker!r} occurs {text.count(marker)} times"
    return text.split(start, 1)[1].split(end, 1)[0]


# ------------------------------------------------------------------ the gate on refused commands

# `gh pr view`, wrapped over a line or a comment marker, and `["gh", "pr", "view"]`.
_REFUSED = re.compile(
    r"\bgh(?:\.exe|\.cmd)?[\s#>*]+(?P<a>pr|issue|repo)\b(?:[\s#>*]+(?P<b>[a-z][a-z-]*))?"
    r"|[\"']gh[\"'],\s*[\"'](?P<c>pr|issue|repo)[\"'](?:,\s*[\"'](?P<d>[a-z][a-z-]*)[\"'])?"
    r"|\bgh[\"']?,\s*\[?[\"'](?P<e>pr|issue|repo)[\"'](?:,\s*[\"'](?P<f>[a-z][a-z-]*)[\"'])?"
    r"|\b_gh\([^()\n]*?[\"'](?P<g>pr|issue|repo)[\"'],\s*[\"'](?P<h>[a-z][a-z-]*)[\"']"
    r"|\bgh\s+(?:-R|--repo)[\s=]\S+\s+(?P<i>pr|issue|repo)\s+(?P<j>[a-z][a-z-]*)"
    r"|(?P<skill>commit-push-pr|gh api graphql)"
)
# The whole of what may name one, by file: the exact text and how often. A merge line is for the
# user's own terminal; the hooks and the two tables describe the commands they recognise.
_USER_MERGE = "gh pr merge <#> --squash --delete-branch"
_ALLOWED_TEXT: dict[str, dict[str, int]] = {
    "skills/spec-to-pr/SKILL.md": {"do not run `gh pr merge`, a merge through `gh api`": 1},
    "skills/spec-to-pr/references/handoff.md": {f"print `{_USER_MERGE}` and, on the next line, the PR's link": 1},
    "skills/spec-to-pr/references/workflow-diagram.md": {f"{_USER_MERGE}   (or the PR's link)": 1},
    "skills/spec-to-pr/references/branch-and-pr-base.md": {"2. `gh pr merge <parent> --merge --delete-branch`.": 1},
    "README.md": {
        "PR merges (by `gh pr merge` or through `gh api`)": 1,
        "`gh pr merge --delete-branch`": 1,
        "a `gh pr`/`gh issue` `--body`": 1,
    },
}


# The hooks that recognise these commands, and the script that says which it avoids, by command.
_ALLOWED_CODE_MENTIONS: dict[str, dict[str, int]] = {
    "hooks/_destructive_git_rules.py": {"gh pr merge": 7, "gh pr": 1, "gh pr merge-queue": 1},
    "hooks/_shell_text.py": {"gh pr": 1, "gh pr create": 1, "gh issue create": 1},
    "hooks/ask-destructive-git.py": {"gh pr merge": 6},
    "hooks/guard-bash-text.py": {"gh pr": 1},
    "hooks/warn-stacked-pr-merge.py": {"gh pr merge": 8},
    "skills/_shared/scripts/_github.py": {"gh pr": 1, "gh repo": 1},
}


def _mentions(text: str) -> Counter[str]:
    found: Counter[str] = Counter()
    for m in _REFUSED.finditer(text):
        if m.group("skill"):
            found[m.group("skill")] += 1
            continue
        noun = next(filter(None, m.group("a", "c", "e", "g", "i")), None)
        verb = next(filter(None, m.group("b", "d", "f", "h", "j")), None)
        if (noun, verb) != ("pr", "diff"):
            found[" ".join(filter(None, ("gh", noun, verb)))] += 1
    return found


def _shipped_text() -> dict[str, str]:
    texts: dict[str, str] = {}
    for path in sorted(p for p in _PLUGIN.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        try:
            texts[path.relative_to(_PLUGIN).as_posix()] = _read(path)
        except UnicodeDecodeError:
            continue
    assert len(texts) >= 150, f"the scan read only {len(texts)} shipped files"
    return texts


def _violations(texts: dict[str, str]) -> dict[str, dict[str, int]]:
    """Refused commands left once each file's allowed texts are taken out, and allowances gone stale."""
    bad: dict[str, dict[str, int]] = {}
    for name, text in texts.items():
        for allowed, count in _ALLOWED_TEXT.get(name, {}).items():
            if text.count(allowed) != count:
                bad.setdefault(name, {})[f"allowed text {allowed!r}, expected {count}"] = text.count(allowed)
            text = text.replace(allowed, "")
        found = _mentions(text)
        if found != Counter(_ALLOWED_CODE_MENTIONS.get(name, {})):
            bad.setdefault(name, {}).update(found)
    return bad


# requirement: plugin-distribution / Every skill's GitHub steps work where only REST answers
def test_no_shipped_file_runs_or_names_a_refused_command() -> None:
    assert not _violations(_shipped_text()), (
        "a cloud session refuses these: use the step in _shared/references/github-rest.md instead"
    )


# requirement: plugin-distribution / Every skill's GitHub steps work where only REST answers
@pytest.mark.parametrize("name", [
    "skills/checkpoint/SKILL.md", "agents/code-reviewer.md", "hooks/git/pre-push",
    "hooks/ask-destructive-git.py", "skills/spec-to-pr/references/handoff.md",
])
@pytest.mark.parametrize("planted", ["\nRun `gh pr view 12`.\n", "\n[\"gh\", \"pr\", \"view\", n]\n", "\ngh issue\n# create\n",
                                     "\nSkill(commit-commands:commit-push-pr)\n",
                                     "\n_proc.run(\"gh\", [\"pr\", \"view\"])\n", "\n_gh(root, \"pr\", \"view\", n)\n",
                                     "\ngh -R o/r pr view 1\n", "\ngh api graphql -f query=x\n"])
def test_a_planted_refused_command_fails_the_gate(name: str, planted: str) -> None:
    texts = _shipped_text()
    assert name in texts
    assert name in _violations({name: texts[name] + planted})


def test_the_gate_lets_the_working_commands_through() -> None:
    assert not _mentions("`gh pr diff 12 --name-only`, `gh api repos/o/r/pulls`, `gh browse -n`, a GitHub pr")


# ------------------------------------------------------------------ the reference's own commands

def _commands(path: Path) -> list[str]:
    """Each `gh` command line in a fenced block, as written."""
    commands, fenced = [], False
    for line in _read(path).splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        elif fenced and re.match(r"\s*(?:ALLOW_PR_MERGE=1 )?gh ", line):
            commands.append(line.strip())
    return commands


def _section_command(heading: str, index: int = 0) -> str:
    section = _read(_REST).split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    return [line for line in section.splitlines() if line.startswith("gh ")][index]


# requirement: plugin-distribution / A skill changes only the repository and host gh resolves
def test_every_call_names_its_host_and_repository_and_every_read_with_fields_is_a_get() -> None:
    calls = [c for path in (_REST, _CHAIN) for c in _commands(path) if " api " in f" {c} "]
    assert len(calls) >= 18, f"found only {len(calls)} gh api calls"
    for call in calls:
        assert "gh api --hostname <host> " in call, call
        route = next(w for w in call.split() if re.match(r"/?(?:repos|search)/", w))
        assert not route.startswith("/") and "?" not in route, call
        assert route.startswith("repos/<owner>/<repo>") or "q='repo:<owner>/<repo> " in call, call
        if re.search(r" -[fF] ", call):
            assert re.search(r" -X (?:GET|POST|PATCH|PUT) ", call), f"fields without a method post: {call}"
        assert " -f body=" not in call, call
    for name in ("spec-to-pr/references/branch-and-pr-base.md", "report-upstream/SKILL.md"):
        for call in re.findall(r"gh api [^`\n]*", _read(_SKILLS / name)):
            if "repos/" in call:
                assert call.startswith("gh api --hostname <host> "), f"{name}: {call}"


def _find_bash() -> str | None:
    """Git Bash on Windows, never the WSL launcher, which cannot see the test's paths."""
    if os.name != "nt":
        return shutil.which("bash")
    git = shutil.which("git")
    for parent in Path(git).resolve().parents if git else ():
        for rel in (("usr", "bin", "bash.exe"), ("bin", "bash.exe")):
            if parent.joinpath(*rel).is_file():
                return str(parent.joinpath(*rel))
    return None


_BASH = _find_bash()
_FAKE_GH = """#!/bin/sh
n=$(ls "$FAKE_LOG" | wc -l | tr -d ' ')
printf '%s\\n' "$@" > "$FAKE_LOG/$n.args"
for a in "$@"; do
  case $a in body=@*) cat "${a#body=@}" > "$FAKE_LOG/body" ;; esac
done
if [ "$1" = browse ]; then
  [ -n "$FAKE_REPO" ] || { echo "no git remotes found" >&2; exit 1; }
  echo "$FAKE_REPO"
fi
"""


def _run(command: str, tmp_path: Path, browse: str = "https://ghe.example/up/thing", **values: str) -> tuple[subprocess.CompletedProcess, list[list[str]], bytes]:
    """Run one documented command under bash with a fake `gh`; what it was sent, and the body's bytes."""
    if _BASH is None:
        pytest.skip("bash is required to run the documented commands")
    for name, value in values.items():
        command = command.replace(f"<{name.replace('_', '-')}>", value)
    assert not re.search(r"<[a-z-]+>", command), f"unfilled placeholder: {command}"
    bin_dir, log = tmp_path / "bin", tmp_path / "log"
    bin_dir.mkdir(exist_ok=True)
    log.mkdir(exist_ok=True)
    fake = bin_dir / "gh"
    fake.write_bytes(_FAKE_GH.encode())
    fake.chmod(0o755)
    env = {**os.environ, "FAKE_LOG": log.as_posix(), "FAKE_REPO": browse,
           "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    done = subprocess.run([_BASH, "-c", command], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, cwd=tmp_path, timeout=60)
    calls = [p.read_text(encoding="utf-8").splitlines() for p in sorted(log.glob("*.args"))]
    body = (log / "body").read_bytes() if (log / "body").exists() else b""
    return done, calls, body


# requirement: plugin-distribution / A skill changes only the repository and host gh resolves
def test_a_pull_request_opens_on_the_resolved_host_from_a_forks_branch(tmp_path: Path) -> None:
    done, _, _ = _run(_section_command("Resolve the repository"), tmp_path)
    host, owner, repo = done.stdout.strip().removeprefix("https://").split("/")
    (tmp_path / "body.md").write_text("text", encoding="utf-8")
    done, calls, _ = _run(_section_command("Open a pull request"), tmp_path, host=host, owner=owner, repo=repo,
                          title="feat: x", head_owner="me", branch="feature/x", base="main",
                          file="body.md")
    assert done.returncode == 0, done.stderr
    sent = calls[-1]
    assert sent[:6] == ["api", "--hostname", "ghe.example", "-X", "POST", "repos/up/thing/pulls"]
    assert "head=me:feature/x" in sent and "base=main" in sent


# requirement: plugin-distribution / A skill changes only the repository and host gh resolves
def test_no_resolved_repository_sends_nothing(tmp_path: Path) -> None:
    done, calls, _ = _run(_section_command("Resolve the repository"), tmp_path, browse="")
    assert done.returncode != 0 and calls == [["browse", "-n"]]
    text = _flat(_REST)
    assert "`gh` resolves no repository for this checkout: report that and send nothing." in text
    assert "when `git remote get-url --push origin` names another repository" in text


# requirement: plugin-distribution / Text a skill sends to GitHub arrives as written
@pytest.mark.parametrize("heading,index", [
    ("Open a pull request", 0), ("Change a pull request's description", 1), ("Open an issue", 0),
    ("Comment on an issue or pull request", 0),
])
def test_a_body_and_title_arrive_byte_for_byte_and_run_nothing(heading: str, index: int, tmp_path: Path) -> None:
    body = "Uses `touch ran` and $(touch ran) and \"$HOME\" 'x'\n\n## Next\n\\n end é"
    (tmp_path / "body.md").write_bytes(body.encode())
    title = "fix: `touch ran` $(touch ran) it's"
    done, calls, sent = _run(_section_command(heading, index), tmp_path, host="github.com", owner="o", repo="r",
                             title=title.replace("'", "'\\''"), head_owner="o", branch="b", base="main", pr="7",
                             number="7", file="body.md")
    assert done.returncode == 0, done.stderr
    assert sent == body.encode()
    assert not (tmp_path / "ran").exists(), "part of the text ran as a command"
    if "title=" in _section_command(heading, index):
        assert f"title={title}" in calls[-1]


# requirement: plugin-distribution / Text a skill sends to GitHub arrives as written
def test_an_unreadable_description_is_never_edited() -> None:
    text = _flat(_REST)
    assert "**do not edit the description then**: leave it as it is and report the change you did not make" in text
    assert "if it cannot be read, leave it as it is and report the change you did not make in Issues" in _flat(
        _SKILLS / "spec-to-pr" / "references" / "handoff.md")
    assert "a description you cannot read is left as it is" in _flat(_SKILLS / "spec-to-pr" / "references" / "revise.md")


# requirement: plugin-distribution / A GitHub lookup that fails is never reported as nothing found
def test_a_failed_lookup_is_could_not_check_and_each_skill_says_what_it_does_then() -> None:
    text = _flat(_REST)
    assert '**A lookup that failed is "could not check", never "none exists",**' in text
    assert "Only an exit 0 with an empty list means none." in text
    assert "`incomplete_results: true` and no match could not check either" in text
    assert "**Never use `gh auth status` to decide whether GitHub works,**" in text
    assert "**Count only entries whose `ref` is `<branch>`,**" in text
    assert "{number,state,merged_at,title," in text and "`-f state=all` in place of `-f state=open`" in text
    # A title is weak evidence: it may find the one open pull request, never prove a merge.
    loop = _flat(_SKILLS / "multi-lite" / "references" / "candidate-loop.md")
    assert "Only a single match that is open on `<base-branch>` counts as this candidate's PR." in loop
    assert "Any other match (merged, closed, on another base, or more than one) → `failed — pull request check inconclusive" in loop
    assert "naming each, quarantined the same way, and never `merged`" in loop
    assert "its ledger header says `earlier ledger missing`" in loop and "or `not this candidate: #<n>` beside the status" in loop
    assert "add the header line `earlier ledger missing`" in _flat(_SKILLS / "multi-lite" / "references" / "bootstrap-and-tracking.md")
    assert "Entries that are all from other branches → could not check." in text
    says = {
        "spec-to-pr/SKILL.md": 'A lookup that failed is "could not check", never "no pull request"',
        "_shared/references/ship.md": "when that lookup could not check or finds none, open the PR with `Stacked on <pr-base>.`",
        "multi-spec/references/phases.md": "Could not check → open nothing, and report the reason and the pushed branch",
        "multi-pr/references/discover-and-gate.md": "Could not check → a gate question too",
        "multi-pr/references/cleanup.md": "Could not check → leave the branch alone and say why in the report.",
        "multi-lite/references/candidate-loop.md": "**Anything else** (a lookup that could not check, entries only from other branches,",
        "checkpoint/SKILL.md": "say so and why in the briefing, never that none is open, and take the open branches from `git branch -vv` instead",
        "lite-pr/SKILL.md": "a failed search, continue, and say in the report that the search was skipped and why",
        "report-upstream/SKILL.md": 'An error is not "no match".',
    }
    for name, sentence in says.items():
        assert sentence in _flat(_SKILLS / name), name


# requirement: plugin-distribution / A GitHub write whose answer was lost is not repeated blindly
def test_a_lost_answer_is_looked_for_before_any_second_attempt() -> None:
    text = _flat(_REST)
    assert "**A write whose answer was lost is never repeated blindly,**" in text
    assert "The lookup failed too → stop and say it may have been posted." in text
    assert "but only an open pull request, or an issue or comment with the same title or body created no more than five minutes before the first attempt" in text
    for heading in ("Open a pull request", "Open an issue", "Comment on an issue or pull request"):
        section = _read(_REST).split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
        assert "Lost answer →" in section, heading
    assert "say that it may have been posted, and post nothing more" in _flat(_SKILLS / "report-upstream" / "SKILL.md")


def test_lite_pr_branches_before_it_stages_and_opens_the_pr_last() -> None:
    ship = _between(_read(_SKILLS / "lite-pr" / "SKILL.md"), "\n### Ship\n", "\n### Review\n")
    order = [ship.index(mark) for mark in ("1. **Branch.**", "git checkout -b <branch>", "2. **Stage every changed file by name**",
                                           "3. **Commit**", "4. **Push**", "5. **Open the PR**")]
    assert order == sorted(order)
    assert "prints the repo's default branch, or nothing (a detached HEAD), create the feature branch" in ship


def test_the_narrow_permissions_and_the_shell_advice_name_the_rest_forms() -> None:
    narrow = json.loads(_read(_SKILLS / "spec-to-pr" / "references" / "required-permissions-narrow.json"))
    gh = [rule for rule in narrow["permissions"]["allow"] if rule.startswith("Bash(gh ")]
    assert sorted(gh) == ["Bash(gh api *)", "Bash(gh browse -n)", "Bash(gh pr diff *)"]
    assert "gh api -X POST repos/<owner>/<repo>/pulls" in _read(_PLUGIN / "hooks" / "git" / "pre-push")
    assert "`-F body=@<path>` for every PR body" in _read(_REFS / "bash-discipline.md")


# ------------------------------------------------------------------ change-workflow, upstream-reports

# requirement: change-workflow / The run's report
def test_the_report_gives_the_merge_command_with_the_link_and_only_when_ready() -> None:
    steps = _read(_SKILLS / "spec-to-pr" / "references" / "handoff.md").split("## 4. Next-steps gating", 1)[1].split("\n## 5", 1)[0]
    arm = {glyph: next(line for line in steps.splitlines() if line.startswith(f"- **{glyph}")) for glyph in ("All ✓", "Any ⚠", "Any ✗")}
    assert f"print `{_USER_MERGE}` and, on the next line, the PR's link" in arm["All ✓"]
    assert "Never run it yourself" in arm["All ✓"]
    assert "the same merge command and the PR's link" in arm["Any ⚠"]
    assert "do NOT name a merge command" in arm["Any ✗"]


def test_the_development_only_rule_forbids_every_api_merge() -> None:
    rule = next(line for line in _read(_SKILLS / "spec-to-pr" / "SKILL.md").splitlines() if line.startswith("- **Development only"))
    for route in ("`gh pr merge`", "`pulls/<n>/merge`", "`pulls/<n>/merge-async`", "`pulls/<n>/ccr/auto_merge`", "a GraphQL merge"):
        assert route in rule, route


# requirement: upstream-reports / A report that cannot be filed is printed
def test_a_report_the_session_may_not_file_is_printed_before_any_ask_to_post() -> None:
    text = _flat(_SKILLS / "report-upstream" / "SKILL.md")
    assert text.index("find out whether this session may reach the target") < text.index("ask in plain text whether to post it")
    assert "GitHub refuses access (HTTP 403 that names no rate limit, or 404 for a repository it hides) → nothing can be filed from here" in text
    printed = text.split("### When it cannot be filed", 1)[1]
    for part in ("that nothing was filed, and why", "whether the search for duplicates ran. If it did not, tell the user to look for a duplicate first",
                 "the exact title and body, or the comment text", "the target's link", "Print no issue URL as if one had been opened"):
        assert part in printed, part


# requirement: upstream-reports / A report opens an issue and changes nothing else
def test_a_filed_report_ends_with_the_url_github_returned() -> None:
    text = _flat(_SKILLS / "report-upstream" / "SKILL.md")
    assert "Report the issue URL as the last line of output, only if GitHub returned one." in text
    assert _section_command("Open an issue").endswith("--jq .html_url")


# ------------------------------------------------------------------ chained merges

def _checks() -> str:
    return _between(_read(_CHAIN), "## Pre-merge checks (every merge)", "## Merge, then confirm it landed")


def _landing() -> str:
    return _between(_read(_CHAIN), "## Merge, then confirm it landed", "## A fix needed after a merge")


# requirement: change-chains / A chain merges only after the remote checks finish without a failure
def test_the_remote_checks_verdict_comes_from_the_script_and_each_exit_code_has_its_reason() -> None:
    step = _between(_checks(), "4. **Remote checks have finished.**", "5. **Does the base branch")
    assert 'pr_checks.py" --commit <head_sha>' in step
    assert "Exit 1 → do not merge; the reason is the one its first line prints, `checks not green` or" in step
    assert "Exit 2, or any other code → do not merge; the reason is `checks not readable: <first line>`." in step


# requirement: change-chains / A chain does not merge a pull request GitHub holds back
def test_only_a_clean_state_merges_and_every_other_state_stops_with_a_reason() -> None:
    step = _checks().split("6. **GitHub's merge state allows the merge.**", 1)[1]
    assert "Read it last, right before the merge call" in step
    arms = {m.group(1): " ".join(m.group(2).split()) for m in re.finditer(r"\n   - `(\w+)`(.*?)(?=\n   - |\Z)", step, re.S)}
    assert set(arms) == {"clean", "blocked", "behind", "dirty", "unstable", "draft", "unknown"}
    assert arms["clean"] == "or `has_hooks` → proceed."
    assert "where step 5 found a required queue, proceed" in arms["blocked"]
    assert "Elsewhere the reason is `blocked by branch protection`" in arms["blocked"]
    for state, reason in {"behind": "branch behind its base", "dirty": "conflicts", "unstable": "checks not green",
                          "draft": "draft", "unknown": "mergeability unknown"}.items():
        assert f"the reason is `{reason}`" in arms[state], state
    assert "time.sleep(15)" in arms["unknown"]
    assert "A failed read, or any other value → do not merge" in step
    for name, text in _shipped_text().items():
        assert "merged tree not tested" not in text, name


# requirement: change-chains / A chain uses the merge queue a branch requires
def test_the_branch_rules_pick_the_merge_call_and_an_unclear_answer_picks_none() -> None:
    step = " ".join(_between(_checks(), "5. **Does the base branch require a merge queue?**", "6. **GitHub's merge state").split())
    assert "rules/branches/<base-branch>" in step
    assert "`merge_queue` is in the list → a queue is required." in step
    assert "HTTP 403 whose message says the repository's plan lacks this feature → no queue is required" in step
    assert "Anything else → do not merge; the reason is `merge queue could not be checked: <first line of the error>`." in step
    plain, queue = _merge_calls()
    assert plain.endswith("/merge -f sha=<head_sha> -f merge_method=squash")
    assert queue.endswith("/merge-async -f sha=<head_sha> -f merge_action=merge_queue > <merge-answer>")
    landing = _landing()
    assert landing.index("No queue required:") < landing.index(plain) < landing.index("A queue required.") < landing.index(queue)
    assert "with `--merge-response <merge-answer>` added after a `merge-async` call" in landing


def _merge_calls() -> list[str]:
    return [c for c in _commands(_CHAIN) if re.search(r"/pulls/<pr>/merge", c)]


# requirement: change-chains / A chain merges only the commit it checked
def test_both_merge_calls_carry_the_checked_head_and_live_only_here() -> None:
    calls = _merge_calls()
    assert len(calls) == 2
    for call in calls:
        assert call.startswith("ALLOW_PR_MERGE=1 gh api --hostname <host> -X PUT ") and " -f sha=<head_sha> " in call
    # A call, not a rule that names the route: a PUT with a full path.
    live = re.compile(r"(?:-X|--method)[ =]?PUT[^`\n]*pulls/\S+/(?:merge|ccr)|pulls/\S+/(?:merge|ccr)\S*[^`\n]*(?:-X|--method)[ =]?PUT|mergePullRequest\(|enqueuePullRequest\(")
    holders = [name for name, text in _shipped_text().items() if name.startswith(("skills/", "agents/")) and live.search(text)]
    assert holders == ["skills/_shared/references/chain-merge.md"]


# requirement: change-chains / A refused merge ends merging for the run
# requirement: change-chains / A merge call whose answer was lost is not repeated
def test_a_refusal_ends_merging_and_an_error_about_one_pull_request_does_not() -> None:
    failed = _landing().split("### If the merge call fails", 1)[1]
    arms = [line for line in failed.splitlines() if line.startswith("- **")]
    host, queue, refused, lost, other = arms
    assert "The host runtime refused" in host and "merging stopped: host refused merge of <id>" in host
    assert "names a merge queue" in queue and "`merge-async` call above, once" in queue
    assert "HTTP 403" in refused and "`merging stopped: GitHub refused merge of <id>: <message>`" in refused
    assert "Make no other merge call" in refused
    # Arms are read first match first, so only a 403 may stop the run before the last arm is reached.
    assert "either call with HTTP 403" in refused and "names no rate limit" in refused and '"status": "403"' in refused
    assert not re.search(r"\b(?:405|409|422|429|5xx)\b|no merge result", host + queue + refused)
    assert "it may have merged or may still merge" in lost and "Do not make the call again" in lost
    assert "does **not** set `merging stopped`" in lost
    assert "(a dropped connection, a 5xx, an empty `<merge-answer>`)" in lost
    assert "GitHub gave no 4xx answer to the call and `after-merge` exited 2" in lost
    assert "Exit 2 → `merge not confirmed: it may have merged or may still merge" in _landing()
    assert "a rate limit (HTTP 429, or a 403 that names one)" in other
    assert "only when this PR's `merge-async` command ran" in failed and "merge-answer-<pr>.json" in _landing()
    assert "does **not** set `merging stopped`" in other and "a head that moved" in other
    # Each chain reads the header line before a merge, or halts on the first refusal.
    loop = _flat(_SKILLS / "multi-lite" / "references" / "candidate-loop.md")
    assert "the ledger header records `merging stopped`** → the host or GitHub already refused a merge this session" in loop
    assert "**Any other reason, or a refused merge** → this change cannot merge" in _flat(_SKILLS / "multi-pr" / "references" / "change-loop.md")
    assert '"Pre-merge checks" to "If the merge call fails" in `chain-merge.md`' in _flat(_SKILLS / "autopilot" / "SKILL.md")


# requirement: change-chains / A chain deletes a merged branch only once the merge is confirmed
# requirement: change-chains / A chain keeps a merged branch others still use
def test_the_branch_goes_only_after_the_merge_is_confirmed_and_only_at_the_merged_head() -> None:
    landing = _landing()
    deletion = "-X DELETE repos/<owner>/<repo>/git/refs/heads/<branch>"
    assert landing.count(deletion) == 1
    assert landing.index("after-merge --notes") < landing.index("2. `MERGED` is the fact.") < landing.index(deletion)
    step = " ".join(_between(landing, "3. **Delete the merged branch on GitHub**", "4. **Bring the local base up to date.**").split())
    assert step.index("git ls-remote origin refs/heads/<branch>") < step.index(deletion)
    children = "/pulls -f state=open -f base=<branch>"
    assert step.index(children) < step.index("git ls-remote origin")
    assert "An entry whose `base` is `<branch>` → keep the branch" in step
    assert "A failed read, or entries with another base only → keep it too" in step
    assert "or a resume printed `OK resume merged`" in step
    assert "It prints `head_sha` → delete it, once" in step
    assert "It prints another commit → someone pushed after the merge: keep the branch and record `branch kept: newer commits`" in step
    assert "record `branch not deleted: <first line of the error>` beside the merged status and go on" in step
    for name, text in _shipped_text().items():
        if name.endswith(".md"):
            assert "git push origin --delete" not in text, name


# requirement: change-chains / A chain's report names the branches it leaves behind
def test_every_chains_report_names_the_branches_left_and_deletes_none_by_force() -> None:
    rule = " ".join(_landing().split())
    assert "**The final report names every branch a merge left behind,** on GitHub" in rule
    assert "Run neither command here" in rule
    # A run that stopped after the merge deletes the branch on resume, or nothing would name it.
    assert "**After `OK resume merged`, run step 3 of \"Merge, then confirm it landed\" once for that item,**" in _flat(_CHAIN)
    for name in ("multi-lite/references/candidate-loop.md", "multi-pr/references/change-loop.md"):
        assert "Delete its branch on GitHub if it is still there" in _flat(_SKILLS / name), name
    pointer = '"Merge, then confirm it landed"'
    assert "**Branches left behind**" in _read(_SKILLS / "multi-lite" / "references" / "phase4-and-log.md")
    assert "each merged change's branch still on GitHub" in _read(_SKILLS / "multi-pr" / "references" / "cleanup.md")
    for name in ("multi-lite/references/phase4-and-log.md", "multi-pr/references/cleanup.md", "autopilot/SKILL.md"):
        assert pointer in _flat(_SKILLS / name), name
