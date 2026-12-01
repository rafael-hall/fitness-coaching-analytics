-- The first program comes after the intake form and after access is granted.
select student_id, first_intake_at, first_access_granted_at, first_program_assigned_at
from {{ ref('dim_students') }}
where first_program_assigned_at < first_intake_at
   or first_program_assigned_at < first_access_granted_at
   or first_access_granted_at < first_intake_at
