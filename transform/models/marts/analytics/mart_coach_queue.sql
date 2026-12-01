-- Who is waiting for the coach at the end of the data, and since when.
-- The fair order is "longest wait first":
--   waiting for access    since the intake form (no access granted yet)
--   waiting for program   since access was granted (or the intake, if later)
--   needs a new program   since the last program ended, while access is valid

with students as (
    select * from {{ ref('dim_students') }}
),

observation as (
    select max(session_date) as observation_end from {{ ref('stg_app__sessions') }}
),

valid_access as (
    select distinct access.student_id
    from {{ ref('stg_app__coaching_access') }} as access
    cross join observation
    where observation.observation_end >= access.starts_on
      and (access.valid_until is null or observation.observation_end <= access.valid_until)
),

last_program as (
    select student_id, max(end_date) as last_program_end
    from {{ ref('stg_app__programs') }}
    group by student_id
),

queue as (
    select student_id, 'access' as waiting_for, first_intake_at as waiting_since
    from students
    where first_intake_at is not null and first_access_granted_at is null
    union all
    select student_id, 'first_program',
           greatest(first_intake_at, first_access_granted_at)
    from students
    where first_access_granted_at is not null and first_program_assigned_at is null
    union all
    select last_program.student_id, 'new_program',
           cast(last_program.last_program_end + 1 as timestamp)
    from last_program
    inner join valid_access using (student_id)
    cross join observation
    where last_program.last_program_end < observation.observation_end
)

select
    queue.student_id,
    queue.waiting_for,
    queue.waiting_since,
    datediff('day', queue.waiting_since, observation.observation_end) as days_waiting,
    row_number() over (order by queue.waiting_since, queue.student_id) as queue_position
from queue
cross join observation
