-- "New Year's resolution" effect: do January signups stay as long as the rest?
select
    case when month(cohort_month) = 1 then 'January' else 'Other months' end as cohort_group,
    month_number,
    sum(active_students) / sum(cohort_size) as retention_rate,
    sum(cohort_size) as students
from {{ ref('mart_cohort_retention') }}
where month_number <= 12
group by all
order by cohort_group, month_number
