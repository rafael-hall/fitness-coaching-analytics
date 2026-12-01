-- Onboarding funnel: signup -> intake form -> access granted -> first
-- program -> first workout, overall and by acquisition channel. Only students
-- who signed up at least 30 days before the end of the data are included,
-- so recent signups don't look like drop-offs.

with students as (
    select students.*
    from {{ ref('dim_students') }} as students
    cross join (select max(session_date) as observation_end from {{ ref('stg_app__sessions') }})
    where students.signup_date <= observation_end - 30
),

stages as (
    select student_id, acquisition_channel, 1 as stage_order, 'signed_up' as stage,
           cast(signup_date as timestamp) as reached_at, null::timestamp as previous_at
    from students
    union all
    select student_id, acquisition_channel, 2, 'intake_submitted',
           first_intake_at, cast(signup_date as timestamp)
    from students
    union all
    select student_id, acquisition_channel, 3, 'access_granted',
           first_access_granted_at, first_intake_at
    from students
    union all
    select student_id, acquisition_channel, 4, 'program_assigned',
           first_program_assigned_at, greatest(first_intake_at, first_access_granted_at)
    from students
    union all
    select student_id, acquisition_channel, 5, 'first_workout',
           first_session_at, first_program_assigned_at
    from students
),

aggregated as (
    select
        coalesce(acquisition_channel, 'all') as acquisition_channel,
        stage_order,
        stage,
        count(reached_at) as students,
        median(datediff('minute', previous_at, reached_at) / 1440.0) as median_days_from_previous
    from stages
    group by grouping sets ((acquisition_channel, stage_order, stage), (stage_order, stage))
)

select
    acquisition_channel,
    stage_order,
    stage,
    students,
    round(students / first_value(students) over w, 4) as share_of_signups,
    round(students / lag(students) over w, 4) as conversion_from_previous,
    round(median_days_from_previous, 2) as median_days_from_previous
from aggregated
window w as (partition by acquisition_channel order by stage_order)
