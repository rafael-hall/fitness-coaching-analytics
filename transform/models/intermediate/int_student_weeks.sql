-- Student x week spine with planned and performed sessions.
-- Planned sessions are prorated by the days each program covers in the week
-- (programs start on any weekday), so partial weeks are not penalised.

with programs as (
    select
        programs.student_id,
        programs.program_id,
        programs.sessions_per_week,
        programs.start_date,
        least(programs.end_date, activity.adherence_window_end) as end_date
    from {{ ref('stg_app__programs') }} as programs
    inner join {{ ref('int_student_activity') }} as activity
        using (student_id)
    where programs.start_date <= activity.adherence_window_end
),

program_weeks as (
    select
        *,
        cast(unnest(generate_series(
            date_trunc('week', start_date),
            date_trunc('week', end_date),
            interval 7 day
        )) as date) as week_start
    from programs
),

planned as (
    select
        student_id,
        week_start,
        sum(
            sessions_per_week
            * (datediff('day', greatest(start_date, week_start), least(end_date, week_start + 6)) + 1)
            / 7.0
        ) as planned_sessions
    from program_weeks
    group by student_id, week_start
),

performed as (
    select
        student_id,
        cast(date_trunc('week', session_date) as date) as week_start,
        count(*) as sessions_done,
        count(*) filter (where is_completed) as sessions_completed
    from {{ ref('stg_app__sessions') }}
    group by student_id, cast(date_trunc('week', session_date) as date)
)

select
    planned.student_id,
    planned.week_start,
    round(planned.planned_sessions, 2) as planned_sessions,
    coalesce(performed.sessions_done, 0) as sessions_done,
    coalesce(performed.sessions_completed, 0) as sessions_completed
from planned
left join performed using (student_id, week_start)
