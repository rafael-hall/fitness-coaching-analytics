"""Extract-Load step: land the CSV export in the warehouse, untouched.

Every column lands as text (VARCHAR). Typing, renaming and cleaning happen in
dbt staging, where they are versioned, documented and tested. If the export
ever contains a malformed value, the load still succeeds and the problem shows
up in a staging test instead of breaking ingestion.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from .simulate import TABLE_COLUMNS

RAW_SCHEMA = "raw"


def load_raw(warehouse: Path, export_dir: Path) -> dict[str, int]:
    """(Re)create raw.<table> for every CSV in the export. Returns row counts."""
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with duckdb.connect(str(warehouse)) as con:
        con.execute(f"create schema if not exists {RAW_SCHEMA}")
        for table in TABLE_COLUMNS:
            csv_path = (export_dir / f"{table}.csv").resolve().as_posix()
            con.execute(
                f"create or replace table {RAW_SCHEMA}.{table} as "
                "select *, current_timestamp as _loaded_at "
                "from read_csv(?, header = true, all_varchar = true)",
                [csv_path],
            )
            result = con.execute(f"select count(*) from {RAW_SCHEMA}.{table}").fetchone()
            counts[table] = int(result[0]) if result else 0
    return counts
