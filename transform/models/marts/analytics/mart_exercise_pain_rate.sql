-- For each exercise that stresses a joint: how often students report pain
-- in that joint in sessions that include the exercise, compared with
-- sessions that do not. relative_risk > 1 flags exercises worth reviewing
-- (technique, load or substitution). It is a correlation, not a diagnosis.

with feedback_sessions as (
    select session_id, pain_area
    from {{ ref('fct_sessions') }}
    where has_feedback
),

session_exercises as (
    select distinct session_id, exercise_id
    from {{ ref('fct_set_logs') }}
),

exercises as (
    select exercise_id, exercise_name, stress_area
    from {{ ref('dim_exercises') }}
    where stress_area <> 'none'
),

pairs as (
    -- every (exercise, feedback session), flagged when the session included it
    select
        exercises.exercise_id,
        exercises.exercise_name,
        exercises.stress_area,
        session_exercises.session_id is not null as included,
        feedback_sessions.pain_area = exercises.stress_area as pain_in_area
    from exercises
    cross join feedback_sessions
    left join session_exercises
        on session_exercises.session_id = feedback_sessions.session_id
        and session_exercises.exercise_id = exercises.exercise_id
),

rates as (
    select
        exercise_id,
        exercise_name,
        stress_area,
        count(*) filter (where included) as sessions_with,
        count(*) filter (where included and pain_in_area) as pain_with,
        count(*) filter (where not included) as sessions_without,
        count(*) filter (where not included and pain_in_area) as pain_without
    from pairs
    group by all
)

select
    *,
    round(pain_with / nullif(sessions_with, 0), 4) as pain_rate_with,
    round(pain_without / nullif(sessions_without, 0), 4) as pain_rate_without,
    round(
        (pain_with / nullif(sessions_with, 0)) / nullif(pain_without / nullif(sessions_without, 0), 0),
        2
    ) as relative_risk
from rates
where sessions_with > 0
