-- Detects and repairs load problems.
--   * zero_load: the load field was left at 0 on a loaded exercise. Logging is
--     optional, so it is treated as "not informed" (null), not as 0 kg.
--   * decimal_shift: a load far above the student's usual load for the same
--     exercise is an input error, almost always a missed decimal point (42.5
--     typed as 425). If dividing by 10 brings it back into range, it is fixed.
--   * excluded: an outlier that cannot be explained that way.
-- The exercise is the one actually performed: the listed alternative when the
-- student swapped it, otherwise the prescribed one.
{% set ratio = var('load_outlier_ratio') %}

with sets as (
    select
        set_logs.*,
        sessions.student_id,
        sessions.session_date,
        prescriptions.exercise_id as prescribed_exercise_id,
        coalesce(set_logs.performed_exercise_id, prescriptions.exercise_id) as exercise_id,
        set_logs.performed_exercise_id is not null as is_substituted
    from {{ ref('stg_app__set_logs') }} as set_logs
    inner join {{ ref('stg_app__sessions') }} as sessions
        using (session_id)
    inner join {{ ref('stg_app__workout_exercises') }} as prescriptions
        using (workout_exercise_id)
),

with_reference as (
    select
        *,
        median(nullif(load_kg, 0)) over (partition by student_id, exercise_id) as reference_load_kg
    from sets
),

classified as (
    select
        *,
        case
            when load_kg is null then 'no_load'
            when load_kg = 0 then 'zero_load'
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
    prescribed_exercise_id,
    exercise_id,
    is_substituted,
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
