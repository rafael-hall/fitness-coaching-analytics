-- Exercises the coach should review: pain in the stressed joint is more
-- frequent when the exercise is in the session (minimum sample of 200).
select
    exercise_name,
    stress_area,
    sessions_with,
    pain_rate_with,
    pain_rate_without,
    relative_risk
from {{ ref('mart_exercise_pain_rate') }}
where sessions_with >= 200
order by relative_risk desc
limit 10
