select
    exercise_id,
    exercise_name,
    muscle_group,
    equipment,
    category,
    is_compound,
    is_unloaded,
    stress_area
from {{ ref('stg_app__exercises') }}
