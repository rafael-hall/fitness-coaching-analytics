-- One row per access period with what happened when it ended, and how much
-- the student trained in its last 28 days (the engagement signal behind a
-- renewal). Periods still running at the end of the data are "pending".

with access as (
    select
        *,
        lead(starts_on) over (partition by student_id order by starts_on) as next_starts_on
    from {{ ref('stg_app__coaching_access') }}
),

observation as (
    select max(session_date) as observation_end from {{ ref('stg_app__sessions') }}
),

final_weeks as (
    select access.access_id, count(sessions.session_id) as sessions_last_28_days
    from access
    left join {{ ref('fct_sessions') }} as sessions
        on sessions.student_id = access.student_id
        and not sessions.is_extra
        and sessions.session_date between access.expires_on - 27 and access.expires_on
    group by access.access_id
)

select
    access.access_id,
    access.student_id,
    access.starts_on,
    access.expires_on,
    access.period_days,
    round(access.period_days / 30.0) as period_months,
    access.status,
    access.keep_access_after_expiry,
    final_weeks.sessions_last_28_days,
    case
        when access.status = 'revoked' then 'revoked'
        when access.next_starts_on is not null then 'renewed'
        when access.expires_on >= observation.observation_end then 'pending'
        when access.keep_access_after_expiry then 'kept_open'
        else 'not_renewed'
    end as outcome,
    datediff('day', access.expires_on, access.next_starts_on) - 1 as renewal_gap_days
from access
inner join final_weeks using (access_id)
cross join observation
