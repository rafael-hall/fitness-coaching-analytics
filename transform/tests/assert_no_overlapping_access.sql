-- A renewal starts after the previous access period ends.
select a.student_id, a.access_id, b.access_id as overlapping_access_id
from {{ ref('stg_app__coaching_access') }} as a
inner join {{ ref('stg_app__coaching_access') }} as b
    on a.student_id = b.student_id
    and a.access_id < b.access_id
    and a.starts_on <= b.expires_on
    and b.starts_on <= a.expires_on
