"""Parameters of the simulation. Everything random flows from `seed`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class SimulationConfig:
    seed: int = 42
    n_students: int = 600
    start_date: date = date(2025, 1, 1)
    end_date: date = date(2026, 6, 30)

    # Data quality problems injected into the set log export (see anomalies.py).
    duplicate_rate: float = 0.01  # offline sync retries sent twice
    load_typo_rate: float = 0.002  # decimal point missed: 42.5 typed as 425

    def __post_init__(self) -> None:
        if self.n_students < 1:
            raise ValueError("n_students must be at least 1")
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        for name in ("duplicate_rate", "load_typo_rate"):
            value = getattr(self, name)
            if not 0 <= value < 0.5:
                raise ValueError(f"{name} must be in [0, 0.5)")
