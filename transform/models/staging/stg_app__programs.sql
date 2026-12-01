select
    cast(program_id as integer)         as program_id,
    cast(student_id as integer)         as student_id,
    split,
    goal,
    schedule_type,
    cast(sessions_per_week as integer)  as sessions_per_week,
    cast(assigned_at as timestamp)      as assigned_at,
    cast(start_date as date)            as start_date,
    cast(end_date as date)              as end_date,
    status
from {{ source('app', 'programs') }}
