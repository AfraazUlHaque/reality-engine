"""Limits for a public demonstration server (``RE_PUBLIC_DEMO=1``).

There are no accounts, so everyone who opens a public server shares it.  These limits stop one visitor from
deleting another's records or filling the memory of a small host.  A local installation has none of them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from .errors import DemoLimit

MAX_PENDING_JOBS = 2  # one running and one waiting
MAX_KEPT_JOBS = 25  # finished records kept of each kind
MAX_STEP_TICKS = 50  # ticks one "step" request may compute

_SHARED_RECORDS = re.compile(r"^/api/(configs|experiments|scientist/runs|multiverse/trials)(/[^/]+)?/?$")


def forbidden(method: str, path: str) -> bool:
    """Whether a public server refuses this request outright."""
    match = _SHARED_RECORDS.match(path)
    if not match:
        return False
    return method == "DELETE" or (method == "POST" and match.group(1) == "configs")


def _limit(what: str, value: int, most: int) -> None:
    if value > most:
        raise DemoLimit(f"the public demo allows at most {most} {what}; run it locally for more")


def check_queue(statuses: Iterable[str]) -> None:
    pending = sum(status in ("queued", "running") for status in statuses)
    if pending >= MAX_PENDING_JOBS:
        raise DemoLimit("the public demo is busy with other investigations; try again in a few minutes")


def check_run(rounds: int, samples: int) -> None:
    _limit("experiments per investigation", rounds, 10)
    _limit("observations per experiment", samples, 32)


def check_experiment(runs: int, rounds: int, samples: int, pool_size: int) -> None:
    _limit("runs per comparison", runs, 6)
    _limit("experiments per run", rounds, 8)
    _limit("observations per experiment", samples, 24)
    _limit("candidate experiments in the pool", pool_size, 150)


def check_trial(universes: int, ticks: int) -> None:
    _limit("universes per trial", universes, 6)
    _limit("ticks per universe", ticks, 1000)
