-- How often students swap a prescribed exercise for one of its listed
-- alternatives, and when: at peak gym hours (equipment taken) and in the 21
-- days after reporting pain in the joint the exercise stresses. A high rate
-- tells the coach the exercise doesn't fit that student's routine.

with pain_reports as (
    select student_id, session_date, pain_area
    from {{ ref('fct_sessions') }}
    where had_pain and pain_area is not null
),

sets as (
    select
        sets.set_log_id,
        sets.prescribed_exercise_id,
        sets.exercise_id,
        sets.is_substituted,
        sessions.start_hour between 17 and 20 as at_peak_hours,
        exists (
            select 1
            from pain_reports
            where pain_reports.student_id = sets.student_id
              and pain_reports.pain_area = prescribed.stress_area
              and sets.session_date between pain_reports.session_date + 1
                                        and pain_reports.session_date + 21
        ) as after_pain
    from {{ ref('fct_set_logs') }} as sets
    inner join {{ ref('fct_sessions') }} as sessions using (session_id)
    inner join {{ ref('dim_exercises') }} as prescribed
        on prescribed.exercise_id = sets.prescribed_exercise_id
    -- only prescriptions that offered an alternative can be swapped
    semi join {{ ref('stg_app__workout_exercise_alternatives') }} as alternatives
        using (workout_exercise_id)
),

rates as (
    select
        prescribed_exercise_id as exercise_id,
        count(*) as sets_prescribed,
        count(*) filter (where is_substituted) as sets_substituted,
        avg(is_substituted::int) as substitution_rate,
        avg(is_substituted::int) filter (where at_peak_hours) as rate_at_peak_hours,
        avg(is_substituted::int) filter (where not at_peak_hours) as rate_off_peak,
        avg(is_substituted::int) filter (where after_pain) as rate_after_pain,
        count(*) filter (where after_pain) as sets_after_pain,
        mode(exercise_id) filter (where is_substituted) as most_common_replacement_id
    from sets
    group by prescribed_exercise_id
)

select
    rates.exercise_id,
    exercises.exercise_name,
    exercises.equipment,
    exercises.stress_area,
    rates.sets_prescribed,
    rates.sets_substituted,
    round(rates.substitution_rate, 4) as substitution_rate,
    round(rates.rate_at_peak_hours, 4) as rate_at_peak_hours,
    round(rates.rate_off_peak, 4) as rate_off_peak,
    rates.sets_after_pain,
    round(rates.rate_after_pain, 4) as rate_after_pain,
    replacement.exercise_name as most_common_replacement
from rates
inner join {{ ref('dim_exercises') }} as exercises using (exercise_id)
left join {{ ref('dim_exercises') }} as replacement
    on replacement.exercise_id = rates.most_common_replacement_id
