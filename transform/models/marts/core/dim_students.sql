with first_programs as (
    select student_id, sessions_per_week
    from {{ ref('stg_app__programs') }}
    qualify row_number() over (partition by student_id order by start_date) = 1
),

early_sessions as (
    select sessions.student_id, count(*) as sessions_first_28_days
    from {{ ref('stg_app__sessions') }} as sessions
    inner join {{ ref('int_student_activity') }} as activity using (student_id)
    where sessions.session_date < activity.first_program_start + 28
    group by sessions.student_id
),

early_adherence as (
    -- Adherence in the first 28 days of the first program (programs last at
    -- least 4 weeks): an early signal of churn risk. Always measured over the
    -- full 28 days, also for students who quit inside them, and left null
    -- when those 28 days are not over yet.
    select
        activity.student_id,
        least(
            1.0,
            coalesce(early_sessions.sessions_first_28_days, 0) / (first_programs.sessions_per_week * 4)
        ) as early_adherence_rate
    from {{ ref('int_student_activity') }} as activity
    inner join first_programs using (student_id)
    left join early_sessions using (student_id)
    where activity.first_program_start + 28 <= activity.observation_end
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
    activity.first_program_start,
    activity.first_session_date,
    activity.last_session_date,
    activity.total_sessions,
    activity.is_churned,
    activity.churn_date,
    datediff('day', activity.first_program_start, coalesce(activity.churn_date, activity.observation_end))
        as tenure_days,
    round(early_adherence.early_adherence_rate, 4) as early_adherence_rate
from {{ ref('stg_app__students') }} as students
left join {{ ref('int_student_activity') }} as activity using (student_id)
left join early_adherence using (student_id)
