-- Business rule: a student has one program at a time.
select a.student_id, a.program_id, b.program_id as overlapping_program_id
from {{ ref('stg_app__programs') }} as a
inner join {{ ref('stg_app__programs') }} as b
    on a.student_id = b.student_id
    and a.program_id < b.program_id
    and a.start_date <= b.end_date
    and b.start_date <= a.end_date
