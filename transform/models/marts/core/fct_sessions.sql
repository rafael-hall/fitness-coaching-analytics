with set_totals as (
    select
        session_id,
        count(*) as sets_logged,
        count(distinct exercise_id) as exercises_logged,
        count(*) filter (where is_substituted) as sets_substituted,
        sum(reps) as total_reps,
        sum(volume_kg) as volume_kg
    from {{ ref('fct_set_logs') }}
    group by session_id
)

select
    sessions.session_id,
    sessions.student_id,
    workouts.program_id,
    programs.schedule_type,
    sessions.workout_id,
    workouts.workout_label,
    workouts.workout_name,
    workouts.is_extra,
    sessions.session_date,
    cast(date_trunc('week', sessions.session_date) as date) as week_start,
    cast(date_trunc('month', sessions.session_date) as date) as month_start,
    sessions.started_at,
    hour(sessions.started_at) as start_hour,
    sessions.finished_at,
    sessions.is_completed,
    datediff('minute', sessions.started_at, sessions.finished_at) as duration_minutes,
    coalesce(set_totals.sets_logged, 0) as sets_logged,
    coalesce(set_totals.sets_logged, 0) > 0 as has_logged_sets,
    coalesce(set_totals.exercises_logged, 0) as exercises_logged,
    coalesce(set_totals.sets_substituted, 0) as sets_substituted,
    coalesce(set_totals.total_reps, 0) as total_reps,
    coalesce(set_totals.volume_kg, 0) as volume_kg,
    feedback.session_id is not null as has_feedback,
    feedback.rpe,
    feedback.had_pain,
    feedback.pain_area,
    feedback.pain_intensity,
    feedback.comment is not null as has_comment
from {{ ref('stg_app__sessions') }} as sessions
inner join {{ ref('stg_app__workouts') }} as workouts using (workout_id)
inner join {{ ref('stg_app__programs') }} as programs using (program_id)
left join set_totals using (session_id)
left join {{ ref('stg_app__session_feedback') }} as feedback using (session_id)
