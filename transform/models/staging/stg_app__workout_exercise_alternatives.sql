select
    cast(workout_exercise_id as integer)  as workout_exercise_id,
    cast(exercise_id as integer)          as alternative_exercise_id,
    cast(position as integer)             as alternative_position
from {{ source('app', 'workout_exercise_alternatives') }}
