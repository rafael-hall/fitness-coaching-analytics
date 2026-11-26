-- Every session must happen while its program is valid.
select sessions.session_id, sessions.session_date, programs.start_date, programs.end_date
from {{ ref('fct_sessions') }} as sessions
inner join {{ ref('stg_app__programs') }} as programs using (program_id)
where sessions.session_date not between programs.start_date and programs.end_date
