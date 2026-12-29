"""A `gh` that answers from a table, for every test of a check that reads GitHub. It never reaches
the network.

It answers `gh browse -n` and `gh api` GETs, and refuses every other command, `gh auth status`
included, as a cloud session refuses the GraphQL ones. Lists behave as GitHub's do where a check
depends on it: a `head` filter without an owner is ignored, pages hold `per_page` entries, and a
field sent without `-X GET` would make the call a POST, which fails the test.

The entries come from `github_answers.json`: real answers, redacted.

Two ways to use one `FakeGitHub`:
- `on_path(folder)` writes a `gh` there that a child process can start;
- `patch(monkeypatch, module)` answers `_proc.run` calls in this process, letting git through.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

ANSWERS = json.loads(Path(__file__).with_name("github_answers.json").read_text(encoding="utf-8"))
OWNER, NAME = "octo-owner", "demo"


def answer(name: str):
    return copy.deepcopy(ANSWERS[name])


def pull(number: int = 7, state: str = "OPEN", *, ref: str = "feature/a", sha: str | None = None,
         base: str = "main", repo: str | None = f"{OWNER}/{NAME}", listed: bool = False,
         merge_commit: str | None = None, auto_merge: bool = False) -> dict:
    """One pull request in GitHub's own layout. `repo=None` is a head repository since deleted."""
    data = answer("listed_pull" if listed else "merged_pull" if state == "MERGED" else "open_pull")
    data.update(number=number, state="open" if state == "OPEN" else "closed", merge_commit_sha=merge_commit,
                html_url=f"https://github.com/{OWNER}/{NAME}/pull/{number}")
    data["merged_at"] = "2026-12-29T08:44:51Z" if state == "MERGED" else None
    if not listed:
        data["merged"] = state == "MERGED"
    data["head"]["ref"], data["base"]["ref"] = ref, base
    if sha:
        data["head"]["sha"] = sha
    if repo is None:
        data["head"]["repo"] = None
    else:
        data["head"]["repo"]["full_name"] = repo
    data["auto_merge"] = {"merge_method": "squash"} if auto_merge else None
    return data


def error(status: int, message: str = "Nope") -> dict:
    """An answer that is an HTTP error, as `gh api` reports one."""
    return {"error": status, "message": message}


def _said(body, code: int = 0, err: str = "") -> dict:
    return {"code": code, "out": body if isinstance(body, str) else json.dumps(body), "err": err}


def respond(state: dict, args: list[str]) -> dict:
    """What `gh <args>` prints and exits with. Changes `state`: a list of answers is used up."""
    state["calls"].append(args)
    if args == ["browse", "-n"]:
        return state["browse"]
    if args[:1] != ["api"]:
        return _said("", 1, "HTTP 403: GraphQL is not available (https://api.github.com/graphql)\n")
    rest, host, method, route, fields = args[1:], state["default_host"], None, None, {}
    while rest:
        word = rest.pop(0)
        if word == "--hostname":
            host = rest.pop(0)
        elif word == "-X":
            method = rest.pop(0)
        elif word == "-f":
            key, _, value = rest.pop(0).partition("=")
            fields[key] = value
        else:
            assert route is None and not word.startswith("-"), args
            route = word
    if method != "GET":
        return _said("", 1, f"the fake GitHub was sent a write: {args}\n")
    found = state["answers"].get(route) if host == state["host"] else None
    if isinstance(found, dict) and "sequence" in found:
        left = found["sequence"]
        found = left.pop(0) if len(left) > 1 else left[0]
    if found is None:
        found = error(404, "Not Found")
    if isinstance(found, dict) and "raw" in found:
        return found["raw"]
    if isinstance(found, dict) and "error" in found:
        body = {"message": found["message"], "status": str(found["error"])}
        return _said(body, 1, f"gh: {found['message']} (HTTP {found['error']})\n")
    page, size = int(fields.get("page", 1)), int(fields.get("per_page", 30))
    window = slice((page - 1) * size, page * size)
    if isinstance(found, list):
        owner, colon, head = fields.get("head", "").partition(":")
        rows = [p for p in found if not isinstance(p, dict) or (
            fields.get("state", "open") in ("all", p.get("state"))
            and (not colon or (p["head"]["ref"] == head and p["head"]["label"].split(":")[0] == owner))
            and fields.get("base") in (None, p["base"]["ref"]))]
        return _said(rows[window])
    for key in ("check_runs", "statuses"):
        if isinstance(found, dict) and isinstance(found.get(key), list):
            found = {**found, key: found[key][window]}
    return _said(found)


class FakeGitHub:
    def __init__(self, host: str = "github.com", owner: str = OWNER, name: str = NAME) -> None:
        self._folder: Path | None = None
        self._state = {"host": host, "default_host": "github.com", "calls": [], "answers": {},
                       "browse": _said(f"https://{host}/{owner}/{name}\n")}
        self.base = f"repos/{owner}/{name}"
        self[self.base] = {**answer("repository"), "name": name, "owner": {"login": owner}}
        self[f"{self.base}/pulls"] = []

    def _load(self) -> dict:
        if self._folder is not None:
            self._state = json.loads((self._folder / "gh-state.json").read_text(encoding="utf-8"))
        return self._state

    def _save(self) -> None:
        if self._folder is not None:
            (self._folder / "gh-state.json").write_text(json.dumps(self._state), encoding="utf-8")

    def __setitem__(self, route: str, body) -> None:
        """Answer GETs of `route` with `body`: JSON, `error(...)`, or `{"sequence": [...]}`,
        whose last entry repeats."""
        self._load()["answers"][route] = body
        self._save()

    def set(self, **state) -> None:
        self._load().update(state)
        self._save()

    def pulls(self, *pulls: dict) -> None:
        """The repository holds exactly these pull requests, both listed and one by one."""
        answers = self._load()["answers"]
        for route in [r for r in answers if r.startswith(f"{self.base}/pulls")]:
            del answers[route]
        for p in pulls:
            answers[f"{self.base}/pulls/{p['number']}"] = p
        rows = []
        for p in pulls:
            row = {k: v for k, v in p.items() if k != "merged"}
            if row["head"]["repo"]:
                row["head"] = {**row["head"], "label": f"{row['head']['repo']['full_name'].split('/')[0]}:{row['head']['ref']}"}
            rows.append(row)
        answers[f"{self.base}/pulls"] = rows
        self._save()

    def down(self, said: str = "HTTP 502: Bad gateway", code: int = 1) -> None:
        """Every `gh` call fails."""
        self.set(browse=_said("", code, said + "\n"))

    @property
    def calls(self) -> list[list[str]]:
        return self._load()["calls"]

    @property
    def routes(self) -> list[str]:
        """The routes asked for, in order."""
        return [next(a for a in c if a.startswith("repos/")) for c in self.calls if c[0] == "api"]

    def on_path(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        self._folder = folder
        self._save()
        stub = folder / "gh"
        stub.write_text(f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n"
                        f"import fake_github\nfake_github.main({str(folder)!r}, sys.argv[1:])\n", encoding="utf-8")
        stub.chmod(0o755)
        (folder / "gh.cmd").write_text(f'@"{sys.executable}" "%~dp0gh" %*\r\n', encoding="utf-8")
        return folder

    def path(self) -> str:
        return str(self._folder) + os.pathsep + os.environ.get("PATH", "")

    def patch(self, monkeypatch, module) -> "FakeGitHub":
        """Answer `module._proc`'s gh calls in this process."""
        real = module._proc.run

        def run(tool, args, **kw):
            if tool != "gh":
                return real(tool, args, **kw)
            said = respond(self._state, list(args))
            return subprocess.CompletedProcess(["gh", *args], said["code"], said["out"], said["err"])

        monkeypatch.setattr(module._proc, "run", run)
        monkeypatch.setattr(module._proc, "find_program", lambda name: f"/usr/bin/{name}")
        return self


def main(folder: str, args: list[str]) -> None:
    file = Path(folder) / "gh-state.json"
    state = json.loads(file.read_text(encoding="utf-8"))
    said = respond(state, args)
    file.write_text(json.dumps(state), encoding="utf-8")
    sys.stdout.write(said["out"])
    sys.stderr.write(said["err"])
    sys.exit(said["code"])
