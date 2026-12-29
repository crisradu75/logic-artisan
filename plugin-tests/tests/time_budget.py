"""`budget(seconds)`: a wall-clock limit that grows on a machine slower than the reference one.

For the limit in an assertion on measured elapsed time (`assert elapsed < budget(2.0)`), and for
nothing else: a timeout handed to the code under test, or a check that a deadline fires, is
behaviour and keeps its fixed number.

The factor is the time of a small fixed workload (a CPU loop plus one interpreter start), divided
by `REFERENCE_SECONDS`, measured once per process on first use as the fastest of three samples, so
one stall while measuring does not loosen every limit. It is held between 1.0, so a fast
machine keeps the written limit, and 10.0, so a stall while measuring cannot remove the limit.
`CLA_TEST_TIME_FACTOR` replaces the measured factor with a number of your own, above 0 and at most 10.

`budget()` never returns more than its ceiling, by default `HOOK_CEILING_SECONDS`: these limits
guard hooks that the harness stops at 15 seconds, a bound no machine's slowness moves, so a limit
scaled past it would pass the very hang it is there to catch. Pass `ceiling=None` only for a
limit on something no hook timeout covers.
"""

from __future__ import annotations

import functools
import math
import os
import statistics
import subprocess
import sys
import time

# The median printed by `python3 plugin-tests/tests/time_budget.py` on the
# reference machine (Linux, 4 cores, idle, Python 3.13).
REFERENCE_SECONDS = 0.054

MIN_FACTOR = 1.0
MAX_FACTOR = 10.0
# Under the 15 second timeout every hook in `hooks.json` runs with.
HOOK_CEILING_SECONDS = 14.0
OVERRIDE_ENV = "CLA_TEST_TIME_FACTOR"


def _workload_seconds() -> float:
    started = time.perf_counter()
    total = 0
    for i in range(1_000_000):
        total += i % 7
    subprocess.run([sys.executable, "-c", "pass"], check=True)
    return time.perf_counter() - started


def _clamped(measured_seconds: float) -> float:
    return min(MAX_FACTOR, max(MIN_FACTOR, measured_seconds / REFERENCE_SECONDS))


@functools.lru_cache(maxsize=1)
def factor() -> float:
    override = os.environ.get(OVERRIDE_ENV, "").strip()
    if override:
        value = float(override)
        if not (math.isfinite(value) and 0 < value <= MAX_FACTOR):
            raise ValueError(f"{OVERRIDE_ENV} must be a number above 0 and at most {MAX_FACTOR}, not {override!r}")
        return value
    return _clamped(min(_workload_seconds() for _ in range(3)))


def budget(seconds: float, ceiling: float | None = HOOK_CEILING_SECONDS) -> float:
    scaled = seconds * factor()
    return scaled if ceiling is None else min(scaled, ceiling)


if __name__ == "__main__":
    print(f"{statistics.median(_workload_seconds() for _ in range(9)):.3f}")
