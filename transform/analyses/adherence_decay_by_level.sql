-- How adherence decays over the first 6 months, by level at signup.
select
    experience_level_at_signup,
    weeks_since_start // 4 + 1 as month_of_training,
    round(avg(adherence_rate), 3) as avg_adherence,
    count(distinct student_id) as students
from {{ ref('mart_weekly_adherence') }}
where weeks_since_start < 26
group by all
order by experience_level_at_signup, month_of_training
