select
    cast(student_id as integer)      as student_id,
    cast(signup_date as date)        as signup_date,
    cast(birth_year as integer)      as birth_year,
    sex,
    experience_level                 as experience_level_at_signup,
    training_location,
    goal,
    acquisition_channel,
    cast(injury_history as boolean)  as has_injury_history
from {{ source('app', 'students') }}
