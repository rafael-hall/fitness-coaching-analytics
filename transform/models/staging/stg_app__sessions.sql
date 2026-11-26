select
    cast(session_id as integer)        as session_id,
    cast(student_id as integer)        as student_id,
    cast(workout_id as integer)        as workout_id,
    cast(started_at as timestamp)      as started_at,
    cast(finished_at as timestamp)     as finished_at,
    cast(cast(started_at as timestamp) as date) as session_date,
    finished_at is not null            as is_completed
from {{ source('app', 'sessions') }}
