-- Source system model: the operational database of a (fictional) online
-- strength-training coaching app. A student signs up and fills an intake
-- form; the coach grants access for a period, prescribes programs and
-- answers feedback; students execute the programs in the app and log sets.
--
-- This file is the contract the synthetic generator must satisfy: the test
-- suite loads the generated data into these tables and every constraint has
-- to pass. The warehouse does NOT load data through this schema: raw exports
-- land as text and are typed and cleaned in dbt staging (see transform/).
--
-- Dialect: DuckDB (also valid PostgreSQL).

create table students (
    student_id          integer primary key,
    signup_date         date        not null,
    birth_year          integer     not null check (birth_year between 1940 and 2010),
    sex                 varchar     not null check (sex in ('F', 'M')),
    experience_level    varchar     not null check (experience_level in ('beginner', 'intermediate', 'advanced')),
    training_location   varchar     not null check (training_location in ('gym', 'home')),
    goal                varchar     not null check (goal in ('hypertrophy', 'fat_loss', 'strength', 'general_health')),
    acquisition_channel varchar     not null check (acquisition_channel in ('instagram', 'referral', 'organic_search', 'paid_ads')),
    injury_history      boolean     not null
);

create table exercises (
    exercise_id   integer primary key,
    name          varchar not null unique,
    muscle_group  varchar not null,
    equipment     varchar not null check (equipment in ('barbell', 'dumbbell', 'machine', 'cable', 'kettlebell', 'band', 'bodyweight')),
    category      varchar not null check (category in ('strength', 'core', 'conditioning')),
    is_compound   boolean not null,
    -- joint most often involved when a student reports discomfort
    stress_area   varchar not null check (stress_area in ('knee', 'lower_back', 'shoulder', 'none'))
);

-- Intake form (training history, goals, injuries). The first submission is a
-- step of onboarding; students may update it later (one row per submission).
create table intake_submissions (
    submission_id integer   primary key,
    student_id    integer   not null references students (student_id),
    submitted_at  timestamp not null
);

-- Access to the coaching service, granted manually by the coach for a period
-- (payment happens outside the app). A renewal is a new row. The coach can end
-- an access early (revoked) or keep it open after it expires.
create table coaching_access (
    access_id                integer   primary key,
    student_id               integer   not null references students (student_id),
    granted_at               timestamp not null,
    starts_on                date      not null,
    expires_on               date,     -- null = no expiry date
    status                   varchar   not null check (status in ('active', 'expired', 'revoked')),
    ended_on                 date,     -- set when revoked
    keep_access_after_expiry boolean   not null,
    check (expires_on is null or expires_on >= starts_on),
    check ((status = 'revoked') = (ended_on is not null)),
    check (ended_on is null or ended_on >= starts_on)
);

-- A program is prescribed to one student for a period (usually 4 to 12 weeks).
-- Workouts follow a rotation (A -> B -> C) or fixed weekdays.
-- Business rule (not expressible as a simple constraint, tested in dbt):
-- a student never has two overlapping programs.
create table programs (
    program_id        integer   primary key,
    student_id        integer   not null references students (student_id),
    split             varchar   not null check (split in ('full_body', 'push_pull_legs', 'upper_lower', 'ppl_upper_lower')),
    goal              varchar   not null,
    schedule_type     varchar   not null check (schedule_type in ('sequence', 'fixed_days')),
    sessions_per_week integer   not null check (sessions_per_week between 1 and 7),
    assigned_at       timestamp not null,
    start_date        date      not null,
    end_date          date      not null,
    status            varchar   not null check (status in ('active', 'completed', 'cancelled')),
    check (end_date >= start_date)
);

-- Workouts A, B, C... of a program. An extra workout sits outside the plan.
create table workouts (
    workout_id integer primary key,
    program_id integer not null references programs (program_id),
    label      varchar not null,
    name       varchar not null,
    position   integer not null check (position >= 1),
    is_extra   boolean not null,
    weekdays   varchar,  -- fixed days, ISO numbers ('1,4' = Monday and Thursday)
    unique (program_id, label),
    unique (program_id, position),
    check (not (is_extra and weekdays is not null))
);

-- Prescription of one exercise inside a workout.
create table workout_exercises (
    workout_exercise_id integer primary key,
    workout_id          integer not null references workouts (workout_id),
    exercise_id         integer not null references exercises (exercise_id),
    position            integer not null check (position >= 1),
    prescribed_sets     integer not null check (prescribed_sets between 1 and 10),
    rep_min             integer not null check (rep_min >= 1),
    rep_max             integer not null,
    rest_seconds        integer not null check (rest_seconds between 0 and 600),
    -- exercises sharing a group_key are done back to back (bi-set)
    group_type          varchar not null check (group_type in ('single', 'bi_set')),
    group_key           integer,
    unique (workout_id, position),
    check (rep_max >= rep_min),
    check ((group_type = 'single') = (group_key is null))
);

-- Up to two exercises the student may do instead of the prescribed one.
create table workout_exercise_alternatives (
    workout_exercise_id integer not null references workout_exercises (workout_exercise_id),
    exercise_id         integer not null references exercises (exercise_id),
    position            integer not null check (position between 1 and 2),
    primary key (workout_exercise_id, exercise_id),
    unique (workout_exercise_id, position)
);

-- One workout performed by a student. finished_at is null when the student
-- abandoned the session. Logging sets is optional: a finished session may
-- have none.
create table sessions (
    session_id  integer primary key,
    student_id  integer   not null references students (student_id),
    workout_id  integer   not null references workouts (workout_id),
    started_at  timestamp not null,
    finished_at timestamp,
    check (finished_at is null or finished_at > started_at)
);

-- One set logged by the student. load_kg is null for bodyweight and band
-- exercises. performed_exercise_id is set when the student did one of the
-- listed alternatives instead. received_at is when the server got the record:
-- the app works offline and syncs later, so it can be hours after logged_at.
create table set_logs (
    set_log_id            integer       primary key,
    session_id            integer       not null references sessions (session_id),
    workout_exercise_id   integer       not null references workout_exercises (workout_exercise_id),
    performed_exercise_id integer       references exercises (exercise_id),
    set_number            integer       not null check (set_number >= 1),
    load_kg               decimal(6, 2) check (load_kg between 0 and 1000),
    reps                  integer       not null check (reps between 0 and 500),
    logged_at             timestamp     not null,
    received_at           timestamp     not null,
    unique (session_id, workout_exercise_id, set_number),
    check (received_at >= logged_at)
);

-- Optional end-of-session feedback. Pain can be reported without an area or
-- intensity. The coach reads it, may reply (short text, not a chat) and marks
-- it resolved.
create table session_feedback (
    session_id      integer   primary key references sessions (session_id),
    rpe             integer   not null check (rpe between 0 and 10),  -- rate of perceived exertion
    had_pain        boolean   not null,
    pain_area       varchar   check (pain_area in ('knee', 'lower_back', 'shoulder', 'other')),
    pain_intensity  integer   check (pain_intensity between 1 and 10),
    comment         varchar,
    submitted_at    timestamp not null,
    comment_read_at timestamp,
    coach_reply     varchar,
    replied_at      timestamp,
    resolved_at     timestamp,
    check (had_pain or (pain_area is null and pain_intensity is null)),
    check (comment is not null or comment_read_at is null),
    check ((coach_reply is null) = (replied_at is null)),
    check (comment_read_at is null or comment_read_at >= submitted_at),
    check (replied_at is null or replied_at >= submitted_at),
    check (resolved_at is null or resolved_at >= submitted_at)
);

-- Short in-app banner campaigns the coach schedules on a tab of the app
-- (text only: a title and a period).
create table in_app_banners (
    banner_id  integer primary key,
    placement  varchar not null check (placement in ('workouts_tab', 'courses_tab')),
    title      varchar not null,
    starts_on  date    not null,
    ends_on    date    not null,
    check (ends_on >= starts_on)
);
