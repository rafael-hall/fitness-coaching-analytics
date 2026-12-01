-- Student x day calendar of planned sessions.
--   * rotation programs (A -> B -> C): sessions_per_week / 7 per day, so a
--     program that starts mid-week is prorated;
--   * fixed-day programs: 1 on the weekdays of its planned workouts, 0 on
--     the others (extra workouts are never planned);
--   * only days with valid access count: a gap between two access periods
--     is not a missed workout.
-- The calendar runs to the end of the data even for students who quit, so
-- "planned" is never cut short; in_adherence_window marks the days that
-- weekly adherence uses (up to the last workout of a churned student).

with programs as (
    select
        programs.student_id,
        programs.program_id,
        programs.schedule_type,
        programs.sessions_per_week,
        programs.start_date,
        least(programs.end_date, activity.observation_end) as end_date,
        activity.adherence_window_end
    from {{ ref('stg_app__programs') }} as programs
    inner join {{ ref('int_student_activity') }} as activity using (student_id)
    where programs.start_date <= activity.observation_end
),

fixed_weekdays as (
    select distinct program_id, unnest(fixed_weekdays) as iso_weekday
    from {{ ref('stg_app__workouts') }}
    where not is_extra and fixed_weekdays is not null
),

days as (
    select
        *,
        cast(unnest(generate_series(start_date, end_date, interval 1 day)) as date) as day
    from programs
),

with_access as (
    select days.*
    from days
    semi join {{ ref('stg_app__coaching_access') }} as access
        on access.student_id = days.student_id
        and days.day >= access.starts_on
        and (access.valid_until is null or days.day <= access.valid_until)
)

select
    with_access.student_id,
    with_access.day,
    cast(date_trunc('week', with_access.day) as date) as week_start,
    with_access.program_id,
    with_access.schedule_type,
    coalesce(with_access.day <= with_access.adherence_window_end, false) as in_adherence_window,
    case
        when with_access.schedule_type = 'sequence' then with_access.sessions_per_week / 7.0
        when fixed_weekdays.iso_weekday is not null then 1.0
        else 0.0
    end as planned_sessions
from with_access
left join fixed_weekdays
    on fixed_weekdays.program_id = with_access.program_id
    and fixed_weekdays.iso_weekday = isodow(with_access.day)
