-- Strength progression per student and exercise, one row per week trained.
-- The best estimated 1RM of the week is compared with the first week, which
-- makes students with different starting strength comparable.

with weekly as (
    select
        student_id,
        exercise_id,
        cast(date_trunc('week', session_date) as date) as week_start,
        count(*) as sets,
        max(load_kg) as top_load_kg,
        max(estimated_1rm_kg) as best_estimated_1rm_kg
    from {{ ref('fct_set_logs') }}
    where load_kg is not null  -- unloaded exercises and excluded typos
    group by student_id, exercise_id, cast(date_trunc('week', session_date) as date)
),

with_baseline as (
    select
        *,
        row_number() over w as exposure_week,
        first_value(best_estimated_1rm_kg ignore nulls) over w as baseline_1rm_kg,
        max(best_estimated_1rm_kg) over (w rows between unbounded preceding and current row)
            as running_best_1rm_kg
    from weekly
    window w as (partition by student_id, exercise_id order by week_start)
)

select
    with_baseline.student_id,
    with_baseline.exercise_id,
    exercises.exercise_name,
    exercises.muscle_group,
    with_baseline.week_start,
    with_baseline.exposure_week,
    with_baseline.sets,
    with_baseline.top_load_kg,
    with_baseline.best_estimated_1rm_kg,
    with_baseline.baseline_1rm_kg,
    with_baseline.running_best_1rm_kg,
    round(with_baseline.best_estimated_1rm_kg / with_baseline.baseline_1rm_kg - 1, 4)
        as pct_change_from_baseline
from with_baseline
inner join {{ ref('dim_exercises') }} as exercises using (exercise_id)
