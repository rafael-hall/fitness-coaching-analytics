-- Coach workload and response time per month: how many feedbacks needed
-- attention, how fast they were answered (pain first), and how many active
-- students the coach served that month. Feedback still unanswered at the end
-- of the data is counted as pending, not dropped.

with active_students as (
    select month_start, count(distinct student_id) as active_students
    from {{ ref('fct_sessions') }}
    group by month_start
)

select
    feedback.month_start,
    active_students.active_students,
    count(*) as feedbacks,
    count(*) filter (where feedback.needs_attention) as needing_attention,
    count(*) filter (where feedback.needs_attention and feedback.replied_at is not null)
        as replied,
    count(*) filter (where feedback.handling_status = 'pending') as pending,
    round(median(feedback.hours_to_reply) filter (where feedback.had_pain), 1)
        as median_hours_to_reply_pain,
    round(median(feedback.hours_to_reply) filter (where not feedback.had_pain), 1)
        as median_hours_to_reply_other,
    round(quantile_cont(feedback.hours_to_reply, 0.9), 1) as p90_hours_to_reply
from {{ ref('fct_feedback') }} as feedback
left join active_students using (month_start)
group by all
