select
    sets.set_log_id,
    sets.session_id,
    sets.student_id,
    sets.exercise_id,
    sets.prescribed_exercise_id,
    sets.is_substituted,
    sets.workout_exercise_id,
    sets.session_date,
    sets.set_number,
    sets.reps,
    sets.load_kg,
    sets.load_check,
    sets.reps * sets.load_kg as volume_kg,
    {{ estimated_one_rep_max('sets.load_kg', 'sets.reps') }} as estimated_1rm_kg,
    sets.reps >= prescriptions.rep_min as reached_rep_min,
    sets.reps >= prescriptions.rep_max as reached_rep_max
from {{ ref('int_set_logs__load_checked') }} as sets
inner join {{ ref('stg_app__workout_exercises') }} as prescriptions using (workout_exercise_id)
