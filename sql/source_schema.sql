-- Source system model: the operational database of a (fictional) online
-- strength-training coaching app. A coach prescribes programs; students
-- execute them in the app and log every set.
--
-- This file is the contract the synthetic generator must satisfy: the test
-- suite loads the generated data into these tables and every constraint has
-- to pass. The warehouse does NOT load data through this schema: raw exports
-- land as text and are typed and cleaned in dbt staging (see transform/).
--
-- Dialect: DuckDB (also valid PostgreSQL except where noted).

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

-- A program is prescribed to one student for a period (usually 4 to 12 weeks).
-- Business rule (not expressible as a simple constraint, tested in dbt):
-- a student never has two overlapping programs.
create table programs (
    program_id        integer primary key,
    student_id        integer not null references students (student_id),
    split             varchar not null check (split in ('full_body', 'push_pull_legs', 'upper_lower', 'ppl_upper_lower')),
    goal              varchar not null,
    sessions_per_week integer not null check (sessions_per_week between 1 and 7),
    start_date        date    not null,
    end_date          date    not null,
    status            varchar not null check (status in ('active', 'completed', 'cancelled')),
    check (end_date >= start_date)
);

-- Workouts A, B, C... of a program, done in rotation.
create table workouts (
    workout_id integer primary key,
    program_id integer not null references programs (program_id),
    label      varchar not null,
    name       varchar not null,
    position   integer not null check (position >= 1),
    unique (program_id, label),
    unique (program_id, position)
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

-- One workout performed by a student. finished_at is null when the student
-- abandoned the session before finishing it.
create table sessions (
    session_id  integer primary key,
    student_id  integer   not null references students (student_id),
    workout_id  integer   not null references workouts (workout_id),
    started_at  timestamp not null,
    finished_at timestamp,
    check (finished_at is null or finished_at > started_at)
);

-- One set logged by the student. load_kg is null for bodyweight and band
-- exercises. received_at is when the server got the record: the app works
-- offline and syncs later, so it can be hours after logged_at.
create table set_logs (
    set_log_id          integer primary key,
    session_id          integer   not null references sessions (session_id),
    workout_exercise_id integer   not null references workout_exercises (workout_exercise_id),
    set_number          integer   not null check (set_number >= 1),
    load_kg             decimal(6, 2) check (load_kg > 0),
    reps                integer   not null check (reps between 0 and 100),
    logged_at           timestamp not null,
    received_at         timestamp not null,
    unique (session_id, workout_exercise_id, set_number),
    check (received_at >= logged_at)
);

-- Optional end-of-session feedback (students may skip it).
create table session_feedback (
    session_id     integer primary key references sessions (session_id),
    rpe            integer not null check (rpe between 0 and 10),  -- rate of perceived exertion
    had_pain       boolean not null,
    pain_area      varchar check (pain_area in ('knee', 'lower_back', 'shoulder', 'other')),
    pain_intensity integer check (pain_intensity between 1 and 10),
    submitted_at   timestamp not null,
    check (
        (had_pain and pain_area is not null and pain_intensity is not null)
        or (not had_pain and pain_area is null and pain_intensity is null)
    )
);
