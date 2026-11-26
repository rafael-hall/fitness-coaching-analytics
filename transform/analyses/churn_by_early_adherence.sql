-- Does adherence in the first 4 weeks predict churn?
-- Students split into quartiles of early adherence.
with quartiles as (
    select
        *,
        ntile(4) over (order by early_adherence_rate) as early_adherence_quartile
    from {{ ref('dim_students') }}
    where early_adherence_rate is not null
)
select
    early_adherence_quartile,
    round(min(early_adherence_rate), 2) as min_adherence,
    round(max(early_adherence_rate), 2) as max_adherence,
    count(*) as students,
    round(avg(is_churned::int), 3) as churn_rate,
    round(median(tenure_days)) as median_tenure_days
from quartiles
group by early_adherence_quartile
order by early_adherence_quartile
