"""Tests for `ask-destructive-git.py`: a pull request merge made through `gh api`, what
stays silent beside it, its override, and the bodies `gh api` sends.
"""

from __future__ import annotations

import time

import pytest
from time_budget import budget

from ask_destructive_git_harness import _run, hook
import _destructive_git_merges as merges

_PR = "repos/o/r/pulls/27/"
_GRAPHQL = "gh api graphql -f query='mutation($i:ID!){%s(input:{pullRequestId:$i}){clientMutationId}}' -f i=x"


def _reason(payload) -> str:
    out = payload["hookSpecificOutput"]
    assert out["permissionDecision"] == "ask"
    return out["permissionDecisionReason"]


def _asks_merge(command, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, command
    assert "PR merge" in _reason(payload), command


_EVERY_FORM = [
    f"gh api -X PUT {_PR}merge",
    f"gh api -X PUT {_PR}merge-async",
    f"gh api -X PUT {_PR}ccr/auto_merge",
    _GRAPHQL % "mergePullRequest",
    _GRAPHQL % "enablePullRequestAutoMerge",
    _GRAPHQL % "enqueuePullRequest",
]


# requirement: git-guards / A pull request merge through the GitHub API asks first
@pytest.mark.parametrize("command", _EVERY_FORM)
def test_an_api_merge_asks(command, monkeypatch, capsys):
    _asks_merge(command, monkeypatch, capsys)


_SPELLINGS = [
    # the method
    f"gh api -XPUT {_PR}merge",
    f"gh api -X=PUT {_PR}merge",
    f"gh api -iXPUT {_PR}merge",
    f"gh api -iX PUT {_PR}merge",
    f"gh api --method PUT {_PR}merge",
    f"gh api {_PR}merge --method=PUT",
    f"gh api -X put {_PR}merge",
    f"gh api {_PR}merge -X 'PUT'",
    f'gh api -X "PUT" {_PR}merge -f sha=abc -F merge_method=squash',
    f"gh api -X GET -X PUT {_PR}merge",
    f'gh api -X "$M" {_PR}merge',
    f"gh api -X $(echo PUT) {_PR}merge",
    f"gh api $OPTS {_PR}merge",
    # the route
    f'gh api -X PUT "{_PR}merge"',
    f"gh api -X PUT '/{_PR}merge-async'",
    f"gh api -X PUT https://api.github.com/{_PR}merge",
    f"gh api -X PUT {_PR}merge/",
    f"gh api -X PUT '{_PR}merge?a=b'",
    'gh api -X PUT "repos/$R/pulls/${N}/merge"',
    "gh api -X PUT repos/{owner}/{repo}/pulls/27/merge",
    "gh api -X PUT repos/o/r/pulls/$(gh api x --jq .n)/merge",
    # the program, and where the command sits
    f"gh.exe api -X PUT {_PR}merge",
    f"/usr/bin/gh api -X PUT {_PR}merge",
    f"gh \\\n  api \\\n  -X PUT \\\n  {_PR}merge",
    f"gh api > out.json -X PUT {_PR}merge",
    f"gh api -X PUT {_PR}merge 2>&1 | tail -1",
    f"git status && gh api -X PUT {_PR}merge",
    f'echo "$(gh api -X PUT {_PR}merge)"',
    f'gh api repos/o/r/issues -f title="$(gh api -X PUT {_PR}merge)"',
    # another shell
    f'bash -c "gh api -X PUT {_PR}merge"',
    f"eval 'gh api -X PUT \"{_PR}merge\"'",
    f'pwsh -Command "gh api -X PUT {_PR}merge"',
    f'pwsh -Command "gh api `\n  -X PUT `\n  {_PR}merge"',
    # options before `api`
    f"gh -X PUT api {_PR}merge",
    f"gh --method=PUT api {_PR}merge",
    # backticks: a substitution, and PowerShell's line continuation
    f"x=`gh api -X PUT {_PR}merge`",
    f"sha=`gh api repos/o/r`\ny=`gh api -X PUT {_PR}merge`",
    f"a=`gh api user`; b=`gh api -X PUT {_PR}merge`",
    f"gh api -X PUT -f a=b\\> {_PR}merge",
    f'echo "`gh api -X PUT {_PR}merge`"',
    f"gh api `\n  -X PUT `\n  {_PR}merge",
    f"ls `\n  -a; gh api `\n  -X PUT {_PR}merge",
    f"gh `\r\n  api -X PUT {_PR}merge",
    "gh api graphql `\n  -f query='mutation{mergePullRequest(input:{}){x}}'",
    # a variable that holds the start of the route
    'gh api -X PUT "$PR_URL/merge"',
    "gh api -X PUT $env:PR_URL/merge",
    "gh api -X PUT ${PULLS}/27/merge-async",
    "gh api -X PUT $PULLS/$N/ccr/auto_merge",
    f"gh api -X PUT {_PR}mer'ge'",
    # GraphQL
    "gh api graphql -f query='mutation($i:ID!){mergePullRequest # note\n (input:{pullRequestId:$i}){x}}'",
    "gh api graphql -f query=\"mutation{mergePullRequest(input:{pullRequestId:\\\"$ID\\\"}){x}}\"",
    "gh api graphql -f query=$(printf '%s' \"mutation{mergePullRequest(input:{}){x}}\")",
    *(
        "gh api graphql " + field % (
            "$(cat <<'Q'\nmutation{addComment(input:{body:\"see fix 5 :)\"}){x}\n"
            'mergePullRequest(input:{pullRequestId:"y"}){x}}\nQ\n)'
        )
        for field in ('-f query="%s"', '-fquery="%s"', '--raw-field=query="%s"', '-f query=" %s"', '-f "query=%s"')
    ),
    # quotes nested in a `"$(...)"` before the part that makes it a merge
    "gh api graphql -f id=\"$(gh pr list --jq \".[0] | .id\")\" -f query='mutation($id:ID!){mergePullRequest(input:{pullRequestId:$id}){x}}'",
    "gh api graphql -f id=\"$(gh pr list --jq \".[0] | .id\")\" -f query=\"$(echo 'mutation{mergePullRequest(input:{}){x}}')\"",
    f'gh api {_PR}merge -f sha="$(gh pr view 5 --jq ".headRefOid | x")" -X PUT',
    f'x="$(gh api {_PR}merge -f a="$(echo "it\'s | b" $(echo ")"))" -X PUT)"',
    f"gh api {_PR}merge -f a=\"$(cat <<'Q'\nit's :) \"a b\nQ\n)\" -X PUT",
    *(
        f'gh api {_PR}merge -f a="$({inner})" -X PUT'
        for inner in (
            "cat <<'END-X'\nit's \"a b\nEND-X\n", "cat <<Q\nQ it's \"a b\nQ\n", 'echo "a | b" # it\'s\n',
            'x "a | b" $((1<<2))',
        )
    ),
    # shapes the word readers lose track in: the other half of the merge is found as text
    f"gh api {_PR}merge -f m=$'it\\'s done' -X PUT",
    f"gh api -f m=$'it\\'s done' -X PUT {_PR}merge",
    f"gh api -X PUT -f m=$'it\\'s | b' {_PR}merge-async",
    f'gh api {_PR}merge -f a="x `"y | b`" w" -X PUT',
    f'gh api {_PR}merge -f m="$(git log --author=Jo\\ #1 --format="%s | %b")" -X PUT',
    f'gh api {_PR}merge -f a="$(echo ${{t%% #*}} "a | b")" -X PUT',
    f'gh api {_PR}merge -f m="$(cat <<1\nx "a b\n1\n)" --method PUT',
    f"gh api -X PUT $'repos/o/r/pulls/27/\\x6derge'",
    "gh api graphql -f id=$'it\\'s | b' -f query='mutation{mergePullRequest(input:{}){x}}'",
    f"gh api --method PUT -f commit_message=$'Don\\'t retry' /{_PR}merge --jq .sha",
    f"gh api -f commit_message=$'it\\'s done' -X PUT {_PR}merge -f merge_method=squash",
    f'gh api {_PR}merge -f m="$(echo a\\\\ # it\'s "x\n)" -f n="$(echo "a | b")" -X "$M"',
    'gh api -X PUT repos/o/r/pulls/27/$"merge"',
    f'gh api -X PUT -f a="x `"y | b`" w" {_PR}merge',
    f'gh api -X PUT -f a="6`" | b" {_PR}merge',
    f'gh api {_PR}merge -f m="$(x "a | b" \\ #1 "c | d")" -X "$M"',
    "gh api graphql -f query=\"$(echo \"mutation { \"'mergePullRequest(input:{}){x} }')\"",
    "gh api graphql -f query=\"$(printf '{x} # %s\\n' \"a\") mergePullRequest(input:{}){x}\"",
    'gh api graphql -f id="x `"y | b`" w" -f query=\'mutation{mergePullRequest(input:{}){x}}\'',
    f'gh api {_PR}merge -f a="$(cat <<\'Q\'\nit\'s :) "a b\nQ\n)" "$M"',
    f'gh api {_PR}merge -f commit_title="`git log -1 --format="%s | %b"` (#27)" -X PUT',
    f'gh api -X PUT -f commit_title="`git log -1 --format="%s | %b"` (#27)" {_PR}merge',
    'gh api -X PUT ("repos/o/r/pulls/$n/merge") -f merge_method=squash',
    'gh api -X PUT  ("repos/o/r/pulls/$n/merge")',
    'gh api `\n  --method PUT `\n  -H "Accept: x" `\r\n    ("repos/$repo/pulls/$n/merge")',
    'gh api -X PUT ("repos/o/r/pulls/" + $n + "/merge")',
    f"gh api -f ('commit_message=' + $m) -X PUT {_PR}merge",
    'gh api -X PUT "repos/o/r/pulls/${PR_URL##*/}/merge" -f merge_method=squash',
    'gh api -X PUT "repos/o/r/pulls/$(gh api "repos/o/r/pulls?head=o:feat" --jq ".[0].number")/merge"',
    f"gh api -X PUT -f p=C:\\tmp\\ {_PR}merge",
    f'gh api -X PUT -f ("commit_message=" + $msg) {_PR}merge',
    "gh api graphql -f @'\nquery=mutation($id:ID!){mergePullRequest(input:{pullRequestId:$id}){x}}\n'@ -f id=$id",
    f"gh api -X PUT -f commit_message=@'\nDon't squash\n'@ {_PR}merge",
    f"gh api -X PUT -f commit_message=@'\nDon't break src/app paths\n'@ {_PR}merge",
    f"gh api --method PUT `\n  -f commit_message=@'\r\nDon't parse docs/x.md twice.\r\n'@ `\n  {_PR}merge",
    f'gh api {_PR}merge -f commit_message=@"\nsay "a; b" (it\'s x/y)\n"@ -X PUT',
    f"gh api -X PUT `\n -H \"Accept: a/b\" -f commit_message=@'\n'@ `\n {_PR}merge",
    f'gh api -X PUT `\n  -f commit_message="say `"hi there`" ok" `\n  {_PR}merge -f merge_method=squash',
    f"gh api `\n  -f commit_title='Rename `foo`' `\n  -X PUT `\n  {_PR}merge `\n  -f commit_message=\"it's fine\"",
    f'gh api `\n  -f a=\'the `"x`"\' `\n  -X PUT `\n  {_PR}merge `\n  -f b="it\'s fine"',
    f'gh api -X PUT -f @"\ncommit_message=He said "a; b"\n"@ {_PR}merge',
    f'gh api -X PUT -f commit_title="${{TITLE:-"Fix; tidy"}}" {_PR}merge',
    f'gh api -X PUT -f "p=C:\\tmp\\" -f "a=x | y" {_PR}merge',
    # a stray backtick earlier says nothing about where a later call ends
    f"cat > n <<'E'\nuse the ` key\nE\ngh api -f a=`date` -X PUT {_PR}merge",
    f"# don`t squash\ngh api {_PR}merge -f sha=`git rev-parse HEAD` -X PUT",
    f'Write-Host "Merging`n"\ngh api `\n  -X PUT `\n  {_PR}merge',
    f"Write-Host a`tb; gh api `\n -X PUT {_PR}merge",
    f'gh api {_PR}merge -f a="`echo \\`x\\` "b c"`" -X PUT',
    'gh api -f query="$(echo "mutation { mergePullRequest(input:{}){x} }")" graphql',
    'gh api graphql -f query="$(echo "mutation { mergePullRequest(input:{}){x} }")"',
    'gh api graphql -f query="`cat <<Q\nmutation { a(b:"c d") mergePullRequest(input:{}){x} }\nQ\n`"',
    "gh api graphql -f query=\"$(printf '%s' \"mutation{mergePullRequest(input:{}){x}}\")\"",
    'gh api graphql -f query="mutation{mergePullRequest (input:{})}"',
    "gh api /graphql --raw-field 'query=mutation{m:mergePullRequest(input:{}){x}}'",
    "gh api graphql -F query='mutation{ # \"note\n enqueuePullRequest(input:{}){x}}'",
    "gh api graphql -f query=\"$(cat <<'Q'\nmutation{mergePullRequest(input:{}){x}}\nQ\n)\"",
]


# requirement: git-guards / An API merge asks however it is spelled
@pytest.mark.parametrize("command", _SPELLINGS)
def test_every_spelling_of_an_api_merge_asks(command, monkeypatch, capsys):
    _asks_merge(command, monkeypatch, capsys)


# requirement: git-guards / An API merge asks however it is spelled
@pytest.mark.parametrize("command", [c for c in _EVERY_FORM if "'" not in c])
def test_each_route_asks_inside_another_shell(command, monkeypatch, capsys):
    _asks_merge(f"bash -c '{command}'", monkeypatch, capsys)


# requirement: git-guards / An API call that merges nothing raises no merge prompt
@pytest.mark.parametrize(
    "command",
    [
        f"gh api {_PR}merge",
        f"gh api -X GET {_PR}merge",
        f"gh api {_PR}merge-async/some-uuid",
        f"gh api -X PUT -X GET {_PR}merge",
        f"gh api -X DELETE {_PR}ccr/auto_merge",
        "gh api -X PUT repos/o/r/issues/27/lock",
        "gh api -X PATCH repos/o/r/pulls/27 -f base=main",
        "gh api -X PUT repos/o/r/contents/docs/merge -f message=x",
        f'gh api repos/o/r/issues/2/comments -f body="then gh api -X PUT {_PR}merge"',
        'gh api repos/o/r/issues/2/comments -f body="call mergePullRequest(input)"',
        "gh api graphql -f query='mutation{addComment(input:{body:\"mergePullRequest(x)\"}){x}}'",
        "gh api graphql -f query=\"$(cat <<'Q'\nmutation{addComment(input:{body:\"see :)\"}){x}}\nQ\n)\"",
        "gh api graphql -f query=\"$(cat q.graphql)\" -f body=\"use it\"",
        "gh api graphql -f query='{x} # mergePullRequest(input)'",
        "gh api graphql -f query='{x}' -f body='mergePullRequest(input)'",
        "gh api graphql -f query='{__type(name:\"mergePullRequest\"){name}}'",
        "gh api graphql -f query='mutation($i:ID!){addComment(input:{subjectId:$i,body:\"use mergePullRequest(x)\"}){x}}' -f i=1",
        f'gh api {_PR}merge > "$OUT"',
        f"s=$(gh api {_PR}merge --silent); gh api -X PUT repos/o/r/subscription",
        f"gh api -X PUT repos/o/r/subscription; gh api {_PR}merge",
        f"gh api {_PR}merge --silent && gh pr comment 27 --body 'Merged. Next time use -X PUT'",
        f'gh api "repos/$R/pulls/${{N}}/merge" --jq ".a | .b" && gh pr comment 27 --body "use -X PUT (squash)"',
        f"gh api {_PR}merge `\n --silent; gh pr comment 27 --body 'use -X PUT'",
        f'gh api {_PR}merge -f a="$(x "a | b")"; gh api -X PUT repos/o/r/subscription',
        "gh api repos/o/r/issues -f title=\"$(date)\" && echo 'use -X PUT on pulls/N/merge'",
        "gh api graphql -f query='mutation($i:ID!){reply(input:{id:$i}){x}}' -f i=$I -f b='Now `gh api -X PUT repos/o/r/pulls/27/merge` asks.'",
        'gh api $URL -f body="Next: gh api -X PUT repos/o/r/pulls/27/merge (squash)"',
        "gh api user --jq '\"\\(.login)\"' && echo 'use -X PUT on repos/o/r/pulls/27/merge'",
        "gh api graphql --input q.json; grep -rn mergePullRequest src",
        f"gh api -X PUT notifications -f read=true; echo {_PR}merge",
        "gh api -X PUT repos/o/r/contents/x -f message='see pulls/27/merge'",
        f"gh api {_PR}merge `\n  --jq .merged",
        f"gh api {_PR}merge 2> $null",
        'gh api -X PUT "repos/$R/contents/docs/merge" -f message=x',
        "gh -R o/r pr view 3",
        f"echo 'gh api -X PUT {_PR}merge'",
        f"mygh api -X PUT {_PR}merge",
        # named misses: nothing here says it is a merge
        'gh api -X PUT "$ROUTE"',
        "gh api graphql -F query=@merge.graphql",
        "gh api graphql --input -",
    ],
)
def test_an_api_call_that_merges_nothing_is_silent(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None, command


# requirement: git-guards / The merge override covers an API merge
@pytest.mark.parametrize("command", _EVERY_FORM)
def test_the_merge_override_silences_every_api_form(command, monkeypatch, capsys):
    assert _run(f"ALLOW_PR_MERGE=1 {command}", monkeypatch, capsys) is None
    assert _run(f"GH_HOST=h ALLOW_PR_MERGE=1 {command}", monkeypatch, capsys) is None
    monkeypatch.setenv("ALLOW_PR_MERGE", "1")
    assert _run(command, monkeypatch, capsys) is None


# requirement: git-guards / The merge override covers an API merge
@pytest.mark.parametrize(
    "command",
    [
        f"ALLOW_PR_MERGE=1 {_EVERY_FORM[0]} && {_EVERY_FORM[1]}",
        f"ALLOW_PR_MERGE=1 {_EVERY_FORM[0]} && gh pr merge 28",
        f"ALLOW_PR_MERGE=1 gh pr merge 28 && {_EVERY_FORM[0]}",
        f"{_EVERY_FORM[0]}; ALLOW_PR_MERGE=1 true",
        f"ALLOW_PR_MERGE=1 x=`y=1 gh api a`\n{_EVERY_FORM[0]}",
        f'ALLOW_PR_MERGE=1 {_EVERY_FORM[0]} -f a="`{_EVERY_FORM[1]}`"',
        f"# the ` key\nALLOW_PR_MERGE=1 {_EVERY_FORM[0]}\ngh api {_PR}merge -f sha=`git rev-parse HEAD` -X PUT",
        f'ALLOW_PR_MERGE=1 {_EVERY_FORM[0]}; gh api -X PUT  ("repos/o/r/pulls/6/merge")',
        f"ALLOW_PR_MERGE=1 {_EVERY_FORM[0]}\ngh api -X PUT `\n -f m=@'\nDon't x/y\n'@ `\n {_PR}merge",
        'ALLOW_PR_MERGE=1 gh pr merge 4; gh api graphql -f query="$(echo "mutation { mergePullRequest(input:{}){x} }")"',
        f'ALLOW_PR_MERGE=1 {_EVERY_FORM[0]} -f a="$(gh pr view --jq ".a | .b")" && {_EVERY_FORM[1]}',
        f'{_EVERY_FORM[0]} -f commit_title="; ALLOW_PR_MERGE=1 "',
    ],
)
def test_one_prefix_covers_only_its_own_command(command, monkeypatch, capsys):
    _asks_merge(command, monkeypatch, capsys)


# requirement: git-guards / The merge override covers an API merge
def test_the_merge_override_leaves_a_force_push_asking(monkeypatch, capsys):
    command = f"ALLOW_PR_MERGE=1 {_EVERY_FORM[0]} && git push --force origin x"
    reason = _reason(_run(command, monkeypatch, capsys))
    assert "force-push" in reason and "PR merge" not in reason


def _heredoc(body: str, opener: str = "body=\"", delimiter: str = "'EOF'") -> str:
    return f"{opener}$(cat <<{delimiter}\n{body}\nEOF\n)\""


_MENTIONS = f"Undo with git push --force, it's fine.\n\n- git reset --hard\n- gh pr merge 3\n- gh api -X PUT {_PR}merge"


# requirement: git-guards / A body sent through the GitHub API is read as a gh pr create body
@pytest.mark.parametrize(
    "command",
    [
        "gh api repos/o/r/pulls -f title=t -f " + _heredoc(_MENTIONS),
        "gh api repos/o/r/pulls -f " + _heredoc(_MENTIONS, "\"body=") + " --jq .html_url",
        "gh api -X PATCH repos/{owner}/{repo}/pulls/27 -F " + _heredoc(_MENTIONS),
        "git add x && gh api repos/o/r/issues/2/comments --raw-field " + _heredoc(_MENTIONS) + " && git status",
        'gh api "repos/o/r/issues" --field=' + _heredoc(_MENTIONS),
        'gh api repos/o/r/issues -f body="undo with git push --force"',
    ],
)
def test_a_body_that_only_mentions_a_command_is_silent(command, monkeypatch, capsys):
    assert _run(command, monkeypatch, capsys) is None, command


# requirement: git-guards / A body sent through the GitHub API is read as a gh pr create body
@pytest.mark.parametrize(
    ("command", "word"),
    [
        ('gh api repos/o/r/pulls -f body="$(git push --force)"', "force-push"),
        ("gh api repos/o/r/pulls -f " + _heredoc("$(git push --force)", delimiter="EOF"), "force-push"),
        ("gh api repos/o/r/pulls -f " + _heredoc("git push --force") + " | bash", "force-push"),
        ("gh api repos/o/r/pulls -f " + _heredoc("x") + " && git push --force", "force-push"),
        ("gh api repos/o/r/pulls -f " + _heredoc("x") + f" && gh api -X PUT {_PR}merge", "PR merge"),
        (f"gh api -X PUT {_PR}merge -f " + _heredoc("x"), "PR merge"),
    ],
)
def test_a_command_the_shell_runs_beside_a_body_still_asks(command, word, monkeypatch, capsys):
    payload = _run(command, monkeypatch, capsys)
    assert payload is not None, command
    assert word in _reason(payload), command


# requirement: git-guards / A long command is read within the guard's time
@pytest.mark.parametrize(
    "unit",
    ["gh api ", "gh api $(", 'gh api "$(', "gh pr ", f"gh api -X PUT {_PR}merge ", "gh api pulls/ graphql ",
     "gh pr merge ", "gh -a ", "gh -X a ", "gh api `", "gh api `\n ", "gh api -f query=$(mergePullRequest# ",
     "gh pr gh `", ")gh api ", "&& gh api ", "gh api \"$( ", "gh api \"$(\" ", "gh api $(<<a ", "gh api $((", "gh api @'\n", "\\",
     "gh api graphql -f query=\"$( ", "`gh api graphql -f query=$(\" ` ", 'gh api graphql -f query="$(" ;'],
)
def test_a_long_run_of_gh_words_is_read_in_time(unit, monkeypatch, capsys):
    """Each `gh` once walked the rest of the line again: 22 s on 84 KB, past the
    hook's timeout, which lets the call through."""
    for head in ("", "`", "gh api `"):
        command = head + unit * (100_000 // len(unit)) + " /merge"
        started = time.process_time()
        _run(command, monkeypatch, capsys)
        elapsed = time.process_time() - started
        assert elapsed < budget(2.0), f"{elapsed:.2f}s"


# requirement: git-guards / A long command is read within the guard's time
@pytest.mark.parametrize("tail", ["#" * 60, "#" * 90_000, "# mergePullRequest " * 5000, "\n#" * 40_000, " " * 90_000, "\\\"" * 45_000, "\\\"\n" * 30_000])
@pytest.mark.parametrize("quote", ["'%s $i'", '"%s $(x)"'])
def test_a_long_graphql_comment_is_read_in_time(quote, tail, monkeypatch, capsys):
    """Forty `#` after a mutation's name once took the hook past its timeout, which
    let the force-push beside it through."""
    command = "gh api graphql -f query=" + quote % ("mergePullRequest " + tail) + " && git push --force origin x"
    started = time.process_time()
    payload = _run(command, monkeypatch, capsys)
    elapsed = time.process_time() - started
    assert "force-push" in _reason(payload)
    assert elapsed < budget(2.0), f"{elapsed:.2f}s"


# requirement: git-guards / A long command is read within the guard's time
@pytest.mark.parametrize("size", [40, 90_000])
@pytest.mark.parametrize("blank", [" ", "\t", "\\\n", "`\n"])
@pytest.mark.parametrize("start", ["gh", "gh -a", "gh api"])
def test_a_long_run_of_blanks_is_read_in_time(start, blank, size, monkeypatch, capsys):
    """Thirty spaces after `gh` once took the hook past its timeout."""
    command = start + blank * (size // len(blank)) + "x && git push --force origin x"
    started = time.process_time()
    payload = _run(command, monkeypatch, capsys)
    elapsed = time.process_time() - started
    assert "force-push" in _reason(payload)
    assert elapsed < budget(2.0), f"{elapsed:.2f}s"


# requirement: git-guards / A long command is read within the guard's time
@pytest.mark.parametrize("head", ["git push --force origin x ", "git push --force origin x\n# ", "git push --force origin x\nx=`"])
def test_a_long_run_of_backslashes_is_read_in_time(head, monkeypatch, capsys):
    """100 KB of them once took 25 s, past the hook's timeout, and the push went through."""
    command = head + "\\" * 98_000
    started = time.process_time()
    payload = _run(command, monkeypatch, capsys)
    elapsed = time.process_time() - started
    assert "force-push" in _reason(payload)
    assert elapsed < budget(2.0), f"{elapsed:.2f}s"


def test_a_merge_after_a_long_run_of_gh_words_still_asks(monkeypatch, capsys):
    _asks_merge("gh api x; " * 2000 + "gh pr merge 27", monkeypatch, capsys)
    _asks_merge("gh x " * 2000 + "&& gh pr merge 27", monkeypatch, capsys)
    _asks_merge("gh api x; " * 2000 + _EVERY_FORM[0], monkeypatch, capsys)


def test_past_the_work_cap_the_call_is_taken_for_a_merge(monkeypatch, capsys):
    command = "gh api repos/o/r/branches/merge-x"
    assert _run(command, monkeypatch, capsys) is None
    monkeypatch.setattr(merges, "_API_READ_LIMIT", -1)
    monkeypatch.setattr(merges, "_API_READ_FLOOR", -1)
    _asks_merge(command, monkeypatch, capsys)
    # A prefix on the call that ran past the cap says nothing for what was not read.
    _asks_merge(f"ALLOW_PR_MERGE=1 {command}\n{_EVERY_FORM[0]}", monkeypatch, capsys)


# requirement: git-guards / An API call that merges nothing raises no merge prompt
@pytest.mark.parametrize(
    "command",
    [
        "\n".join(f"n{i}=`gh api repos/o/r/issues/{i} --jq .title`" for i in range(1000)),
        "cat > notes.md <<EOF\nHow we merge\n" + "- `gh api repos/o/r/issues/1`\n" * 1000 + "EOF",
        "ls `\n  -a\n" + "x=`gh api a`\n" * 100 + "# /merge",
    ],
)
def test_many_calls_in_backticks_that_merge_nothing_are_silent(command, monkeypatch, capsys):
    """Thirty-one such lines once ran past the read cap and raised a merge prompt."""
    assert _run(command, monkeypatch, capsys) is None


def test_the_hook_names_the_misses_that_are_left():
    text = " ".join(hook.__doc__.split())
    assert "a route that is wholly a variable, and a query from a file, a variable or standard input" in text
    assert "and the REST form" not in text
