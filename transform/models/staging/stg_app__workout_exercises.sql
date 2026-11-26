select
    cast(workout_exercise_id as integer)  as workout_exercise_id,
    cast(workout_id as integer)           as workout_id,
    cast(exercise_id as integer)          as exercise_id,
    cast(position as integer)             as exercise_position,
    cast(prescribed_sets as integer)      as prescribed_sets,
    cast(rep_min as integer)              as rep_min,
    cast(rep_max as integer)              as rep_max,
    cast(rest_seconds as integer)         as rest_seconds,
    group_type,
    cast(group_key as integer)            as group_key
from {{ source('app', 'workout_exercises') }}
