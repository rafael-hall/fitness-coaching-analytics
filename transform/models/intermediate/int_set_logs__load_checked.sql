-- Detects and repairs load typos. A load far above the student's usual load
-- for the same exercise is an input error, almost always a missed decimal
-- point (42.5 typed as 425). If dividing by 10 brings it back into the normal
-- range, it is corrected; otherwise the load is excluded from analysis.
{% set ratio = var('load_outlier_ratio') %}

with sets as (
    select
        set_logs.*,
        sessions.student_id,
        sessions.session_date,
        prescriptions.exercise_id
    from {{ ref('stg_app__set_logs') }} as set_logs
    inner join {{ ref('stg_app__sessions') }} as sessions
        using (session_id)
    inner join {{ ref('stg_app__workout_exercises') }} as prescriptions
        using (workout_exercise_id)
),

with_reference as (
    select
        *,
        median(load_kg) over (partition by student_id, exercise_id) as reference_load_kg
    from sets
),

classified as (
    select
        *,
        case
            when load_kg is null then 'no_load'
            when load_kg <= {{ ratio }} * reference_load_kg then 'ok'
            when load_kg / 10 between reference_load_kg / {{ ratio }}
                                  and reference_load_kg * {{ ratio }} then 'decimal_shift'
            else 'excluded'
        end as load_check
    from with_reference
)

select
    set_log_id,
    session_id,
    workout_exercise_id,
    exercise_id,
    student_id,
    session_date,
    set_number,
    reps,
    load_kg as load_kg_raw,
    case load_check
        when 'ok' then load_kg
        when 'decimal_shift' then load_kg / 10
    end as load_kg,
    load_check,
    reference_load_kg,
    logged_at,
    received_at
from classified
