-- In a fixed-day program, each workout is done on one of its weekdays.
select sessions.session_id, sessions.session_date, workouts.fixed_weekdays
from {{ ref('stg_app__sessions') }} as sessions
inner join {{ ref('stg_app__workouts') }} as workouts using (workout_id)
where workouts.fixed_weekdays is not null
  and not list_contains(workouts.fixed_weekdays, isodow(sessions.session_date))
