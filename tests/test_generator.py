from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from datetime import date
from itertools import pairwise

import pytest

from fitness_analytics.anomalies import inject_anomalies
from fitness_analytics.catalog import EXERCISES_BY_ID
from fitness_analytics.config import SimulationConfig
from fitness_analytics.simulate import TABLE_COLUMNS, generate


def test_same_seed_gives_identical_data(dataset, small_config):
    assert generate(small_config).tables == dataset.tables


def test_different_seed_gives_different_data(dataset, small_config):
    other = generate(replace(small_config, seed=small_config.seed + 1))
    assert other["sessions"] != dataset["sessions"]


def test_rows_have_exactly_the_exported_columns(dataset):
    for table, columns in TABLE_COLUMNS.items():
        assert dataset[table], f"{table} is empty"
        assert all(list(row) == columns for row in dataset[table]), table


def test_sessions_happen_after_signup_and_inside_the_window(dataset, small_config):
    signup = {s["student_id"]: s["signup_date"] for s in dataset["students"]}
    for session in dataset["sessions"]:
        day = session["started_at"].date()
        assert signup[session["student_id"]] < day <= small_config.end_date


def test_programs_of_a_student_never_overlap(dataset):
    by_student = defaultdict(list)
    for p in dataset["programs"]:
        by_student[p["student_id"]].append((p["start_date"], p["end_date"]))
    for periods in by_student.values():
        periods.sort()
        for (_, end), (next_start, _) in pairwise(periods):
            assert next_start > end


def test_loads_respect_equipment(dataset):
    exercise_of = {
        we["workout_exercise_id"]: EXERCISES_BY_ID[we["exercise_id"]]
        for we in dataset["workout_exercises"]
    }
    for row in dataset["set_logs"]:
        exercise = exercise_of[row["workout_exercise_id"]]
        if exercise.base_load_kg is None:
            assert row["load_kg"] is None
        else:
            assert row["load_kg"] > 0
            steps = row["load_kg"] / exercise.increment_kg
            assert abs(steps - round(steps)) < 1e-6, "load must be a multiple of the increment"


def test_pain_fields_are_consistent(dataset):
    for fb in dataset["session_feedback"]:
        assert 0 <= fb["rpe"] <= 10
        if fb["had_pain"]:
            assert fb["pain_area"] in {"knee", "lower_back", "shoulder", "other"}
            assert 1 <= fb["pain_intensity"] <= 10
        else:
            assert fb["pain_area"] is None and fb["pain_intensity"] is None


def test_loads_go_up_for_students_who_keep_training():
    data = generate(replace(SimulationConfig(), n_students=60, seed=3))
    student_of = {s["session_id"]: s["student_id"] for s in data["sessions"]}
    exercise_of = {we["workout_exercise_id"]: we["exercise_id"] for we in data["workout_exercises"]}
    history = defaultdict(list)
    for row in data["set_logs"]:
        if row["load_kg"] is not None and row["set_number"] == 1:
            key = (student_of[row["session_id"]], exercise_of[row["workout_exercise_id"]])
            history[key].append(row["load_kg"])
    long_histories = [loads for loads in history.values() if len(loads) >= 30]
    assert long_histories
    improved = sum(loads[-1] > loads[0] for loads in long_histories)
    assert improved / len(long_histories) > 0.7


def test_anomalies_match_the_manifest(dataset, small_config):
    clean = dataset["set_logs"]
    dirty, manifest = inject_anomalies(clean, small_config)
    by_id = {r["set_log_id"]: r for r in clean}
    dirty_by_id = {r["set_log_id"]: r for r in dirty}

    assert len(dirty) == len(clean) + len(manifest["duplicate_set_log_ids"])
    assert len(manifest["duplicate_set_log_ids"]) == round(len(clean) * small_config.duplicate_rate)
    for set_log_id in manifest["load_typo_set_log_ids"]:
        typed = dirty_by_id[set_log_id]["load_kg"]
        assert typed == pytest.approx(by_id[set_log_id]["load_kg"] * 10)
    natural_keys = {(r["session_id"], r["workout_exercise_id"], r["set_number"]) for r in clean}
    for set_log_id in manifest["duplicate_set_log_ids"]:
        copy = dirty_by_id[set_log_id]
        assert set_log_id not in by_id
        assert (copy["session_id"], copy["workout_exercise_id"], copy["set_number"]) in natural_keys
    assert clean == dataset["set_logs"], "injection must not mutate its input"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"n_students": 0},
        {"start_date": date(2026, 1, 1), "end_date": date(2025, 1, 1)},
        {"duplicate_rate": 0.9},
    ],
)
def test_invalid_config_is_rejected(kwargs):
    with pytest.raises(ValueError):
        SimulationConfig(**kwargs)
