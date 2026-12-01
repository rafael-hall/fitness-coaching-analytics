-- A student can only swap a prescribed exercise for one of its listed alternatives.
select sets.set_log_id, sets.workout_exercise_id, sets.performed_exercise_id
from {{ ref('stg_app__set_logs') }} as sets
left join {{ ref('stg_app__workout_exercise_alternatives') }} as alternatives
    on alternatives.workout_exercise_id = sets.workout_exercise_id
    and alternatives.alternative_exercise_id = sets.performed_exercise_id
where sets.performed_exercise_id is not null
  and alternatives.workout_exercise_id is null
