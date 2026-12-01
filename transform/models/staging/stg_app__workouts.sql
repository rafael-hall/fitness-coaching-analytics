select
    cast(workout_id as integer)  as workout_id,
    cast(program_id as integer)  as program_id,
    label                        as workout_label,
    name                         as workout_name,
    cast(position as integer)    as workout_position,
    cast(is_extra as boolean)    as is_extra,
    -- fixed days as a list of ISO weekdays (1 = Monday); null = rotation
    list_transform(string_split(weekdays, ','), d -> cast(d as integer)) as fixed_weekdays
from {{ source('app', 'workouts') }}
