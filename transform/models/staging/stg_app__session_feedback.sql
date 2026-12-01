select
    cast(session_id as integer)        as session_id,
    cast(rpe as integer)               as rpe,
    cast(had_pain as boolean)          as had_pain,
    pain_area,
    cast(pain_intensity as integer)    as pain_intensity,
    comment,
    cast(submitted_at as timestamp)    as submitted_at,
    cast(comment_read_at as timestamp) as comment_read_at,
    coach_reply,
    cast(replied_at as timestamp)      as replied_at,
    cast(resolved_at as timestamp)     as resolved_at
from {{ source('app', 'session_feedback') }}
