from __future__ import annotations

from dataclasses import replace

import pytest

from fitness_analytics.config import SimulationConfig
from fitness_analytics.simulate import Dataset, generate

SMALL = replace(SimulationConfig(), n_students=40, seed=7)


@pytest.fixture(scope="session")
def small_config() -> SimulationConfig:
    return SMALL


@pytest.fixture(scope="session")
def dataset() -> Dataset:
    return generate(SMALL)
