-- A student cannot train before signing up.
select sessions.session_id, sessions.session_date, students.signup_date
from {{ ref('fct_sessions') }} as sessions
inner join {{ ref('dim_students') }} as students using (student_id)
where sessions.session_date < students.signup_date
