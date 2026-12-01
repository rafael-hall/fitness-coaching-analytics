"""Inject realistic data quality problems into the set log export.

Real exports are never clean. Two problems common in mobile apps that work
offline are reproduced here:

* duplicates: the app retries a sync that had in fact succeeded, so the same
  set arrives twice with a new surrogate id and a later `received_at`;
* load typos: the student misses the decimal point (42.5 kg typed as 425).

The ids of every injected problem are returned in a manifest. It is the ground
truth the end-to-end tests use to measure how well the cleaning in dbt works.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from .config import SimulationConfig
from .simulate import Row


def inject_anomalies(
    set_logs: list[Row], config: SimulationConfig
) -> tuple[list[Row], dict[str, list[int]]]:
    """Return a dirty copy of `set_logs` and the manifest of injected problems."""
    rng = random.Random(config.seed + 1)
    rows = [dict(r) for r in set_logs]

    loaded = [r for r in rows if r["load_kg"]]  # skips null and zero loads
    typos = rng.sample(loaded, round(len(loaded) * config.load_typo_rate))
    for row in typos:
        row["load_kg"] = round(float(row["load_kg"]) * 10, 2)  # type: ignore[arg-type]

    next_id = max((int(r["set_log_id"]) for r in rows), default=0) + 1  # type: ignore[arg-type]
    duplicates: list[Row] = []
    for original in rng.sample(rows, round(len(rows) * config.duplicate_rate)):
        copy = dict(original)
        copy["set_log_id"] = next_id
        received = original["received_at"]
        assert isinstance(received, datetime)
        copy["received_at"] = received + timedelta(seconds=rng.randint(5, 3600))
        duplicates.append(copy)
        next_id += 1

    dirty = rows + duplicates
    dirty.sort(key=lambda r: (r["received_at"], r["set_log_id"]))  # export order
    manifest = {
        "load_typo_set_log_ids": sorted(int(r["set_log_id"]) for r in typos),  # type: ignore[arg-type]
        "duplicate_set_log_ids": [int(r["set_log_id"]) for r in duplicates],  # type: ignore[arg-type]
    }
    return dirty, manifest
