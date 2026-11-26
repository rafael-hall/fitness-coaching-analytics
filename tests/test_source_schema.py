"""The generator must produce data that the operational schema accepts."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from fitness_analytics.anomalies import inject_anomalies
from fitness_analytics.export import write_table
from fitness_analytics.simulate import TABLE_COLUMNS

SCHEMA = Path(__file__).resolve().parents[1] / "sql" / "source_schema.sql"


def _load(con: duckdb.DuckDBPyConnection, tmp_path: Path, tables: dict) -> None:
    for table in TABLE_COLUMNS:  # dict order respects foreign keys
        path = tmp_path / f"{table}.csv"
        write_table(path, table, tables[table])
        columns = ", ".join(TABLE_COLUMNS[table])
        con.execute(
            f"insert into {table} ({columns}) select {columns} "
            "from read_csv(?, header = true, all_varchar = true)",
            [path.as_posix()],
        )


@pytest.fixture
def con():
    connection = duckdb.connect()
    connection.execute(SCHEMA.read_text(encoding="utf-8"))
    yield connection
    connection.close()


def test_clean_data_satisfies_every_constraint(con, tmp_path, dataset):
    _load(con, tmp_path, dataset.tables)
    for table in TABLE_COLUMNS:
        count = con.execute(f"select count(*) from {table}").fetchone()[0]
        assert count == len(dataset[table])


def test_duplicated_sets_violate_the_schema(con, tmp_path, dataset, small_config):
    dirty, _ = inject_anomalies(dataset["set_logs"], small_config)
    with pytest.raises(duckdb.ConstraintException):
        _load(con, tmp_path, {**dataset.tables, "set_logs": dirty})


def test_schema_rejects_invalid_feedback(con, tmp_path, dataset):
    _load(con, tmp_path, dataset.tables)
    session_id = dataset["sessions"][0]["session_id"]
    con.execute("delete from session_feedback where session_id = ?", [session_id])
    with pytest.raises(duckdb.ConstraintException):  # pain without an area
        con.execute(
            "insert into session_feedback values (?, 7, true, null, 3, now())", [session_id]
        )
    with pytest.raises(duckdb.ConstraintException):  # RPE out of range
        con.execute(
            "insert into session_feedback values (?, 11, false, null, null, now())", [session_id]
        )
