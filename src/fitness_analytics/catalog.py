"""Static reference data: exercise library and workout splits."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Exercise:
    exercise_id: int
    name: str
    muscle_group: str
    equipment: str
    category: str
    is_compound: bool
    stress_area: str
    # Typical working load (kg) for ~10 reps of an intermediate female
    # student; None for bodyweight and band exercises.
    base_load_kg: float | None
    increment_kg: float  # smallest practical load jump


HOME_EQUIPMENT = frozenset({"dumbbell", "kettlebell", "band", "bodyweight"})
UNLOADED_EQUIPMENT = frozenset({"band", "bodyweight"})

_E = Exercise
EXERCISES: tuple[Exercise, ...] = (
    # quads
    _E(1, "Back Squat", "quads", "barbell", "strength", True, "knee", 40, 2.5),
    _E(2, "Leg Press", "quads", "machine", "strength", True, "knee", 90, 5),
    _E(3, "Goblet Squat", "quads", "dumbbell", "strength", True, "knee", 14, 2),
    _E(4, "Bulgarian Split Squat", "quads", "dumbbell", "strength", True, "knee", 8, 1),
    _E(5, "Walking Lunge", "quads", "dumbbell", "strength", True, "knee", 8, 1),
    _E(6, "Leg Extension", "quads", "machine", "strength", False, "knee", 25, 2.5),
    _E(7, "Bodyweight Squat", "quads", "bodyweight", "strength", True, "knee", None, 0),
    # hamstrings
    _E(8, "Romanian Deadlift", "hamstrings", "barbell", "strength", True, "lower_back", 40, 2.5),
    _E(9, "Lying Leg Curl", "hamstrings", "machine", "strength", False, "none", 20, 2.5),
    _E(
        10,
        "Dumbbell Romanian Deadlift",
        "hamstrings",
        "dumbbell",
        "strength",
        True,
        "lower_back",
        12,
        2,
    ),
    _E(11, "Seated Leg Curl", "hamstrings", "machine", "strength", False, "none", 25, 2.5),
    _E(
        12,
        "Single-leg Romanian Deadlift",
        "hamstrings",
        "dumbbell",
        "strength",
        True,
        "lower_back",
        8,
        1,
    ),
    # glutes
    _E(13, "Hip Thrust", "glutes", "barbell", "strength", True, "none", 50, 5),
    _E(14, "Glute Bridge", "glutes", "bodyweight", "strength", False, "none", None, 0),
    _E(15, "Cable Kickback", "glutes", "cable", "strength", False, "none", 10, 1.25),
    _E(16, "Banded Lateral Walk", "glutes", "band", "strength", False, "none", None, 0),
    _E(17, "Kettlebell Swing", "glutes", "kettlebell", "conditioning", True, "lower_back", 12, 4),
    # calves
    _E(18, "Standing Calf Raise", "calves", "machine", "strength", False, "none", 40, 5),
    _E(19, "Single-leg Calf Raise", "calves", "bodyweight", "strength", False, "none", None, 0),
    # chest
    _E(20, "Bench Press", "chest", "barbell", "strength", True, "shoulder", 30, 2.5),
    _E(21, "Incline Dumbbell Press", "chest", "dumbbell", "strength", True, "shoulder", 10, 2),
    _E(22, "Machine Chest Fly", "chest", "machine", "strength", False, "none", 25, 2.5),
    _E(23, "Push-up", "chest", "bodyweight", "strength", True, "shoulder", None, 0),
    _E(24, "Dumbbell Floor Press", "chest", "dumbbell", "strength", True, "none", 10, 2),
    # back
    _E(25, "Lat Pulldown", "back", "cable", "strength", True, "none", 35, 2.5),
    _E(26, "Seated Cable Row", "back", "cable", "strength", True, "none", 35, 2.5),
    _E(27, "One-arm Dumbbell Row", "back", "dumbbell", "strength", True, "none", 12, 2),
    _E(28, "Pull-up", "back", "bodyweight", "strength", True, "shoulder", None, 0),
    _E(29, "Band Row", "back", "band", "strength", False, "none", None, 0),
    _E(30, "Barbell Row", "back", "barbell", "strength", True, "lower_back", 30, 2.5),
    # shoulders
    _E(31, "Dumbbell Overhead Press", "shoulders", "dumbbell", "strength", True, "shoulder", 8, 1),
    _E(32, "Lateral Raise", "shoulders", "dumbbell", "strength", False, "shoulder", 4, 1),
    _E(33, "Face Pull", "shoulders", "cable", "strength", False, "none", 15, 1.25),
    _E(34, "Machine Shoulder Press", "shoulders", "machine", "strength", True, "shoulder", 20, 2.5),
    _E(35, "Pike Push-up", "shoulders", "bodyweight", "strength", True, "shoulder", None, 0),
    # biceps
    _E(36, "Dumbbell Curl", "biceps", "dumbbell", "strength", False, "none", 7, 1),
    _E(37, "Cable Curl", "biceps", "cable", "strength", False, "none", 12, 1.25),
    _E(38, "Hammer Curl", "biceps", "dumbbell", "strength", False, "none", 7, 1),
    _E(39, "Band Curl", "biceps", "band", "strength", False, "none", None, 0),
    # triceps
    _E(40, "Triceps Pushdown", "triceps", "cable", "strength", False, "none", 15, 1.25),
    _E(
        41, "Overhead Triceps Extension", "triceps", "dumbbell", "strength", False, "shoulder", 8, 1
    ),
    _E(42, "Bench Dip", "triceps", "bodyweight", "strength", False, "shoulder", None, 0),
    # core
    _E(43, "Dead Bug", "core", "bodyweight", "core", False, "none", None, 0),
    _E(44, "Hanging Knee Raise", "core", "bodyweight", "core", False, "none", None, 0),
    _E(45, "Cable Crunch", "core", "cable", "core", False, "lower_back", 20, 2.5),
    _E(46, "Pallof Press", "core", "band", "core", False, "none", None, 0),
)

EXERCISES_BY_ID = {e.exercise_id: e for e in EXERCISES}

# Each workout is a list of muscle-group slots; one exercise is picked per slot.
WORKOUT_TEMPLATES: dict[str, list[str]] = {
    "Full Body 1": ["quads", "chest", "back", "shoulders", "core"],
    "Full Body 2": ["hamstrings", "back", "chest", "glutes", "core"],
    "Push": ["chest", "chest", "shoulders", "shoulders", "triceps"],
    "Pull": ["back", "back", "shoulders", "biceps", "core"],
    "Legs": ["quads", "quads", "hamstrings", "glutes", "calves"],
    "Upper 1": ["chest", "back", "shoulders", "biceps", "triceps"],
    "Upper 2": ["back", "chest", "shoulders", "triceps", "biceps"],
    "Lower 1": ["quads", "hamstrings", "glutes", "calves", "core"],
    "Lower 2": ["hamstrings", "quads", "glutes", "quads", "core"],
}

# Optional extra workout, outside the planned rotation (done on a free day).
EXTRA_WORKOUT = "Extra: Core and Glutes"
WORKOUT_TEMPLATES[EXTRA_WORKOUT] = ["core", "core", "glutes"]

SPLITS: dict[str, list[str]] = {
    "full_body": ["Full Body 1", "Full Body 2"],
    "push_pull_legs": ["Push", "Pull", "Legs"],
    "upper_lower": ["Upper 1", "Lower 1", "Upper 2", "Lower 2"],
    "ppl_upper_lower": ["Push", "Pull", "Legs", "Upper 1", "Lower 1"],
}

# rep_min, rep_max, rest_seconds, (min_sets, max_sets)
PRESCRIPTION_BY_GOAL: dict[str, tuple[int, int, int, tuple[int, int]]] = {
    "hypertrophy": (8, 12, 90, (3, 4)),
    "fat_loss": (12, 15, 60, (3, 3)),
    "strength": (4, 6, 150, (4, 5)),
    "general_health": (10, 15, 60, (2, 3)),
}


def split_for(level: str, sessions_per_week: int) -> str:
    if level == "beginner" or sessions_per_week <= 2:
        return "full_body"
    if sessions_per_week == 3:
        return "push_pull_legs"
    if sessions_per_week == 4:
        return "upper_lower"
    return "ppl_upper_lower"
