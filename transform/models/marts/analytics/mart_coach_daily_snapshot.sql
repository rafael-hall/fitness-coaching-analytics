-- The coach's home screen, rebuilt for every day of the data: the numbers
-- the coach sees when opening the app that morning. One row per day, so the
-- KPIs can be plotted over time as the business grows.
--   active_students            students with valid access that day
--   waiting_for_coach          sent the intake form, still without a program
--   programs_ending_next_7d    programs in progress that end within 7 days
--   workouts_week_to_date      workouts finished since Monday
--   new_signups_last_7d / intake_updates_last_7d   recent activity

with days as (
    select cast(unnest(generate_series(
        (select min(signup_date) from {{ ref('stg_app__students') }}),
        (select max(session_date) from {{ ref('stg_app__sessions') }}),
        interval 1 day
    )) as date) as day
),

active as (
    select days.day, count(distinct access.student_id) as active_students
    from days
    inner join {{ ref('stg_app__coaching_access') }} as access
        on days.day >= access.starts_on
        and (access.valid_until is null or days.day <= access.valid_until)
    group by days.day
),

waiting as (
    select days.day, count(*) as waiting_for_coach
    from days
    inner join {{ ref('dim_students') }} as students
        on cast(students.first_intake_at as date) <= days.day
        and (
            students.first_program_assigned_at is null
            or cast(students.first_program_assigned_at as date) > days.day
        )
    group by days.day
),

ending as (
    select days.day, count(*) as programs_ending_next_7d
    from days
    inner join {{ ref('stg_app__programs') }} as programs
        on days.day between programs.start_date and programs.end_date
        and programs.end_date <= days.day + 7
    group by days.day
),

workouts as (
    select days.day, count(*) as workouts_week_to_date
    from days
    inner join {{ ref('fct_sessions') }} as sessions
        on sessions.is_completed
        and sessions.session_date between cast(date_trunc('week', days.day) as date) and days.day
    group by days.day
),

signups as (
    select days.day, count(*) as new_signups_last_7d
    from days
    inner join {{ ref('stg_app__students') }} as students
        on students.signup_date between days.day - 6 and days.day
    group by days.day
),

intakes as (
    select days.day, count(*) as intake_submissions_last_7d
    from days
    inner join {{ ref('stg_app__intake_submissions') }} as intake
        on cast(intake.submitted_at as date) between days.day - 6 and days.day
    group by days.day
)

select
    days.day,
    coalesce(active.active_students, 0) as active_students,
    coalesce(waiting.waiting_for_coach, 0) as waiting_for_coach,
    coalesce(ending.programs_ending_next_7d, 0) as programs_ending_next_7d,
    coalesce(workouts.workouts_week_to_date, 0) as workouts_week_to_date,
    coalesce(signups.new_signups_last_7d, 0) as new_signups_last_7d,
    coalesce(intakes.intake_submissions_last_7d, 0) as intake_submissions_last_7d
from days
left join active using (day)
left join waiting using (day)
left join ending using (day)
left join workouts using (day)
left join signups using (day)
left join intakes using (day)
