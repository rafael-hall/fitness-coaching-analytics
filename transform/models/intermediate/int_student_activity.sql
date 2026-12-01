-- Onboarding milestones, activity window and churn of each student.
--
-- Churn is behavioural: a student with no workout for `churn_inactivity_days`
-- days is churned, dated from the last workout. Access data then says why:
--   stopped_training     still had access for that whole time, just stopped
--   access_not_renewed   the access period ended and was not renewed
--   access_revoked       the coach ended the access early
--   never_started        got a program but never trained
-- Students whose last workout is too recent to tell are "censored" (active).
{% set inactivity_days = var('churn_inactivity_days') %}

with sessions as (
    select
        student_id,
        min(started_at) as first_session_at,
        min(session_date) as first_session_date,
        max(session_date) as last_session_date,
        count(*) as total_sessions
    from {{ ref('stg_app__sessions') }}
    group by student_id
),

intake as (
    select student_id, min(submitted_at) as first_intake_at, count(*) as intake_submissions
    from {{ ref('stg_app__intake_submissions') }}
    group by student_id
),

access as (
    select
        student_id,
        min(granted_at) as first_access_granted_at,
        count(*) as access_periods,
        arg_max(status, starts_on) as last_access_status,
        arg_max(valid_until, starts_on) as last_access_valid_until,
        bool_or(valid_until is null) as has_open_access
    from {{ ref('stg_app__coaching_access') }}
    group by student_id
),

programs as (
    select
        student_id,
        min(assigned_at) as first_program_assigned_at,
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
        intake.first_intake_at,
        coalesce(intake.intake_submissions, 0) as intake_submissions,
        access.first_access_granted_at,
        coalesce(access.access_periods, 0) as access_periods,
        access.last_access_status,
        case when not access.has_open_access then access.last_access_valid_until end
            as access_valid_until,
        programs.first_program_assigned_at,
        programs.first_program_start,
        sessions.first_session_at,
        sessions.first_session_date,
        sessions.last_session_date,
        coalesce(sessions.total_sessions, 0) as total_sessions,
        observation.observation_end,
        coalesce(sessions.last_session_date, programs.first_program_start) as last_activity_date
    from {{ ref('stg_app__students') }} as students
    left join intake using (student_id)
    left join access using (student_id)
    left join programs using (student_id)
    left join sessions using (student_id)
    cross join observation
),

flagged as (
    select
        *,
        coalesce(last_activity_date + {{ inactivity_days }} <= observation_end, false) as is_churned
    from joined
)

select
    student_id,
    first_intake_at,
    intake_submissions,
    first_access_granted_at,
    access_periods,
    first_program_assigned_at,
    first_program_start,
    first_session_at,
    first_session_date,
    last_session_date,
    total_sessions,
    observation_end,
    is_churned,
    case when is_churned then last_activity_date end as churn_date,
    case
        when first_program_start is null then 'not_onboarded'
        when not is_churned then 'active'
        when total_sessions = 0 then 'never_started'
        when last_access_status = 'revoked' then 'access_revoked'
        when coalesce(access_valid_until, observation_end)
             >= last_activity_date + {{ inactivity_days }} then 'stopped_training'
        else 'access_not_renewed'
    end as lifecycle_status,
    -- weeks after the last workout of a churned student measure churn, not
    -- adherence, so the adherence window stops at the last workout
    case when is_churned then last_session_date else observation_end end as adherence_window_end
from flagged
