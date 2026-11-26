-- Activity window and churn status of each student.
--
-- The export has no billing data, so churn is behavioural: a student who has
-- not trained for `churn_inactivity_days` days is churned, dated from the last
-- workout. Students whose last workout is too recent to tell are "censored"
-- (still active as far as we know).
{% set inactivity_days = var('churn_inactivity_days') %}

with sessions as (
    select
        student_id,
        min(session_date) as first_session_date,
        max(session_date) as last_session_date,
        count(*) as total_sessions
    from {{ ref('stg_app__sessions') }}
    group by student_id
),

programs as (
    select
        student_id,
        min(start_date) as first_program_start
    from {{ ref('stg_app__programs') }}
    group by student_id
),

observation as (
    select max(session_date) as observation_end
    from {{ ref('stg_app__sessions') }}
),

joined as (
    select
        students.student_id,
        programs.first_program_start,
        sessions.first_session_date,
        sessions.last_session_date,
        coalesce(sessions.total_sessions, 0) as total_sessions,
        observation.observation_end,
        coalesce(sessions.last_session_date, programs.first_program_start) as last_activity_date
    from {{ ref('stg_app__students') }} as students
    left join sessions using (student_id)
    left join programs using (student_id)
    cross join observation
)

select
    student_id,
    first_program_start,
    first_session_date,
    last_session_date,
    total_sessions,
    observation_end,
    coalesce(last_activity_date + {{ inactivity_days }} <= observation_end, false) as is_churned,
    case
        when last_activity_date + {{ inactivity_days }} <= observation_end
            then last_activity_date
    end as churn_date,
    -- weeks after the last workout of a churned student measure churn, not
    -- adherence, so the adherence window stops at the last workout
    case
        when last_activity_date + {{ inactivity_days }} <= observation_end
            then last_session_date
        else observation_end
    end as adherence_window_end
from joined
