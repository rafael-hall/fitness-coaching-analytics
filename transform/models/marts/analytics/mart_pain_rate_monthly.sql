-- Monthly reported pain rate. Feedback is optional, so the rate uses only
-- sessions with feedback as the denominator, and the feedback rate is shown
-- next to it: a falling feedback rate makes the pain rate less reliable.

select
    month_start,
    count(*) as sessions,
    count(*) filter (where has_feedback) as sessions_with_feedback,
    round(count(*) filter (where has_feedback) / count(*), 4) as feedback_rate,
    count(*) filter (where had_pain) as pain_reports,
    round(count(*) filter (where had_pain) / nullif(count(*) filter (where has_feedback), 0), 4)
        as pain_rate,
    count(*) filter (where pain_area = 'knee') as pain_knee,
    count(*) filter (where pain_area = 'lower_back') as pain_lower_back,
    count(*) filter (where pain_area = 'shoulder') as pain_shoulder,
    count(*) filter (where pain_area = 'other') as pain_other,
    count(*) filter (where had_pain and pain_area is null) as pain_area_not_informed,
    round(avg(pain_intensity), 2) as avg_pain_intensity
from {{ ref('fct_sessions') }}
group by month_start
