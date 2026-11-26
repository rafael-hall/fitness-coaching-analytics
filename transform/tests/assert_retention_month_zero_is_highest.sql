-- Sanity check: no cohort keeps more students later than in its first two months.
with first_months as (
    select cohort_month, max(retention_rate) as early_peak
    from {{ ref('mart_cohort_retention') }}
    where month_number <= 1
    group by cohort_month
)
select retention.*
from {{ ref('mart_cohort_retention') }} as retention
inner join first_months using (cohort_month)
where retention.month_number > 1 and retention.retention_rate > first_months.early_peak
