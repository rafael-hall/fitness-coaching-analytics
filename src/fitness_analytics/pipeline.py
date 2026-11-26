"""Run everything: generate -> export CSV -> load raw -> dbt build.

python -m fitness_analytics.pipeline                 # default: 600 students
python -m fitness_analytics.pipeline --students 100  # quicker
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

from .anomalies import inject_anomalies
from .config import SimulationConfig
from .export import write_export
from .load import load_raw
from .simulate import generate

ROOT = Path(__file__).resolve().parents[2]
TRANSFORM_DIR = ROOT / "transform"


def run_dbt(warehouse: Path, command: str = "build") -> bool:
    from dbt.cli.main import dbtRunner

    os.environ["WAREHOUSE_PATH"] = str(warehouse.resolve())
    result = dbtRunner().invoke(
        [command, "--project-dir", str(TRANSFORM_DIR), "--profiles-dir", str(TRANSFORM_DIR)]
    )
    return bool(result.success)


def run(config: SimulationConfig, data_dir: Path, skip_dbt: bool = False) -> bool:
    started = time.perf_counter()
    dataset = generate(config)
    set_logs, manifest = inject_anomalies(dataset["set_logs"], config)
    tables = {**dataset.tables, "set_logs": set_logs}
    export_dir = data_dir / "export"
    write_export(export_dir, tables, manifest)
    counts = load_raw(data_dir / "warehouse.duckdb", export_dir)
    elapsed = time.perf_counter() - started
    print(f"Generated and loaded in {elapsed:.1f}s:")
    for table, count in counts.items():
        print(f"  raw.{table:<18} {count:>9,} rows")
    if skip_dbt:
        return True
    return run_dbt(data_dir / "warehouse.duckdb")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--students", type=int, default=SimulationConfig.n_students)
    parser.add_argument("--seed", type=int, default=SimulationConfig.seed)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--skip-dbt", action="store_true", help="only generate and load")
    args = parser.parse_args(argv)
    config = replace(SimulationConfig(), n_students=args.students, seed=args.seed)
    return 0 if run(config, args.data_dir, skip_dbt=args.skip_dbt) else 1


if __name__ == "__main__":
    sys.exit(main())
