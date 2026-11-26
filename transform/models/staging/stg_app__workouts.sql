select
    cast(workout_id as integer)  as workout_id,
    cast(program_id as integer)  as program_id,
    label                        as workout_label,
    name                         as workout_name,
    cast(position as integer)    as workout_position
from {{ source('app', 'workouts') }}
