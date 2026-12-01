select
    cast(submission_id as integer)  as submission_id,
    cast(student_id as integer)     as student_id,
    cast(submitted_at as timestamp) as submitted_at
from {{ source('app', 'intake_submissions') }}
