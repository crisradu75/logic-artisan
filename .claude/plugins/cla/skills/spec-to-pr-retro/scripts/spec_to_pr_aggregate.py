"""Aggregate /spec-to-pr run records into the few metrics the retro acts on,
with a short summary of the /lite-pr ones.

WHICH LEDGERS. By default, every repo root listed in `cla.io/fleet.local.md`
(one per `- ` bullet), each root's `cla.io/retro/spec-to-pr-runs.jsonl`: any one
repo's ledger is thin enough to mislead. The fleet file holds absolute paths
curated per machine, so on a machine where it is missing, lists nothing, or
lists no root that exists here, the run falls back to this repo's own ledger
and says so in `source` and on stderr. `--log PATH [PATH ...]` names ledgers
explicitly instead. Beside each spec-to-pr ledger the default run also reads
`lite-pr-runs.jsonl`; `--log` reads only the files it names, and takes one of that
name as a lite ledger. The ledger directory honours CLAUDE_RETRO_DIR, and the fleet
file sits beside it, in the directory above.

Output, one JSON object on stdout:

    {
      "source": "fleet" | "log" | "local",
      "fallback": str,                    # only when source is "local": why the
                                          # fleet was not read
      "ledgers": [{"path": str, "found": bool, "records": int, "skipped": int}],
      "runs_analyzed": int,               # the last --limit records PER LEDGER
      "window": {"first_ts": str|None, "last_ts": str|None},
      "skipped_records": int,             # lines not read: not JSON, not an object,
                                          # or a field this reads has the wrong shape
      "warn_reasons": [{"reason": str, "count": int}],   # warn/fail, top 10
      "warn_reasons_unrecorded": int,     # the migration's placeholder reasons,
                                          # counted apart and never ranked
      "cap_exhaustion": {"review"|"test"|"revise": {"hit": int, "total": int}},
                                          # total: that phase ran with a cap above 1;
                                          # hit: it used the whole cap (Revise: and
                                          # still ended warn or fail, see `_cap_hit`)
      "revise_findings": {<agent>: {"found": int, "phantom": int, "runs": int}},
                                          # from routing.revise_findings_by_tier;
                                          # found is blocking Critical+Important
      "asks": [{"header": str, "choices": {<choice>: int}}],
      "asks_unrecorded": int,             # asks the migration kept no header for
      "flags": {"recorded": int,          # runs whose record carries `flags`
                "runs": {<flag>: int}},   # of those, how many used each flag
      "diagnose_escalations": {"recorded": int,  # runs carrying the count
                               "runs": int,      # of those, runs with one or more
                               "total": int},    # escalations summed
      "spec_mismatches": {"recorded": int,       # runs whose reviewer read a spec on a reviewed diff
                          "runs": int,           # of those, runs with one or more
                          "total": int},         # spec-aware review findings summed
      "round_2_yield": {...},             # see `round_2_yield`

      # The three below are left out when no record read carries them, so a repo with
      # only older records gets the output it always got.
      "wall_minutes": {"recorded": int,   # runs carrying a duration
                       "unrecorded": int, # runs without one, counted and never guessed
                       "median": number},
      "tokens": {"recorded": int, "unrecorded": int,
                 "by_source": {<source>: {"runs": int, "total": int, "median": number}}},
      "lite_pr": {...}                    # see `summarise_lite`
    }

Every metric covers the --limit window; `--limit 0` reads every record.

`--nudge` prints one line or nothing: this repo's ledger only, last 5 records.
spec-to-pr's Handoff runs it after appending its record, so it names no
skipped line.

Records are checked when written (`lib/log_run.py`), so this reader keeps no
drift buckets. A line it cannot read is skipped, named on stderr, and counted.
An older record whose `wall_minutes` or `tokens` is off the writer's shape is kept,
and that field counts as unrecorded.
A lite ledger is the exception: it was retired once, so it may hold many lines in
an older shape, and one stderr line gives their count.
Stdlib-only. From the plugin it imports only the ledger's writer, `lib/log_run.py`,
for the ledger directory, the round-trigger list, the lite record's shape and that of
`wall_minutes` and `tokens`, so the two cannot drift.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

# The ledger's writer, `lib/log_run.py`, is the one source of the ledger directory and the
# round-trigger list; this reader imports it by path rather than keeping copies that could drift.
# No bytecode lands in the installed plugin.
sys.dont_write_bytecode = True
_LIB = str(Path(__file__).resolve().parents[3] / "lib")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)
import log_run  # noqa: E402

# The ledger dir: CLAUDE_RETRO_DIR, else <repo-root>/cla.io/retro/. Raises ValueError or
# RuntimeError rather than guessing a path.
_runs_dir = log_run._runs_dir


# The fleet list lives beside the other `*.local.md` overlays in the repo's
# own tree, never in the plugin: which repos exist is a fact about the
# machine, and the plugin ships procedure.
_FLEET_FILE = "fleet.local.md"


def _fleet_roots(path: Path) -> list[Path]:
    """Repo roots listed in the fleet file, one per `- ` bullet.

    Format follows `cla.io/project-tokens.local.md`: one item per `- ` bullet,
    inline `#` comments and surrounding backticks stripped. It holds repo ROOTS
    rather than ledger paths, so a reader of another ledger could share it.

    Raises on a missing or contentless file; this reader's default run catches
    that and falls back to the local ledger, saying why.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"no fleet file at {path}. Create it with one repo root per `- ` "
            f"bullet, e.g. `- /path/to/another-repo`, or name the ledgers with "
            f"--log"
        )
    roots: list[Path] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.startswith("- "):
            continue
        item = line[2:].split("#", 1)[0].strip().strip("`").strip()
        if item:
            roots.append(Path(item))
    if not roots:
        raise ValueError(
            f"{path} lists no repo roots — expected one per `- ` bullet. "
            f"Refusing rather than analysing nothing and reporting it as a cold "
            f"start"
        )
    return roots


def _default_log_path() -> Path:
    """This loop's ledger inside the dir the writer resolves."""
    return _runs_dir() / "spec-to-pr-runs.jsonl"


# The other live ledger, beside each spec-to-pr one.
LITE_LEDGER = "lite-pr-runs.jsonl"

# Phase names and statuses this reads by value. `lib/log_run.py` defines what a
# record may hold; `tests/consistency/test_run_record_values_agree.py` keeps
# these inside it.
CAPPED_PHASES = ("Review", "Test", "Revise")
NUDGE_PHASES = ("Revise", "Test")
FINDINGS_PHASE = "Revise"
REASON_STATUSES = ("warn", "fail")
# Revise runs a second round after its first applied a protected-area fix,
# so reaching its cap is an expected path. It counts as exhausted only when it also ended warn or
# fail: the record's spelling for findings left open at the cap.
RESIDUE_PHASES = ("Revise",)
# Placeholders `migrate_run_records.py` writes where an old record kept no
# value: the reason of a warn/fail phase, the reason of a `partial` phase, and an
# ask's header. Ranked with real values they would top the list.
UNRECORDED_REASON = "reason not recorded (migrated record)"
PARTIAL_REASON = "partial (migrated record)"
PLACEHOLDER_REASONS = (UNRECORDED_REASON, PARTIAL_REASON)
NOT_RECORDED = "(not recorded)"

CHAIN_PROXY = ("ledger + the date in `ts`: a record carries no chain id, so one "
               "chain spanning several days counts as several chains, and two "
               "chains run on one day in one repo count as one")

NUDGE_RUNS = 5
NUDGE_CAP_HITS = 3
NUDGE_SAME_REASON = 2


def _is_int(value: object) -> bool:
    return type(value) is int  # bool is an int subclass and is not a count


def _unreadable(rec: object) -> str | None:
    """The first field this reader uses that has the wrong shape, or None.

    Only the fields read below are checked; the writer owns the full shape.
    """
    if not isinstance(rec, dict):
        return "not a JSON object"
    for key in ("ts", "change"):
        if not isinstance(rec.get(key), str):
            return f"`{key}`"
    phases = rec.get("phases")
    if not isinstance(phases, list):
        return "`phases`"
    for phase in phases:
        if not (isinstance(phase, dict) and isinstance(phase.get("name"), str)
                and isinstance(phase.get("status"), str)):
            return "`phases` entry"
        if "reason" in phase and not isinstance(phase["reason"], str):
            return "`reason`"
        for key in ("rounds_used", "rounds_cap"):
            if key in phase and not _is_int(phase[key]):
                return f"`{key}`"
        rounds = phase.get("findings_by_round", [])
        if not (isinstance(rounds, list) and all(
                isinstance(r, dict) and _is_int(r.get("round")) and _is_int(r.get("found"))
                and ("trigger" not in r or (isinstance(r["trigger"], str) and r["trigger"] != ""))
                for r in rounds)):
            return "`findings_by_round`"
    asks = rec.get("asks", [])
    if not (isinstance(asks, list) and all(
            isinstance(a, dict) and isinstance(a.get("header"), str)
            and isinstance(a.get("choice"), str) for a in asks)):
        return "`asks`"
    flags = rec.get("flags", [])
    if not (isinstance(flags, list) and all(isinstance(f, str) for f in flags)):
        return "`flags`"
    if "escalated_to_diagnose" in rec and not _is_int(rec["escalated_to_diagnose"]):
        return "`escalated_to_diagnose`"
    if "spec_mismatches" in rec and not _is_int(rec["spec_mismatches"]):
        return "`spec_mismatches`"
    for key in ("escalated_to_diagnose", "spec_mismatches"):  # counts, so a negative one is damage
        if rec.get(key, 0) < 0:
            return f"`{key}`"
    routing = rec.get("routing", {})
    if not isinstance(routing, dict):
        return "`routing`"
    by_agent = routing.get("revise_findings_by_tier", {})
    if not (isinstance(by_agent, dict) and all(
            isinstance(v, dict) and _is_int(v.get("found")) and _is_int(v.get("phantom"))
            for v in by_agent.values())):
        return "`routing.revise_findings_by_tier`"
    return None


def _without_off_shape_time(rec: dict) -> dict:
    """The record without a `wall_minutes` or `tokens` the writer would refuse. The
    writer once kept any field it did not know, so an old record may carry either in a
    shape of its own; the rest of that record is good, and the field counts as unrecorded."""
    optional = log_run.SHAPES["spec-to-pr-runs.jsonl"][2]
    bad = [key for key in ("wall_minutes", "tokens")
           if key in rec and log_run.shape_problems(rec[key], optional[key], key)]
    return {key: value for key, value in rec.items() if key not in bad}


def _load(path: Path, quiet: bool = False) -> tuple[list[dict], int]:
    """Every readable record in one ledger, in file order, and the skip count.

    Each skipped line is named on stderr unless `quiet`. Read as bytes, so one
    line that is not UTF-8, or is nested too deeply to parse, is skipped like any
    other rather than ending the run.
    """
    records: list[dict] = []
    skipped = 0
    with path.open("rb") as fh:
        for lineno, raw in enumerate(fh, 1):
            rec = None
            try:
                line = raw.decode("utf-8")
            except UnicodeDecodeError:
                problem = "not UTF-8"
            else:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError as e:
                    problem = f"not JSON ({e.msg})"
                except RecursionError:
                    problem = "nested too deeply"
                else:
                    problem = _unreadable(rec)
            if problem:
                if not quiet:
                    print(f"aggregate: {path} line {lineno} skipped: {problem}", file=sys.stderr)
                skipped += 1
                continue
            records.append(_without_off_shape_time(rec))
    return records, skipped


def _load_lite(path: Path) -> tuple[list[dict], int]:
    """Every record in one lite ledger that has the writer's current shape, and the
    count of the other non-blank lines, given on stderr as one line."""
    shape = log_run.SHAPES[LITE_LEDGER]
    records: list[dict] = []
    dropped = 0
    with path.open("rb") as fh:
        for raw in fh:
            if not raw.strip():
                continue
            try:
                rec = json.loads(raw.decode("utf-8"))
            except (ValueError, RecursionError):  # not UTF-8, not JSON, or nested too deeply
                dropped += 1
                continue
            if log_run.shape_problems(rec, shape):
                dropped += 1
                continue
            records.append(rec)
    if dropped:
        print(f"aggregate: {path}: {dropped} line(s) skipped, not in the current record shape",
              file=sys.stderr)
    return records, dropped


def _cap_hit(phase: dict) -> bool:
    """A phase that used its whole cap, with room to loop.

    A cap of 1 reached is a single pass, not exhaustion. A Revise that reached
    its cap and ended `ok` took its expected second round; see RESIDUE_PHASES.
    `>=`, because the writer does not refuse `rounds_used` above `rounds_cap`.
    """
    cap = phase.get("rounds_cap", 0)
    if not (cap > 1 and phase.get("rounds_used", 0) >= cap):
        return False
    return phase["name"] not in RESIDUE_PHASES or phase["status"] in REASON_STATUSES


def _reasons(rec: dict) -> list[str]:
    return [p["reason"] for p in rec["phases"]
            if p["status"] in REASON_STATUSES and p.get("reason")]


def time_and_tokens(records: list[dict]) -> dict:
    """`wall_minutes` and `tokens` over the records that carry them; each key is
    absent when none does. A record without one is counted as unrecorded."""
    out: dict = {}
    minutes = [rec["wall_minutes"] for rec in records if "wall_minutes" in rec]
    if minutes:
        out["wall_minutes"] = {"recorded": len(minutes), "unrecorded": len(records) - len(minutes),
                               "median": median(minutes)}
    counted = [rec["tokens"] for rec in records if rec.get("tokens")]
    if counted:
        by_source: dict[str, list[int]] = defaultdict(list)
        for tokens in counted:
            for source, count in tokens.items():
                by_source[source].append(count)
        out["tokens"] = {"recorded": len(counted), "unrecorded": len(records) - len(counted),
                         "by_source": {source: {"runs": len(counts), "total": sum(counts),
                                                "median": median(counts)}
                                       for source, counts in sorted(by_source.items())}}
    return out


def summarise_lite(ledgers: list[dict], records: list[dict]) -> dict:
    """The lite-pr window in short: how many runs, how many ended with a warned or
    failed phase, why, what review found, and the time and tokens.

    A lite-pr run writes its record only once it has opened a pull request, so
    `runs_analyzed` counts those runs and not the ones that stopped earlier.
    """
    found = [r["found"] for rec in records for p in rec["phases"]
             for r in p.get("findings_by_round", [])]
    reasons = Counter(reason for rec in records for reason in _reasons(rec))
    return {
        "ledgers": ledgers,
        "runs_analyzed": len(records),
        "ended_with_warn": sum(any(p["status"] in REASON_STATUSES for p in rec["phases"])
                               for rec in records),
        "warn_reasons": [{"reason": r, "count": c} for r, c in reasons.most_common(10)],
        "review_findings": sum(found),
        **time_and_tokens(records),
    }


def aggregate(records: list[dict]) -> dict:
    """The window metrics over the records given."""
    warn_reasons: Counter = Counter()
    unrecorded = 0
    asks_unrecorded = 0
    caps = {name: {"hit": 0, "total": 0} for name in CAPPED_PHASES}
    findings: dict[str, dict[str, int]] = defaultdict(
        lambda: {"found": 0, "phantom": 0, "runs": 0})
    asks: dict[str, Counter] = defaultdict(Counter)
    flags: Counter = Counter()
    flags_recorded = 0
    diagnose = {"recorded": 0, "runs": 0, "total": 0}
    spec = {"recorded": 0, "runs": 0, "total": 0}
    for rec in records:
        if "flags" in rec:  # absent on records written before the field existed
            flags_recorded += 1
            flags.update(set(rec["flags"]))
        if "escalated_to_diagnose" in rec:
            diagnose["recorded"] += 1
            diagnose["runs"] += rec["escalated_to_diagnose"] > 0
            diagnose["total"] += rec["escalated_to_diagnose"]
        if "spec_mismatches" in rec:  # present only when the reviewer read a spec on a reviewed diff
            spec["recorded"] += 1
            spec["runs"] += rec["spec_mismatches"] > 0
            spec["total"] += rec["spec_mismatches"]
        for reason in _reasons(rec):
            if reason in PLACEHOLDER_REASONS:
                unrecorded += 1
            else:
                warn_reasons[reason] += 1
        for phase in rec["phases"]:
            if phase["name"] in caps and phase.get("rounds_cap", 0) > 1:
                caps[phase["name"]]["total"] += 1
                caps[phase["name"]]["hit"] += _cap_hit(phase)
        by_agent = rec.get("routing", {}).get("revise_findings_by_tier", {})
        for agent, counts in by_agent.items():
            findings[agent]["found"] += counts["found"]
            findings[agent]["phantom"] += counts["phantom"]
            findings[agent]["runs"] += 1
        for ask in rec.get("asks", []):
            if ask["header"] == NOT_RECORDED:  # one header for every question
                asks_unrecorded += 1
            else:
                asks[ask["header"]][ask["choice"]] += 1
    stamps = sorted(rec["ts"] for rec in records)
    return {
        "runs_analyzed": len(records),
        "window": {"first_ts": stamps[0] if stamps else None,
                   "last_ts": stamps[-1] if stamps else None},
        "warn_reasons": [{"reason": r, "count": c} for r, c in warn_reasons.most_common(10)],
        "warn_reasons_unrecorded": unrecorded,
        "cap_exhaustion": {name.lower(): counts for name, counts in caps.items()},
        "revise_findings": {agent: dict(c) for agent, c in sorted(findings.items())},
        "asks": [{"header": h, "choices": dict(c)} for h, c in asks.items()],
        "asks_unrecorded": asks_unrecorded,
        "flags": {"recorded": flags_recorded,
                  "runs": dict(sorted(flags.items(), key=lambda kv: (-kv[1], kv[0])))},
        "diagnose_escalations": diagnose,
        "spec_mismatches": spec,
    }


# What started a Revise round after the first, read from the writer. A record from a
# newer plugin may carry a value not listed here; it is counted under its own arm.
ROUND_TRIGGERS = log_run.ROUND_TRIGGERS


def round_2_yield(records: list[tuple[str, dict]]) -> dict:
    """How often Revise's second round still finds something.

    Round 2 runs only after round 1 applied a protected-area fix
    (spec-to-pr's Revise reference); this is the health check on
    that default. A change counts when
    its Revise `findings_by_round` holds a round >= 2, and surfaces when such a
    round found at least one blocking Critical or Important. Changes are distinct
    (ledger, change) pairs, so a re-run change counts once. `records` is
    (ledger, record) over the window.

    `by_trigger` splits the same counts by what started each later round, so a
    weak arm cannot hide behind a strong one. A change counts once under every
    trigger its later rounds carry; a round from before triggers were recorded
    counts as `unrecorded`.
    """
    changes: set[tuple[str, str]] = set()
    surfaced: set[tuple[str, str]] = set()
    chains: set[tuple[str, str]] = set()
    by_trigger: dict[str, dict[str, set]] = {}
    for ledger, rec in records:
        later = [r for p in rec["phases"] if p["name"] == FINDINGS_PHASE
                 for r in p.get("findings_by_round", []) if r["round"] >= 2]
        if not later:
            continue
        key = (ledger, rec["change"])
        changes.add(key)
        chains.add((ledger, rec["ts"][:10]))
        if any(r["found"] >= 1 for r in later):
            surfaced.add(key)
        for r in later:
            arm = by_trigger.setdefault(r.get("trigger", "unrecorded"), {"changes": set(), "surfaced": set()})
            arm["changes"].add(key)
            if r["found"] >= 1:
                arm["surfaced"].add(key)
    return {
        "changes_with_round_2": len(changes),
        "surfaced_critical_or_important": len(surfaced),
        "by_trigger": {name: {"changes": len(arm["changes"]), "surfaced": len(arm["surfaced"])}
                       for name, arm in sorted(by_trigger.items())},
        "chains": len(chains),
        "chain_proxy": CHAIN_PROXY,
    }


def nudge(records: list[dict]) -> str | None:
    """One line suggesting the retro, or None, over the last NUDGE_RUNS records."""
    recent = records[-NUDGE_RUNS:]
    why = []
    for name in NUDGE_PHASES:
        hits = sum(any(p["name"] == name and _cap_hit(p) for p in rec["phases"])
                   for rec in recent)
        if hits >= NUDGE_CAP_HITS:
            still = " and still warned or failed" if name in RESIDUE_PHASES else ""
            why.append(f"{name} hit its round cap{still} in {hits} of the last {len(recent)} runs")
    seen = Counter(r for rec in recent for r in set(_reasons(rec)) if r not in PLACEHOLDER_REASONS)
    for reason, count in seen.most_common():
        if count >= NUDGE_SAME_REASON:
            short = reason if len(reason) <= 80 else reason[:77] + "..."
            why.append(f'warn reason "{short}" recurred in {count} of the last {len(recent)} runs')
    if not why:
        return None
    return f"Retro nudge: {'; '.join(why)} - consider /cla:spec-to-pr-retro."


def _ledger_paths(explicit: list[Path] | None) -> tuple[list[Path], str, str | None]:
    """(paths, source, fallback reason). Raises when the repo root cannot be
    resolved."""
    if explicit:
        return explicit, "log", None
    local = _default_log_path()
    fleet_file = _runs_dir().parent / _FLEET_FILE
    try:
        roots = _fleet_roots(fleet_file)
    except FileNotFoundError:
        return [local], "local", f"no fleet file at {fleet_file}"
    except ValueError:
        return [local], "local", f"{fleet_file} lists no repo root"
    if not any(root.is_dir() for root in roots):
        return [local], "local", (f"{fleet_file} lists no repo root that exists on "
                                  f"this machine (its paths are per-machine)")
    return [root / "cla.io" / "retro" / local.name for root in roots], "fleet", None


def main() -> int:
    try:  # UTF-8 stdout, so a non-ASCII ask label survives a cp1252 console
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--log", type=Path, nargs="+", metavar="PATH",
                       help="read these ledgers instead of the fleet")
    group.add_argument("--nudge", action="store_true",
                       help="print one retro-nudge line or nothing, from this "
                            "repo's last 5 records; never fails")
    parser.add_argument("--limit", type=int, default=10,
                        help="window: the last N records PER LEDGER (default 10, 0 = all)")
    args = parser.parse_args()

    if args.nudge:
        try:
            path = _default_log_path()
            line = nudge(_load(path, quiet=True)[0]) if path.exists() else None
        except (OSError, ValueError, RuntimeError) as e:
            print(f"aggregate: no nudge ({e})", file=sys.stderr)
            return 0
        if line:
            print(line)
        return 0

    try:
        paths, source, fallback = _ledger_paths(args.log)
    except (ValueError, RuntimeError) as e:
        print(f"aggregate: {e}", file=sys.stderr)
        return 1
    if fallback:
        print(f"aggregate: reading this repo's ledger only — {fallback}", file=sys.stderr)

    ledgers: list[dict] = []
    window: list[tuple[str, dict]] = []
    skipped = 0
    seen: set[Path] = set()
    # `--log` names files, so only a lite ledger it names is read; the default reads the
    # one beside each spec-to-pr ledger.
    lite_paths = ([p for p in paths if p.name == LITE_LEDGER] if source == "log"
                  else [p.with_name(LITE_LEDGER) for p in paths])
    for path in paths:
        if path.name == LITE_LEDGER:
            continue
        key = path.resolve()
        if key in seen:  # one ledger named twice would double every count
            continue
        seen.add(key)
        records, bad = _load(path) if path.exists() else ([], 0)
        if not path.exists():
            print(f"aggregate: no ledger at {path}; contributing 0 runs", file=sys.stderr)
        skipped += bad
        kept = records[-args.limit:] if args.limit > 0 else records
        window += [(str(path), rec) for rec in kept]
        ledgers.append({"path": str(path), "found": path.exists(),
                        "records": len(records), "skipped": bad})

    result: dict = {"source": source}
    if fallback:
        result["fallback"] = fallback
    result["ledgers"] = ledgers
    result.update(aggregate([rec for _, rec in window]))
    result["skipped_records"] = skipped
    result["round_2_yield"] = round_2_yield(window)
    result.update(time_and_tokens([rec for _, rec in window]))

    lite_ledgers: list[dict] = []
    lite_window: list[dict] = []
    for path in lite_paths:
        key = path.resolve()
        if key in seen:
            continue
        seen.add(key)
        if not path.exists():
            if source == "log":  # named by the user, so its absence is worth a line
                print(f"aggregate: no ledger at {path}; contributing 0 runs", file=sys.stderr)
            continue
        records, bad = _load_lite(path)
        if not records and not bad:  # the empty file setup seeds
            continue
        lite_window += records[-args.limit:] if args.limit > 0 else records
        lite_ledgers.append({"path": str(path), "records": len(records), "skipped": bad})
    if lite_ledgers:
        result["lite_pr"] = summarise_lite(lite_ledgers, lite_window)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
