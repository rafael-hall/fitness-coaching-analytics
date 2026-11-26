select
    cast(session_id as integer)      as session_id,
    cast(rpe as integer)             as rpe,
    cast(had_pain as boolean)        as had_pain,
    pain_area,
    cast(pain_intensity as integer)  as pain_intensity,
    cast(submitted_at as timestamp)  as submitted_at
from {{ source('app', 'session_feedback') }}
