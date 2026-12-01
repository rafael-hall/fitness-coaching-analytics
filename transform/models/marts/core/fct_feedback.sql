-- One row per end-of-session feedback, with the coach's handling.
-- Feedback "needs attention" when it reports pain or carries a comment: the
-- coach reads and answers those; the rest is closed in a weekly batch.

with feedback as (
    select
        feedback.*,
        sessions.student_id,
        feedback.had_pain or feedback.comment is not null as needs_attention
    from {{ ref('stg_app__session_feedback') }} as feedback
    inner join {{ ref('stg_app__sessions') }} as sessions using (session_id)
)

select
    session_id,
    student_id,
    submitted_at,
    cast(date_trunc('month', submitted_at) as date) as month_start,
    rpe,
    had_pain,
    pain_area,
    pain_intensity,
    comment is not null as has_comment,
    needs_attention,
    comment_read_at,
    replied_at,
    resolved_at,
    round(datediff('minute', submitted_at, comment_read_at) / 60.0, 2) as hours_to_read,
    round(datediff('minute', submitted_at, replied_at) / 60.0, 2) as hours_to_reply,
    round(datediff('minute', submitted_at, resolved_at) / 60.0, 2) as hours_to_resolve,
    case
        when resolved_at is null then 'pending'
        when replied_at is not null then 'replied'
        else 'resolved_without_reply'
    end as handling_status
from feedback
