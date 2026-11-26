select
    cast(exercise_id as integer)    as exercise_id,
    name                            as exercise_name,
    muscle_group,
    equipment,
    category,
    cast(is_compound as boolean)    as is_compound,
    stress_area,
    equipment in ('bodyweight', 'band') as is_unloaded
from {{ source('app', 'exercises') }}
