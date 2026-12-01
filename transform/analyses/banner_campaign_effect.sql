-- Average lift of workouts-tab challenges vs. courses-tab banners (placebo),
-- leaving out campaigns that touch the year-end holidays. The difference
-- between the two groups is the campaign effect net of whatever else moves
-- attendance from one period to the next.
select
    placement,
    count(*) as campaigns,
    round(avg(lift), 4) as avg_lift
from {{ ref('mart_banner_campaigns') }}
where not touches_holidays
group by placement
order by placement
