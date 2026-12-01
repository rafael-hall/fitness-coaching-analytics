with early_window as (
    -- the first 28 days of the first program
    select student_id, first_program_start, first_program_start + 27 as window_end
    from {{ ref('int_student_activity') }}
    where first_program_start + 28 <= observation_end
),

early_planned as (
    select days.student_id, sum(days.planned_sessions) as planned
    from {{ ref('int_student_days') }} as days
    inner join early_window using (student_id)
    where days.day between early_window.first_program_start and early_window.window_end
    group by days.student_id
),

early_done as (
    select sessions.student_id, count(*) as done
    from {{ ref('stg_app__sessions') }} as sessions
    inner join {{ ref('stg_app__workouts') }} as workouts using (workout_id)
    inner join early_window using (student_id)
    where not workouts.is_extra
      and sessions.session_date between early_window.first_program_start and early_window.window_end
    group by sessions.student_id
),

early_adherence as (
    -- Adherence in the first 28 days of the first program: an early signal of
    -- churn risk. Always measured over the full 28 days, also for students
    -- who quit inside them, and left null when those days are not over yet.
    select
        early_window.student_id,
        least(1.0, coalesce(early_done.done, 0) / nullif(early_planned.planned, 0))
            as early_adherence_rate
    from early_window
    left join early_planned using (student_id)
    left join early_done using (student_id)
)

select
    students.student_id,
    students.signup_date,
    cast(date_trunc('month', students.signup_date) as date) as cohort_month,
    year(students.signup_date) - students.birth_year as age_at_signup,
    students.sex,
    students.experience_level_at_signup,
    students.training_location,
    students.goal,
    students.acquisition_channel,
    students.has_injury_history,
    activity.first_intake_at,
    activity.intake_submissions,
    activity.first_access_granted_at,
    activity.access_periods,
    activity.first_program_assigned_at,
    activity.first_program_start,
    activity.first_session_at,
    activity.first_session_date,
    activity.last_session_date,
    activity.total_sessions,
    -- hours the student waited for the coach after doing their part
    -- (intake sent and access granted) until the first program
    round(
        datediff(
            'minute',
            greatest(activity.first_intake_at, activity.first_access_granted_at),
            activity.first_program_assigned_at
        ) / 60.0,
        1
    ) as hours_waiting_for_first_program,
    activity.lifecycle_status,
    activity.is_churned,
    activity.churn_date,
    datediff(
        'day',
        activity.first_program_start,
        coalesce(activity.churn_date, activity.observation_end)
    ) as tenure_days,
    round(early_adherence.early_adherence_rate, 4) as early_adherence_rate
from {{ ref('stg_app__students') }} as students
left join {{ ref('int_student_activity') }} as activity using (student_id)
left join early_adherence using (student_id)
