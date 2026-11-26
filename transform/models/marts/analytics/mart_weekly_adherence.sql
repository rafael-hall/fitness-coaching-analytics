-- Weekly adherence per student: sessions done / sessions planned, capped at 1
-- (an extra workout does not make up for a missed week elsewhere).

select
    weeks.student_id,
    weeks.week_start,
    datediff('week', date_trunc('week', activity.first_program_start), weeks.week_start)
        as weeks_since_start,
    weeks.planned_sessions,
    weeks.sessions_done,
    weeks.sessions_completed,
    case
        when weeks.planned_sessions > 0
            then round(least(1.0, weeks.sessions_done / weeks.planned_sessions), 4)
    end as adherence_rate,
    students.experience_level_at_signup,
    students.acquisition_channel,
    students.is_churned
from {{ ref('int_student_weeks') }} as weeks
inner join {{ ref('int_student_activity') }} as activity using (student_id)
inner join {{ ref('dim_students') }} as students using (student_id)
