"""Write tables as CSV files, the way the app's nightly export would."""

from __future__ import annotations

import csv
import json
from datetime import date, datetime
from pathlib import Path

from .simulate import TABLE_COLUMNS, Row


def _format(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def write_table(path: Path, table: str, rows: list[Row]) -> None:
    columns = TABLE_COLUMNS[table]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for row in rows:
            writer.writerow(_format(row[c]) for c in columns)


def write_export(directory: Path, tables: dict[str, list[Row]], manifest: dict) -> None:
    for table, rows in tables.items():
        write_table(directory / f"{table}.csv", table, rows)
    (directory / "_anomalies.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
