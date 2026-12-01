"""Simulation of an online coaching service, from signup to the last workout.

The goal is not physiological accuracy but data with the *shape* of the real
thing, so the analytics layer has something meaningful to find:

* onboarding is a funnel: signup -> intake form -> access granted by the coach
  -> first program -> first workout, with drop-off and waiting at each step;
* access is granted manually for a period (1 to 12 months) and renewed or not
  at the end, so students churn either by quitting or by not renewing;
* programs follow a rotation (A -> B -> C) or fixed weekdays, and may include
  an extra workout outside the plan;
* strength grows with diminishing returns and drops after long breaks, and the
  student raises the load when every set hits the top of the rep range
  ("double progression"), so load curves rise, flatten and dip;
* students swap an exercise for a listed alternative when the equipment is
  busy at peak hours or the joint it stresses is sore;
* logging is optional: a workout can be finished without logging any set, and
  pain can be reported without saying where;
* the coach answers feedback that needs attention (pain or a comment) and
  closes the rest in a weekly batch; answers get slower as the business grows;
* the coach runs short in-app banner campaigns; a training challenge on the
  workouts tab nudges attendance a little, a banner on the courses tab does
  not (a natural placebo for the campaign analysis);
* adherence starts high and decays, dips in the holidays and after pain; the
  weekly risk of quitting grows after weak weeks and pain, and depends on the
  acquisition channel and on the signup month.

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
    EXTRA_WORKOUT,
    HOME_EQUIPMENT,
    PRESCRIPTION_BY_GOAL,
    SPLITS,
    UNLOADED_EQUIPMENT,
    WORKOUT_TEMPLATES,
    Exercise,
    split_for,
)
from .config import SimulationConfig

# Column order of every exported table. The dict order respects foreign keys.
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
    "intake_submissions": ["submission_id", "student_id", "submitted_at"],
    "coaching_access": [
        "access_id",
        "student_id",
        "granted_at",
        "starts_on",
        "expires_on",
        "status",
        "ended_on",
        "keep_access_after_expiry",
    ],
    "programs": [
        "program_id",
        "student_id",
        "split",
        "goal",
        "schedule_type",
        "sessions_per_week",
        "assigned_at",
        "start_date",
        "end_date",
        "status",
    ],
    "workouts": ["workout_id", "program_id", "label", "name", "position", "is_extra", "weekdays"],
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
    "workout_exercise_alternatives": ["workout_exercise_id", "exercise_id", "position"],
    "sessions": ["session_id", "student_id", "workout_id", "started_at", "finished_at"],
    "set_logs": [
        "set_log_id",
        "session_id",
        "workout_exercise_id",
        "performed_exercise_id",
        "set_number",
        "load_kg",
        "reps",
        "logged_at",
        "received_at",
    ],
    "in_app_banners": ["banner_id", "placement", "title", "starts_on", "ends_on"],
    "session_feedback": [
        "session_id",
        "rpe",
        "had_pain",
        "pain_area",
        "pain_intensity",
        "comment",
        "submitted_at",
        "comment_read_at",
        "coach_reply",
        "replied_at",
        "resolved_at",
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
# paid ads bring more people who never finish onboarding
CHANNEL_INTAKE_DROP = {
    "instagram": 0.07,
    "referral": 0.03,
    "organic_search": 0.06,
    "paid_ads": 0.16,
}

MEAN_ADHERENCE = {"beginner": 0.66, "intermediate": 0.75, "advanced": 0.84}
BASE_HAZARD = {"beginner": 0.010, "intermediate": 0.007, "advanced": 0.005}
SESSIONS_PER_WEEK = {"beginner": (2, 3), "intermediate": (3, 4), "advanced": (4, 5)}
LEVEL_STRENGTH = {"beginner": 0.65, "intermediate": 1.0, "advanced": 1.3}
STRENGTH_CEILING = {"beginner": 1.8, "intermediate": 1.4, "advanced": 1.15}
GAIN_RATE = {"beginner": 0.035, "intermediate": 0.02, "advanced": 0.01}
RESERVE_REPS = {"beginner": 2.5, "intermediate": 1.8, "advanced": 1.2}
TRAINING_DAYS = {2: (0, 3), 3: (0, 2, 4), 4: (0, 1, 3, 4), 5: (0, 1, 2, 3, 4)}
PROGRAM_WEEKS = ((4, 6, 8, 12), (0.15, 0.25, 0.45, 0.15))
ACCESS_MONTHS = ((1, 3, 6, 12), (0.20, 0.40, 0.28, 0.12))
PEAK_HOURS = range(17, 21)
BUSY_EQUIPMENT = frozenset({"barbell", "machine"})

COMMENTS = (
    "Felt strong today.",
    "Short on time, went faster than usual.",
    "Gym was packed.",
    "Could I get a variation for this one?",
    "Loved this workout.",
    "Struggled with the last sets.",
)
PAIN_COMMENTS = (
    "Felt some discomfort, stopped early.",
    "Sore joint during the session.",
    "Pain got better after warming up.",
)
REPLIES = (
    "Thanks for the update, keep it up!",
    "Lower the load a little next time and focus on form.",
    "I swapped that exercise in your program.",
    "Let's talk about it in the next check-in.",
)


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
    workouts: list[tuple[Row, list[Row]]]  # planned workouts, in rotation order
    by_weekday: dict[int, int]  # fixed days: weekday (0 = Monday) -> workout index
    extra: tuple[Row, list[Row]] | None = None
    next_index: int = 0

    @property
    def end(self) -> date:
        end_date = self.row["end_date"]
        assert isinstance(end_date, date)
        return end_date

    def workout_for(self, day: date) -> tuple[Row, list[Row]]:
        if self.by_weekday:
            return self.workouts[self.by_weekday[day.weekday()]]
        workout = self.workouts[self.next_index % len(self.workouts)]
        self.next_index += 1
        return workout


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
    access: Row | None = None
    recent_adherence: deque[float] = field(default_factory=lambda: deque(maxlen=4))
    sore_area: str | None = None
    sore_until: date | None = None

    @property
    def training_days(self) -> list[int]:
        return sorted((d + self.day_shift) % 7 for d in TRAINING_DAYS[self.sessions_per_week])

    def is_sore(self, area: str, day: date) -> bool:
        return self.sore_area == area and self.sore_until is not None and day <= self.sore_until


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
        self._end_ts = datetime.combine(config.end_date, time(23, 59, 59))
        self._challenge_weeks = self._plan_banners()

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
        for access in self.tables["coaching_access"]:
            if access["status"] != "revoked":
                expires = access["expires_on"]
                ended = isinstance(expires, date) and expires < self.cfg.end_date
                access["status"] = "expired" if ended else "active"
        return Dataset(self.tables)

    # ---------------------------------------------------------- the coach
    def _coach_time(self, after: datetime, base_hours: float) -> datetime:
        """When the coach gets to a task: slower as the business grows, never on Sundays."""
        elapsed = (after.date() - self.cfg.start_date).days
        growth = 1 + 0.8 * elapsed / max(1, (self.cfg.end_date - self.cfg.start_date).days)
        done = after + timedelta(hours=base_hours * growth * self.rng.lognormvariate(0, 0.7))
        if done.weekday() == 6:
            done += timedelta(days=1)
        return done

    def _plan_banners(self) -> set[date]:
        """Schedule banner campaigns; returns the Mondays covered by a workouts-tab challenge.

        Uses its own random stream so campaigns don't shift the rest of the simulation.
        """
        rng = random.Random(self.cfg.seed + 2)
        challenge_weeks: set[date] = set()
        start = self.cfg.start_date + timedelta(days=(7 - self.cfg.start_date.weekday()) % 7)
        cursor = start + timedelta(weeks=3)
        while cursor + timedelta(weeks=2) <= self.cfg.end_date:
            placement = "workouts_tab" if rng.random() < 0.5 else "courses_tab"
            weeks = rng.choice([1, 2])
            ends = cursor + timedelta(days=7 * weeks - 1)
            self.tables["in_app_banners"].append(
                {
                    "banner_id": self._next_id("in_app_banners"),
                    "placement": placement,
                    "title": "Training challenge" if placement == "workouts_tab" else "New lessons",
                    "starts_on": cursor,
                    "ends_on": ends,
                }
            )
            if placement == "workouts_tab":
                challenge_weeks.update(cursor + timedelta(weeks=w) for w in range(weeks))
            cursor = ends + timedelta(days=1) + timedelta(weeks=rng.randint(1, 3))
        return challenge_weeks

    def _within_data(self, moment: datetime | None) -> datetime | None:
        return moment if moment is not None and moment <= self._end_ts else None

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

    def _submit_intake(self, st: _Student, at: datetime) -> None:
        self.tables["intake_submissions"].append(
            {
                "submission_id": self._next_id("intake_submissions"),
                "student_id": st.row["student_id"],
                "submitted_at": at,
            }
        )

    def _grant_access(self, st: _Student, granted_at: datetime, starts_on: date) -> Row:
        rng = self.rng
        months = rng.choices(*ACCESS_MONTHS)[0]
        keep = st.access["keep_access_after_expiry"] if st.access else rng.random() < 0.06
        access: Row = {
            "access_id": self._next_id("coaching_access"),
            "student_id": st.row["student_id"],
            "granted_at": granted_at,
            "starts_on": starts_on,
            "expires_on": starts_on + timedelta(days=30 * months - 1),
            "status": "active",
            "ended_on": None,
            "keep_access_after_expiry": keep,
        }
        self.tables["coaching_access"].append(access)
        st.access = access
        return access

    def _access_state(self, st: _Student, day: date) -> str:
        """'ok', 'lapse' (between two access periods) or 'stop' (access over)."""
        access = st.access
        assert access is not None
        starts, expires = access["starts_on"], access["expires_on"]
        assert isinstance(starts, date) and isinstance(expires, date)
        if day < starts:
            return "lapse"
        if day <= expires or access["keep_access_after_expiry"]:
            return "ok"
        # access just expired: renew or not, depending on recent engagement
        recent = st.recent_adherence
        engagement = sum(recent) / len(recent) if recent else 0.5
        if self.rng.random() < _clip(0.3 + 0.7 * engagement, 0.05, 0.97):
            gap = 0 if self.rng.random() < 0.75 else self.rng.randint(1, 10)
            starts_on = expires + timedelta(days=1 + gap)
            granted = datetime.combine(
                expires - timedelta(days=self.rng.randint(0, 4)), time(self.rng.randint(8, 20))
            )
            if gap:  # renewed late: the coach grants it once the student comes back
                granted = datetime.combine(starts_on, time(self.rng.randint(8, 20)))
            self._grant_access(st, granted, starts_on)
            return self._access_state(st, day)
        return "stop"

    def _simulate_student(self, st: _Student) -> None:
        cfg, rng = self.cfg, self.rng
        signup = st.row["signup_date"]
        assert isinstance(signup, date)

        # onboarding funnel: intake form -> access granted -> program assigned
        if rng.random() < CHANNEL_INTAKE_DROP[str(st.row["acquisition_channel"])]:
            return
        intake_at = datetime.combine(signup, time(rng.randint(7, 22), rng.randint(0, 59)))
        intake_at += timedelta(days=min(21, int(rng.expovariate(0.5))))
        if intake_at > self._end_ts:
            return
        self._submit_intake(st, intake_at)
        if rng.random() < 0.05:  # never hired the service
            return
        granted_at = self._coach_time(intake_at, base_hours=20)
        if granted_at > self._end_ts:
            return
        self._grant_access(st, granted_at, granted_at.date())
        assigned_at = self._coach_time(max(intake_at, granted_at), base_hours=18)
        start = assigned_at.date()
        if start > cfg.end_date:
            return
        program = self._new_program(st, start, assigned_at)

        week_start = start - timedelta(days=start.weekday())
        weeks_active = 0
        pain_until: date | None = None
        while week_start <= cfg.end_date:
            p_week = self._weekly_probability(st, weeks_active, week_start, pain_until)
            planned = done = 0
            for offset in st.training_days:
                day = week_start + timedelta(days=offset)
                if day < start or day > cfg.end_date:
                    continue
                state = self._access_state(st, day)
                if state == "stop":
                    program.row["status"] = "cancelled"
                    return
                if state == "lapse":
                    continue
                while day > program.end:
                    program.row["status"] = "completed"
                    self._maybe_level_up(st, weeks_active)
                    new_start = program.end + timedelta(days=1)
                    assigned = datetime.combine(
                        new_start - timedelta(days=rng.randint(0, 3)), time(rng.randint(8, 20))
                    )
                    program = self._new_program(st, new_start, assigned)
                if offset not in program.by_weekday and program.by_weekday:
                    continue  # days changed with a new program; this one is a rest day
                planned += 1
                if rng.random() < p_week:
                    done += 1
                    if self._simulate_session(st, program, day, weeks_active):
                        pain_until = day + timedelta(days=14)
            self._maybe_extra_session(st, program, week_start, weeks_active)
            if planned:
                st.recent_adherence.append(done / planned)
            weeks_active += 1
            week_start += timedelta(days=7)
            if week_start > cfg.end_date:
                break
            if rng.random() < 0.004:  # updates the intake form
                self._submit_intake(st, datetime.combine(week_start, time(rng.randint(7, 22))))
            assert st.access is not None
            started = st.access["starts_on"] <= week_start - timedelta(days=1)  # type: ignore[operator]
            if started and rng.random() < 0.0015:  # the coach ends the access early
                st.access["status"] = "revoked"
                st.access["ended_on"] = week_start - timedelta(days=1)
                program.row["status"] = "cancelled"
                return
            in_pain = pain_until is not None and week_start <= pain_until
            if rng.random() < self._weekly_hazard(st, weeks_active, in_pain):
                program.row["status"] = "cancelled"
                return
        if program.end < cfg.end_date:
            program.row["status"] = "completed"

    def _maybe_extra_session(
        self, st: _Student, program: _Program, week_start: date, weeks_active: int
    ) -> None:
        if program.extra is None or self.rng.random() > 0.15:
            return
        free_days = [d for d in (5, 6, 2) if d not in st.training_days]
        if not free_days:
            return
        day = week_start + timedelta(days=free_days[0])
        if not program.row["start_date"] <= day <= min(program.end, self.cfg.end_date):  # type: ignore[operator]
            return
        if self._access_state(st, day) != "ok":
            return
        workout, prescriptions = program.extra
        self._run_session(st, workout, prescriptions, day, weeks_active)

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
        if week_start in self._challenge_weeks:
            p *= 1.08  # a challenge banner nudges attendance
        if pain_until is not None and week_start <= pain_until:
            p *= 0.75
        return _clip(p + self.rng.gauss(0, 0.08), 0.02, 0.98)

    def _weekly_hazard(self, st: _Student, weeks_active: int, in_pain: bool) -> float:
        h = BASE_HAZARD[str(st.row["experience_level"])]
        if weeks_active <= 3:
            h += 0.015
        recent = list(st.recent_adherence)[-2:]
        if len(recent) == 2 and sum(recent) / 2 < 0.4:
            h += 0.04
        if in_pain:
            h += 0.02
        return h * st.hazard_multiplier

    # ------------------------------------------------------------ programs
    def _new_program(self, st: _Student, start: date, assigned_at: datetime) -> _Program:
        rng = self.rng
        goal = str(st.row["goal"])
        weeks = rng.choices(*PROGRAM_WEEKS)[0]
        split = split_for(st.level, st.sessions_per_week)
        n_workouts = len(SPLITS[split])
        fixed = st.level != "beginner" and n_workouts <= len(st.training_days)
        fixed = fixed and rng.random() < 0.35
        row: Row = {
            "program_id": self._next_id("programs"),
            "student_id": st.row["student_id"],
            "split": split,
            "goal": goal,
            "schedule_type": "fixed_days" if fixed else "sequence",
            "sessions_per_week": st.sessions_per_week,
            "assigned_at": assigned_at,
            "start_date": start,
            "end_date": start + timedelta(days=weeks * 7 - 1),
            "status": "active",
        }
        self.tables["programs"].append(row)

        by_weekday: dict[int, int] = {}
        if fixed:
            for i, weekday in enumerate(st.training_days):
                by_weekday[weekday] = i % n_workouts
        workouts = []
        for position, template in enumerate(SPLITS[split], start=1):
            days = sorted(d + 1 for d, w in by_weekday.items() if w == position - 1)
            weekdays = ",".join(str(d) for d in days) if days else None
            workouts.append(self._new_workout(st, row, position, template, False, weekdays))
        extra = None
        if rng.random() < 0.35:
            extra = self._new_workout(st, row, n_workouts + 1, EXTRA_WORKOUT, True, None)
        return _Program(row=row, workouts=workouts, by_weekday=by_weekday, extra=extra)

    def _new_workout(
        self,
        st: _Student,
        program: Row,
        position: int,
        template: str,
        is_extra: bool,
        weekdays: str | None,
    ) -> tuple[Row, list[Row]]:
        rng = self.rng
        goal = str(program["goal"])
        rep_min, rep_max, rest, (min_sets, max_sets) = PRESCRIPTION_BY_GOAL[goal]
        workout: Row = {
            "workout_id": self._next_id("workouts"),
            "program_id": program["program_id"],
            "label": chr(ord("A") + position - 1),
            "name": template,
            "position": position,
            "is_extra": is_extra,
            "weekdays": weekdays,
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
            prescription: Row = {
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
            prescriptions.append(prescription)
            self._add_alternatives(st, prescription, exercise)
        if goal == "fat_loss":  # pair consecutive exercises into bi-sets
            for i in range(0, len(prescriptions) - 1, 2):
                if rng.random() < 0.5:
                    for p in prescriptions[i : i + 2]:
                        p["group_type"] = "bi_set"
                        p["group_key"] = i // 2 + 1
        self.tables["workout_exercises"].extend(prescriptions)
        return workout, prescriptions

    def _candidates(self, st: _Student, group: str, excluded: set[int]) -> list[Exercise]:
        at_home = st.row["training_location"] == "home"
        return [
            EXERCISES_BY_ID[i]
            for i in st.preferences[group]
            if i not in excluded and (not at_home or EXERCISES_BY_ID[i].equipment in HOME_EQUIPMENT)
        ]

    def _pick_exercise(self, st: _Student, group: str, chosen: set[int]) -> Exercise | None:
        candidates = self._candidates(st, group, chosen)
        if not candidates:
            return None
        if st.row["training_location"] == "gym":  # gym students mostly pick loaded exercises
            loaded = [e for e in candidates if e.equipment not in UNLOADED_EQUIPMENT]
            if loaded and self.rng.random() < 0.85:
                candidates = loaded
        # students keep their favourite exercises across programs most of the time
        return candidates[0] if self.rng.random() < 0.75 else self.rng.choice(candidates)

    def _add_alternatives(self, st: _Student, prescription: Row, exercise: Exercise) -> None:
        roll = self.rng.random()
        count = 2 if roll < 0.15 else 1 if roll < 0.6 else 0
        options = self._candidates(st, exercise.muscle_group, {exercise.exercise_id})
        for position, alternative in enumerate(self.rng.sample(options, min(count, len(options)))):
            self.tables["workout_exercise_alternatives"].append(
                {
                    "workout_exercise_id": prescription["workout_exercise_id"],
                    "exercise_id": alternative.exercise_id,
                    "position": position + 1,
                }
            )
            prescription.setdefault("_alternatives", []).append(alternative)  # type: ignore[union-attr]

    # ------------------------------------------------------------ sessions
    def _simulate_session(
        self, st: _Student, program: _Program, day: date, weeks_active: int
    ) -> bool:
        """Simulate one planned session. Returns True when the student felt pain."""
        workout, prescriptions = program.workout_for(day)
        return self._run_session(st, workout, prescriptions, day, weeks_active)

    def _choose_exercise(self, st: _Student, prescription: Row, day: date) -> Exercise:
        prescribed = EXERCISES_BY_ID[int(prescription["exercise_id"])]  # type: ignore[arg-type]
        alternatives: list[Exercise] = prescription.get("_alternatives", [])  # type: ignore[assignment]
        if not alternatives:
            return prescribed
        p_swap = 0.03
        if st.hour in PEAK_HOURS and prescribed.equipment in BUSY_EQUIPMENT:
            p_swap += 0.10  # equipment taken at peak hours
        if st.is_sore(prescribed.stress_area, day):
            p_swap += 0.35  # avoids the sore joint
        return self.rng.choice(alternatives) if self.rng.random() < p_swap else prescribed

    def _run_session(
        self,
        st: _Student,
        workout: Row,
        prescriptions: list[Row],
        day: date,
        weeks_active: int,
    ) -> bool:
        rng = self.rng
        started = datetime.combine(day, time(st.hour)) + timedelta(minutes=rng.randint(0, 59))
        session: Row = {
            "session_id": self._next_id("sessions"),
            "student_id": st.row["student_id"],
            "workout_id": workout["workout_id"],
            "started_at": started,
            "finished_at": None,
        }
        self.tables["sessions"].append(session)

        roll = rng.random()
        abandoned = roll < 0.03
        logged_nothing = 0.03 <= roll < 0.06  # finished without logging any set
        n_exercises = rng.randint(1, max(1, len(prescriptions) - 1)) if abandoned else None
        if logged_nothing:
            n_exercises = 0
        offline = rng.random() < 0.15  # synced hours later
        sync_delay = timedelta(
            seconds=rng.randint(1800, 20 * 3600) if offline else rng.randint(1, 30)
        )

        clock = started + timedelta(minutes=rng.randint(3, 8))
        stressed: list[str] = []
        struggled = False
        for prescription in prescriptions[:n_exercises]:
            exercise = self._choose_exercise(st, prescription, day)
            swapped = exercise.exercise_id != prescription["exercise_id"]
            sets = self._perform_exercise(st, exercise, prescription, day)
            rest = int(prescription["rest_seconds"])  # type: ignore[arg-type]
            for set_number, (load, reps) in enumerate(sets, start=1):
                clock += timedelta(seconds=rng.randint(30, 60))
                if load is not None and rng.random() < 0.003:
                    load = 0.0  # load field left at zero
                self.tables["set_logs"].append(
                    {
                        "set_log_id": self._next_id("set_logs"),
                        "session_id": session["session_id"],
                        "workout_exercise_id": prescription["workout_exercise_id"],
                        "performed_exercise_id": exercise.exercise_id if swapped else None,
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
        if logged_nothing:
            clock = started + timedelta(minutes=rng.randint(30, 70))
        if not abandoned:
            session["finished_at"] = clock + timedelta(minutes=rng.randint(2, 6))

        goal_effort = {"strength": 0.8, "hypertrophy": 0.4, "fat_loss": 0.3, "general_health": -0.4}
        rpe = round(
            _clip(rng.gauss(6.3 + goal_effort[str(st.row["goal"])] + 0.7 * struggled, 1.2), 0, 10)
        )
        p_pain = 0.02 + 0.04 * bool(st.row["injury_history"]) + 0.01 * len(set(stressed))
        p_pain += 0.03 if rpe >= 9 else 0.0
        had_pain = rng.random() < p_pain
        area = rng.choice(stressed) if stressed and rng.random() < 0.85 else "other"
        if had_pain:
            st.sore_area, st.sore_until = area, day + timedelta(days=21)

        p_feedback = 0.1 + 0.8 * math.exp(-weeks_active / 70)
        if abandoned:
            p_feedback *= 0.4
        if rng.random() < p_feedback:
            self._feedback(session, rpe, had_pain, area, clock)
        return had_pain

    def _feedback(self, session: Row, rpe: int, had_pain: bool, area: str, clock: datetime) -> None:
        rng = self.rng
        submitted = clock + timedelta(minutes=rng.randint(3, 15))
        comment = None
        if rng.random() < (0.6 if had_pain else 0.2):
            comment = rng.choice(PAIN_COMMENTS if had_pain else COMMENTS)
        read_at = replied_at = resolved_at = None
        reply = None
        if had_pain or comment:
            answered = self._coach_time(submitted, base_hours=6 if had_pain else 16)
            read_at = submitted + (answered - submitted) * rng.uniform(0.3, 0.8)
            if rng.random() < 0.9:
                reply, replied_at = rng.choice(REPLIES), answered
            resolved_at = answered
        else:  # closed in the weekly "resolve all" pass, on a Monday morning
            days = 7 - submitted.weekday() + 7 * (rng.random() < 0.2)
            resolved_at = datetime.combine(submitted.date() + timedelta(days=days), time(9))
        read_at = self._within_data(read_at)
        replied_at = self._within_data(replied_at)
        if replied_at is None:
            reply = None
        self.tables["session_feedback"].append(
            {
                "session_id": session["session_id"],
                "rpe": rpe,
                "had_pain": had_pain,
                # pain can be reported without saying where or how much
                "pain_area": area if had_pain and rng.random() < 0.8 else None,
                "pain_intensity": (
                    min(10, 1 + int(rng.expovariate(0.45)))
                    if had_pain and rng.random() < 0.85
                    else None
                ),
                "comment": comment,
                "submitted_at": submitted,
                "comment_read_at": read_at if comment else None,
                "coach_reply": reply,
                "replied_at": replied_at,
                "resolved_at": self._within_data(resolved_at),
            }
        )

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
    dataset = Simulator(config or SimulationConfig()).run()
    for prescription in dataset["workout_exercises"]:
        prescription.pop("_alternatives", None)  # simulation-only helper
    return dataset
