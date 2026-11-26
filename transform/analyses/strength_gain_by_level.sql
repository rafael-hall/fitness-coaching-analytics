-- Median strength gain (estimated 1RM vs. first week) after N weeks of
-- training an exercise, by level at signup. Beginners should gain the most.
select
    students.experience_level_at_signup,
    progression.exposure_week,
    round(median(progression.pct_change_from_baseline), 3) as median_gain,
    count(*) as student_exercise_pairs
from {{ ref('mart_exercise_progression') }} as progression
inner join {{ ref('dim_students') }} as students using (student_id)
where progression.exposure_week in (1, 4, 8, 12, 16, 24)
group by all
order by students.experience_level_at_signup, progression.exposure_week
