-- Did a banner campaign move attendance? For each banner, completed planned
-- workouts per active student per week during the campaign vs. the same
-- number of days right before it. Banners on the courses tab should not
-- change training: they work as a placebo, so the workouts-tab lift is read
-- against theirs (a simple difference-in-differences). Still a before/after
-- comparison: seasonality and growth are not fully controlled, so campaigns
-- whose windows touch the year-end holidays (Dec 15 to Jan 10, when
-- attendance collapses and then rebounds) are flagged to be left out.

with daily as (
    select day, active_students from {{ ref('mart_coach_daily_snapshot') }}
),

workouts as (
    select session_date, count(*) as workouts
    from {{ ref('fct_sessions') }}
    where is_completed and not is_extra
    group by session_date
),

windows as (
    select banner_id, 'during' as period, starts_on as from_day, ends_on as to_day
    from {{ ref('stg_app__in_app_banners') }}
    union all
    select banner_id, 'before', starts_on - campaign_days, starts_on - 1
    from {{ ref('stg_app__in_app_banners') }}
),

rates as (
    select
        windows.banner_id,
        windows.period,
        sum(coalesce(workouts.workouts, 0)) / nullif(sum(daily.active_students) / 7.0, 0)
            as workouts_per_active_student_week
    from windows
    inner join daily on daily.day between windows.from_day and windows.to_day
    left join workouts on workouts.session_date = daily.day
    group by windows.banner_id, windows.period
)

select
    banners.banner_id,
    banners.placement,
    banners.title,
    banners.starts_on,
    banners.ends_on,
    banners.campaign_days,
    exists (
        select 1
        from (select unnest(generate_series(
            banners.starts_on - banners.campaign_days, banners.ends_on, interval 1 day
        )) as d)
        where (month(d) = 12 and day(d) >= 15) or (month(d) = 1 and day(d) <= 10)
    ) as touches_holidays,
    round(before.workouts_per_active_student_week, 3) as rate_before,
    round(during.workouts_per_active_student_week, 3) as rate_during,
    round(during.workouts_per_active_student_week / before.workouts_per_active_student_week - 1, 4)
        as lift
from {{ ref('stg_app__in_app_banners') }} as banners
inner join rates as during on during.banner_id = banners.banner_id and during.period = 'during'
inner join rates as before on before.banner_id = banners.banner_id and before.period = 'before'
