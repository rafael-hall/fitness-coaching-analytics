-- Business rule: a student only trains while the coaching access is valid
-- (or kept open by the coach after it expired).
select sessions.session_id, sessions.student_id, sessions.session_date
from {{ ref('stg_app__sessions') }} as sessions
anti join {{ ref('stg_app__coaching_access') }} as access
    on access.student_id = sessions.student_id
    and sessions.session_date >= access.starts_on
    and (access.valid_until is null or sessions.session_date <= access.valid_until)
