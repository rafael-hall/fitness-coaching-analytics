-- Monthly retention by signup cohort: share of the cohort that trained at
-- least once in month N after signup (month 0 = signup month). Only months
-- already observed are included, so recent cohorts have shorter rows.

with students as (
    select student_id, cohort_month
    from {{ ref('dim_students') }}
),

cohorts as (
    select cohort_month, count(*) as cohort_size
    from students
    group by cohort_month
),

last_month as (
    select max(month_start) as last_observed_month
    from {{ ref('fct_sessions') }}
),

grid as (
    select
        cohorts.cohort_month,
        cohorts.cohort_size,
        unnest(generate_series(
            0, datediff('month', cohorts.cohort_month, last_month.last_observed_month)
        )) as month_number
    from cohorts
    cross join last_month
),

active as (
    select
        students.cohort_month,
        datediff('month', students.cohort_month, sessions.month_start) as month_number,
        count(distinct sessions.student_id) as active_students
    from {{ ref('fct_sessions') }} as sessions
    inner join students using (student_id)
    group by all
)

select
    grid.cohort_month,
    grid.month_number,
    grid.cohort_size,
    coalesce(active.active_students, 0) as active_students,
    round(coalesce(active.active_students, 0) / grid.cohort_size, 4) as retention_rate
from grid
left join active using (cohort_month, month_number)
