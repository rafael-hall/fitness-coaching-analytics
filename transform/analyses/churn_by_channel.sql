-- Churn and tenure by acquisition channel (students who trained at least once).
select
    acquisition_channel,
    count(*) as students,
    round(avg(is_churned::int), 3) as churn_rate,
    round(median(tenure_days)) as median_tenure_days,
    round(avg(early_adherence_rate), 3) as avg_early_adherence
from {{ ref('dim_students') }}
where total_sessions > 0
group by acquisition_channel
order by churn_rate
