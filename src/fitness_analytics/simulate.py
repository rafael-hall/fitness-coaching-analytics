"""Simulation of students, programs, sessions, set logs and feedback.

The goal is not physiological accuracy but data with the *shape* of the real
thing, so the analytics layer has something meaningful to find:

* strength grows with diminishing returns and drops after long breaks, and the
  student raises the load when every set hits the top of the rep range
  ("double progression"), so load curves rise, flatten and dip;
* adherence starts high and decays, dips in the holidays and after pain;
* the weekly risk of dropping out grows after weak weeks and pain reports,
  and depends on the acquisition channel and on the signup month (January
  "resolution" signups churn faster);
* feedback is optional and gets skipped more as time goes by.

Everything is driven by one `random.Random(seed)`, so a seed always produces
exactly the same dataset.
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .catalog import (
    EXERCISES,
    EXERCISES_BY_ID,
    HOME_EQUIPMENT,
    PRESCRIPTION_BY_GOAL,
    SPLITS,
    UNLOADED_EQUIPMENT,
    WORKOUT_TEMPLATES,
    Exercise,
    split_for,
)
from .config import SimulationConfig

TABLE_COLUMNS: dict[str, list[str]] = {
    "students": [
        "student_id",
        "signup_date",
        "birth_year",
        "sex",
        "experience_level",
        "training_location",
        "goal",
        "acquisition_channel",
        "injury_history",
    ],
    "exercises": [
        "exercise_id",
        "name",
        "muscle_group",
        "equipment",
        "category",
        "is_compound",
        "stress_area",
    ],
    "programs": [
        "program_id",
        "student_id",
        "split",
        "goal",
        "sessions_per_week",
        "start_date",
        "end_date",
        "status",
    ],
    "workouts": ["workout_id", "program_id", "label", "name", "position"],
    "workout_exercises": [
        "workout_exercise_id",
        "workout_id",
        "exercise_id",
        "position",
        "prescribed_sets",
        "rep_min",
        "rep_max",
        "rest_seconds",
        "group_type",
        "group_key",
    ],
    "sessions": ["session_id", "student_id", "workout_id", "started_at", "finished_at"],
    "set_logs": [
        "set_log_id",
        "session_id",
        "workout_exercise_id",
        "set_number",
        "load_kg",
        "reps",
        "logged_at",
        "received_at",
    ],
    "session_feedback": [
        "session_id",
        "rpe",
        "had_pain",
        "pain_area",
        "pain_intensity",
        "submitted_at",
    ],
}

Row = dict[str, object]

LEVELS = ("beginner", "intermediate", "advanced")
LEVEL_WEIGHTS = (0.50, 0.35, 0.15)
GOALS = ("hypertrophy", "fat_loss", "strength", "general_health")
GOAL_WEIGHTS = (0.45, 0.30, 0.10, 0.15)
CHANNELS = ("instagram", "referral", "organic_search", "paid_ads")
CHANNEL_WEIGHTS = (0.45, 0.25, 0.15, 0.15)
CHANNEL_HAZARD = {"instagram": 1.0, "referral": 0.7, "organic_search": 0.9, "paid_ads": 1.35}

MEAN_ADHERENCE = {"beginner": 0.66, "intermediate": 0.75, "advanced": 0.84}
BASE_HAZARD = {"beginner": 0.012, "intermediate": 0.009, "advanced": 0.006}
SESSIONS_PER_WEEK = {"beginner": (2, 3), "intermediate": (3, 4), "advanced": (4, 5)}
LEVEL_STRENGTH = {"beginner": 0.65, "intermediate": 1.0, "advanced": 1.3}
STRENGTH_CEILING = {"beginner": 1.8, "intermediate": 1.4, "advanced": 1.15}
GAIN_RATE = {"beginner": 0.035, "intermediate": 0.02, "advanced": 0.01}
RESERVE_REPS = {"beginner": 2.5, "intermediate": 1.8, "advanced": 1.2}
TRAINING_DAYS = {2: (0, 3), 3: (0, 2, 4), 4: (0, 1, 3, 4), 5: (0, 1, 2, 3, 4)}
PROGRAM_WEEKS = ((4, 6, 8, 12), (0.15, 0.25, 0.45, 0.15))


@dataclass
class Dataset:
    tables: dict[str, list[Row]]

    def __getitem__(self, table: str) -> list[Row]:
        return self.tables[table]


@dataclass
class _Lift:
    """Strength state of one student on one loaded exercise."""

    e1rm: float  # estimated one-rep max (kg)
    ceiling: float  # where gains flatten out
    load: float  # current working load (kg)
    last_date: date | None = None


@dataclass
class _Program:
    row: Row
    workouts: list[tuple[Row, list[Row]]]
    next_index: int = 0

    @property
    def end(self) -> date:
        end_date = self.row["end_date"]
        assert isinstance(end_date, date)
        return end_date


@dataclass
class _Student:
    row: Row
    level: str
    sessions_per_week: int
    base_adherence: float
    hazard_multiplier: float
    hour: int
    day_shift: int
    preferences: dict[str, list[int]]
    lifts: dict[int, _Lift] = field(default_factory=dict)

    @property
    def training_days(self) -> list[int]:
        return sorted((d + self.day_shift) % 7 for d in TRAINING_DAYS[self.sessions_per_week])


def _round_to(value: float, step: float) -> float:
    return round(max(step, round(value / step) * step), 2)


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class Simulator:
    def __init__(self, config: SimulationConfig) -> None:
        self.cfg = config
        self.rng = random.Random(config.seed)
        self.tables: dict[str, list[Row]] = {name: [] for name in TABLE_COLUMNS}
        self._ids: dict[str, int] = dict.fromkeys(TABLE_COLUMNS, 0)

    def _next_id(self, table: str) -> int:
        self._ids[table] += 1
        return self._ids[table]

    # ------------------------------------------------------------------ run
    def run(self) -> Dataset:
        self.tables["exercises"] = [
            {c: getattr(e, c) for c in TABLE_COLUMNS["exercises"]} for e in EXERCISES
        ]
        for _ in range(self.cfg.n_students):
            self._simulate_student(self._new_student())
        return Dataset(self.tables)

    # ------------------------------------------------------------ students
    def _signup_date(self) -> date:
        cfg, rng = self.cfg, self.rng
        months: list[date] = []
        cursor = cfg.start_date.replace(day=1)
        while cursor <= cfg.end_date:
            months.append(cursor)
            cursor = (cursor + timedelta(days=32)).replace(day=1)
        seasonality = {1: 1.6, 2: 1.2, 3: 1.1, 12: 0.6}
        weights = [
            (1 + i / len(months)) * seasonality.get(m.month, 1.0) for i, m in enumerate(months)
        ]
        month = rng.choices(months, weights)[0]
        next_month = (month + timedelta(days=32)).replace(day=1)
        last_day = min(next_month - timedelta(days=1), cfg.end_date)
        first_day = max(month, cfg.start_date)
        return first_day + timedelta(days=rng.randint(0, (last_day - first_day).days))

    def _new_student(self) -> _Student:
        rng = self.rng
        level = rng.choices(LEVELS, LEVEL_WEIGHTS)[0]
        signup = self._signup_date()
        channel = rng.choices(CHANNELS, CHANNEL_WEIGHTS)[0]
        row: Row = {
            "student_id": self._next_id("students"),
            "signup_date": signup,
            "birth_year": rng.randint(1966, 2007),
            "sex": "F" if rng.random() < 0.62 else "M",
            "experience_level": level,
            "training_location": "gym" if rng.random() < 0.75 else "home",
            "goal": rng.choices(GOALS, GOAL_WEIGHTS)[0],
            "acquisition_channel": channel,
            "injury_history": rng.random() < 0.2,
        }
        self.tables["students"].append(row)

        january = signup.month == 1  # New Year's resolution signups fade faster
        mean = MEAN_ADHERENCE[level] - (0.08 if january else 0.0)
        base_adherence = rng.betavariate(mean * 10, (1 - mean) * 10)
        # less consistent students are also more likely to quit
        consistency = _clip((0.8 / base_adherence) ** 1.5, 0.5, 3.0)
        hazard = CHANNEL_HAZARD[channel] * (1.5 if january else 1.0) * consistency
        preferences: dict[str, list[int]] = {}
        for e in EXERCISES:
            preferences.setdefault(e.muscle_group, []).append(e.exercise_id)
        for ids in preferences.values():
            rng.shuffle(ids)
        return _Student(
            row=row,
            level=level,
            sessions_per_week=rng.choice(SESSIONS_PER_WEEK[level]),
            base_adherence=base_adherence,
            hazard_multiplier=hazard,
            hour=rng.choice([6, 7, 7, 12, 17, 18, 18, 19, 20]),
            day_shift=rng.choice([0, 0, 0, 1]),
            preferences=preferences,
        )

    def _simulate_student(self, st: _Student) -> None:
        cfg, rng = self.cfg, self.rng
        signup = st.row["signup_date"]
        assert isinstance(signup, date)
        # the coach reads the intake form and prescribes the first program
        start = signup + timedelta(days=rng.randint(1, 5))
        if start > cfg.end_date:
            return
        program = self._new_program(st, start)
        week_start = start - timedelta(days=start.weekday())
        weeks_active = 0
        recent_adherence: deque[float] = deque(maxlen=2)
        pain_until: date | None = None

        while week_start <= cfg.end_date:
            p_week = self._weekly_probability(st, weeks_active, week_start, pain_until)
            planned = done = 0
            for offset in st.training_days:
                day = week_start + timedelta(days=offset)
                if day < start or day > cfg.end_date:
                    continue
                while day > program.end:
                    program.row["status"] = "completed"
                    self._maybe_level_up(st, weeks_active)
                    program = self._new_program(st, program.end + timedelta(days=1))
                planned += 1
                if rng.random() < p_week:
                    done += 1
                    if self._simulate_session(st, program, day, weeks_active):
                        pain_until = day + timedelta(days=14)
            if planned:
                recent_adherence.append(done / planned)
            weeks_active += 1
            week_start += timedelta(days=7)
            if week_start > cfg.end_date:
                break
            in_pain = pain_until is not None and week_start <= pain_until
            if rng.random() < self._weekly_hazard(st, weeks_active, recent_adherence, in_pain):
                program.row["status"] = "cancelled"
                return
        if program.end < cfg.end_date:
            program.row["status"] = "completed"

    def _maybe_level_up(self, st: _Student, weeks_active: int) -> None:
        rng = self.rng
        if st.level == "beginner" and weeks_active >= 20 and rng.random() < 0.5:
            st.level = "intermediate"
            st.sessions_per_week = min(4, st.sessions_per_week + rng.choice([0, 1]))
        elif st.level == "intermediate" and weeks_active >= 52 and rng.random() < 0.25:
            st.level = "advanced"

    def _weekly_probability(
        self, st: _Student, weeks_active: int, week_start: date, pain_until: date | None
    ) -> float:
        p = st.base_adherence * (0.7 + 0.3 * math.exp(-weeks_active / 20))
        holiday = (week_start.month == 12 and week_start.day >= 20) or (
            week_start.month == 1 and week_start.day <= 6
        )
        if holiday:
            p *= 0.55
        elif week_start.month == 7:
            p *= 0.9
        if pain_until is not None and week_start <= pain_until:
            p *= 0.75
        return _clip(p + self.rng.gauss(0, 0.08), 0.02, 0.98)

    def _weekly_hazard(
        self, st: _Student, weeks_active: int, recent: deque[float], in_pain: bool
    ) -> float:
        h = BASE_HAZARD[st.row["experience_level"]]  # type: ignore[index]
        if weeks_active <= 3:
            h += 0.015
        if len(recent) == recent.maxlen and sum(recent) / len(recent) < 0.4:
            h += 0.04
        if in_pain:
            h += 0.02
        return h * st.hazard_multiplier

    # ------------------------------------------------------------ programs
    def _new_program(self, st: _Student, start: date) -> _Program:
        rng = self.rng
        goal = str(st.row["goal"])
        weeks = rng.choices(*PROGRAM_WEEKS)[0]
        split = split_for(st.level, st.sessions_per_week)
        row: Row = {
            "program_id": self._next_id("programs"),
            "student_id": st.row["student_id"],
            "split": split,
            "goal": goal,
            "sessions_per_week": st.sessions_per_week,
            "start_date": start,
            "end_date": start + timedelta(days=weeks * 7 - 1),
            "status": "active",
        }
        self.tables["programs"].append(row)

        rep_min, rep_max, rest, (min_sets, max_sets) = PRESCRIPTION_BY_GOAL[goal]
        workouts: list[tuple[Row, list[Row]]] = []
        for position, template in enumerate(SPLITS[split], start=1):
            workout: Row = {
                "workout_id": self._next_id("workouts"),
                "program_id": row["program_id"],
                "label": chr(ord("A") + position - 1),
                "name": template,
                "position": position,
            }
            self.tables["workouts"].append(workout)
            chosen: set[int] = set()
            prescriptions: list[Row] = []
            for group in WORKOUT_TEMPLATES[template]:
                exercise = self._pick_exercise(st, group, chosen)
                if exercise is None:
                    continue
                chosen.add(exercise.exercise_id)
                is_core = exercise.category == "core"
                prescriptions.append(
                    {
                        "workout_exercise_id": self._next_id("workout_exercises"),
                        "workout_id": workout["workout_id"],
                        "exercise_id": exercise.exercise_id,
                        "position": len(prescriptions) + 1,
                        "prescribed_sets": rng.randint(min_sets, max_sets),
                        "rep_min": 10 if is_core else rep_min,
                        "rep_max": 15 if is_core else rep_max,
                        "rest_seconds": 45 if is_core else rest,
                        "group_type": "single",
                        "group_key": None,
                    }
                )
            if goal == "fat_loss":  # pair consecutive exercises into bi-sets
                for i in range(0, len(prescriptions) - 1, 2):
                    if rng.random() < 0.5:
                        for p in prescriptions[i : i + 2]:
                            p["group_type"] = "bi_set"
                            p["group_key"] = i // 2 + 1
            self.tables["workout_exercises"].extend(prescriptions)
            workouts.append((workout, prescriptions))
        return _Program(row=row, workouts=workouts)

    def _pick_exercise(self, st: _Student, group: str, chosen: set[int]) -> Exercise | None:
        at_home = st.row["training_location"] == "home"
        candidates = [
            EXERCISES_BY_ID[i]
            for i in st.preferences[group]
            if i not in chosen and (not at_home or EXERCISES_BY_ID[i].equipment in HOME_EQUIPMENT)
        ]
        if not candidates:
            return None
        if not at_home:  # gym students mostly pick loaded exercises
            loaded = [e for e in candidates if e.equipment not in UNLOADED_EQUIPMENT]
            if loaded and self.rng.random() < 0.85:
                candidates = loaded
        # students keep their favourite exercises across programs most of the time
        return candidates[0] if self.rng.random() < 0.75 else self.rng.choice(candidates)

    # ------------------------------------------------------------ sessions
    def _simulate_session(
        self, st: _Student, program: _Program, day: date, weeks_active: int
    ) -> bool:
        """Simulate one session. Returns True when the student felt pain."""
        rng = self.rng
        workout, prescriptions = program.workouts[program.next_index % len(program.workouts)]
        program.next_index += 1

        started = datetime.combine(day, time(st.hour)) + timedelta(minutes=rng.randint(0, 59))
        session: Row = {
            "session_id": self._next_id("sessions"),
            "student_id": st.row["student_id"],
            "workout_id": workout["workout_id"],
            "started_at": started,
            "finished_at": None,
        }
        self.tables["sessions"].append(session)

        abandoned = rng.random() < 0.03
        n_exercises = rng.randint(1, max(1, len(prescriptions) - 1)) if abandoned else None
        offline = rng.random() < 0.15  # synced hours later
        sync_delay = timedelta(
            seconds=rng.randint(1800, 20 * 3600) if offline else rng.randint(1, 30)
        )

        clock = started + timedelta(minutes=rng.randint(3, 8))
        stressed: list[str] = []
        struggled = False
        for prescription in prescriptions[:n_exercises]:
            exercise = EXERCISES_BY_ID[int(prescription["exercise_id"])]  # type: ignore[arg-type]
            sets = self._perform_exercise(st, exercise, prescription, day)
            rest = int(prescription["rest_seconds"])  # type: ignore[arg-type]
            for set_number, (load, reps) in enumerate(sets, start=1):
                clock += timedelta(seconds=rng.randint(30, 60))
                self.tables["set_logs"].append(
                    {
                        "set_log_id": self._next_id("set_logs"),
                        "session_id": session["session_id"],
                        "workout_exercise_id": prescription["workout_exercise_id"],
                        "set_number": set_number,
                        "load_kg": load,
                        "reps": reps,
                        "logged_at": clock,
                        "received_at": clock + sync_delay,
                    }
                )
                clock += timedelta(seconds=int(rest * rng.uniform(0.8, 1.4)))
            if exercise.stress_area != "none":
                stressed.append(exercise.stress_area)
            struggled |= min(r for _, r in sets) < int(prescription["rep_min"])  # type: ignore[arg-type]
            clock += timedelta(seconds=rng.randint(60, 120))
        if not abandoned:
            session["finished_at"] = clock + timedelta(minutes=rng.randint(2, 6))

        goal_effort = {"strength": 0.8, "hypertrophy": 0.4, "fat_loss": 0.3, "general_health": -0.4}
        rpe = round(
            _clip(rng.gauss(6.3 + goal_effort[str(st.row["goal"])] + 0.7 * struggled, 1.2), 0, 10)
        )
        p_pain = 0.02 + 0.04 * bool(st.row["injury_history"]) + 0.01 * len(set(stressed))
        p_pain += 0.03 if rpe >= 9 else 0.0
        had_pain = rng.random() < p_pain

        p_feedback = 0.1 + 0.8 * math.exp(-weeks_active / 70)
        if abandoned:
            p_feedback *= 0.4
        if rng.random() < p_feedback:
            area = rng.choice(stressed) if stressed and rng.random() < 0.85 else "other"
            self.tables["session_feedback"].append(
                {
                    "session_id": session["session_id"],
                    "rpe": rpe,
                    "had_pain": had_pain,
                    "pain_area": area if had_pain else None,
                    "pain_intensity": min(10, 1 + int(rng.expovariate(0.45))) if had_pain else None,
                    "submitted_at": clock + timedelta(minutes=rng.randint(3, 15)),
                }
            )
        return had_pain

    def _perform_exercise(
        self, st: _Student, exercise: Exercise, prescription: Row, day: date
    ) -> list[tuple[float | None, int]]:
        rng = self.rng
        sets = int(prescription["prescribed_sets"])  # type: ignore[arg-type]
        rep_min = int(prescription["rep_min"])  # type: ignore[arg-type]
        rep_max = int(prescription["rep_max"])  # type: ignore[arg-type]

        if exercise.base_load_kg is None:
            target = rep_min + 0.6 * (rep_max - rep_min)
            return [(None, max(1, round(rng.gauss(target - 0.7 * k, 1.2)))) for k in range(sets)]

        lift = st.lifts.get(exercise.exercise_id)
        if lift is None:
            lift = self._new_lift(st, exercise, (rep_min + rep_max) / 2)
            st.lifts[exercise.exercise_id] = lift
        if lift.last_date is not None and (gap := (day - lift.last_date).days) > 14:
            lift.e1rm *= max(0.85, 1 - 0.004 * (gap - 14))  # detraining after a break

        e1rm_today = lift.e1rm * rng.gauss(1.0, 0.04)
        load = lift.load
        reserve = RESERVE_REPS[st.level]
        reps: list[int] = []
        for k in range(sets):
            possible = 30 * (e1rm_today / load - 1) - 0.9 * k  # inverse Epley, with fatigue
            reps.append(max(1, round(min(possible - reserve, rep_max + 1) + rng.gauss(0, 0.6))))

        # training effect: diminishing returns towards the ceiling
        lift.e1rm += lift.e1rm * GAIN_RATE[st.level] * max(0.0, 1 - lift.e1rm / lift.ceiling)
        # double progression
        if min(reps) >= rep_max and rng.random() < 0.85:
            lift.load = _round_to(load + exercise.increment_kg, exercise.increment_kg)
        elif reps[0] < rep_min:
            lift.load = _round_to(load - exercise.increment_kg, exercise.increment_kg)
        lift.last_date = day
        return [(load, r) for r in reps]

    def _new_lift(self, st: _Student, exercise: Exercise, target_reps: float) -> _Lift:
        assert exercise.base_load_kg is not None
        sex_factor = 1.5 if st.row["sex"] == "M" else 1.0
        e1rm = (
            exercise.base_load_kg
            * (1 + 10 / 30)
            * sex_factor
            * LEVEL_STRENGTH[st.level]
            * self.rng.lognormvariate(0, 0.15)
        )
        load = _round_to(e1rm / (1 + target_reps / 30) * 0.9, exercise.increment_kg)
        return _Lift(e1rm=e1rm, ceiling=e1rm * STRENGTH_CEILING[st.level], load=load)


def generate(config: SimulationConfig | None = None) -> Dataset:
    """Generate a clean dataset (it satisfies every constraint of sql/source_schema.sql)."""
    return Simulator(config or SimulationConfig()).run()
