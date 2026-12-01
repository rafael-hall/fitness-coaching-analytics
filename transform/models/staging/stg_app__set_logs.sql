-- The app works offline and retries syncs, so the same set can arrive more
-- than once, each copy with a new set_log_id. A set is identified by
-- (session, prescribed exercise, set number); the first copy received wins.
{{ config(materialized='table') }}

with typed as (
    select
        cast(set_log_id as integer)           as set_log_id,
        cast(session_id as integer)           as session_id,
        cast(workout_exercise_id as integer)  as workout_exercise_id,
        cast(performed_exercise_id as integer) as performed_exercise_id,
        cast(set_number as integer)           as set_number,
        cast(load_kg as decimal(8, 2))        as load_kg,
        cast(reps as integer)                 as reps,
        cast(logged_at as timestamp)          as logged_at,
        cast(received_at as timestamp)        as received_at
    from {{ source('app', 'set_logs') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by session_id, workout_exercise_id, set_number
            order by received_at, set_log_id
        ) as copy_number
    from typed
)

select * exclude (copy_number)
from ranked
where copy_number = 1
