-- Student x week planned and performed sessions. Extra workouts sit outside
-- the plan, so they count neither as planned nor as done.

with planned as (
    select student_id, week_start, sum(planned_sessions) as planned_sessions
    from {{ ref('int_student_days') }}
    where in_adherence_window
    group by student_id, week_start
),

performed as (
    select
        sessions.student_id,
        cast(date_trunc('week', sessions.session_date) as date) as week_start,
        count(*) as sessions_done,
        count(*) filter (where sessions.is_completed) as sessions_completed
    from {{ ref('stg_app__sessions') }} as sessions
    inner join {{ ref('stg_app__workouts') }} as workouts using (workout_id)
    where not workouts.is_extra
    group by all
)

select
    planned.student_id,
    planned.week_start,
    round(planned.planned_sessions, 2) as planned_sessions,
    coalesce(performed.sessions_done, 0) as sessions_done,
    coalesce(performed.sessions_completed, 0) as sessions_completed
from planned
left join performed using (student_id, week_start)
