"""End to end: generate -> load -> dbt build, then check the cleaning against
the ground truth of the anomalies the generator injected."""

from __future__ import annotations

import json
from dataclasses import replace

import duckdb
import pytest

from fitness_analytics.config import SimulationConfig
from fitness_analytics.pipeline import run


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("data")
    config = replace(SimulationConfig(), n_students=120, seed=11)
    assert run(config, data_dir), "dbt build failed"
    manifest = json.loads((data_dir / "export" / "_anomalies.json").read_text())
    # same configuration as the connection dbt keeps open in this process
    con = duckdb.connect(str(data_dir / "warehouse.duckdb"))
    yield con, manifest
    con.close()


def test_every_duplicate_is_removed(warehouse):
    con, manifest = warehouse
    duplicates = manifest["duplicate_set_log_ids"]
    assert duplicates
    kept = con.execute(
        "select count(*) from marts.fct_set_logs where list_contains(?, set_log_id)",
        [duplicates],
    ).fetchone()[0]
    assert kept == 0


def test_load_typos_are_found_without_false_alarms(warehouse):
    con, manifest = warehouse
    typos = set(manifest["load_typo_set_log_ids"])
    flagged = {
        row[0]
        for row in con.execute(
            "select set_log_id from marts.fct_set_logs where load_check <> 'ok' "
            "and load_check <> 'no_load'"
        ).fetchall()
    }
    assert typos
    assert len(typos & flagged) / len(typos) >= 0.95  # recall
    assert len(flagged - typos) <= 0.05 * len(typos)  # false positives


def test_marts_are_populated(warehouse):
    con, _ = warehouse
    for table in (
        "dim_students",
        "fct_sessions",
        "mart_weekly_adherence",
        "mart_exercise_progression",
        "mart_cohort_retention",
        "mart_pain_rate_monthly",
        "mart_exercise_pain_rate",
        "mart_data_quality",
    ):
        assert con.execute(f"select count(*) from marts.{table}").fetchone()[0] > 0, table
