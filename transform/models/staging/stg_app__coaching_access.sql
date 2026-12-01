-- valid_until is the last day the student can train under this access:
-- the end date when revoked, open (null) when the coach keeps it open after
-- expiry or it has no expiry date, otherwise the expiry date.
with typed as (
    select
        cast(access_id as integer)                 as access_id,
        cast(student_id as integer)                as student_id,
        cast(granted_at as timestamp)              as granted_at,
        cast(starts_on as date)                    as starts_on,
        cast(expires_on as date)                   as expires_on,
        status,
        cast(ended_on as date)                     as ended_on,
        cast(keep_access_after_expiry as boolean)  as keep_access_after_expiry
    from {{ source('app', 'coaching_access') }}
)

select
    *,
    datediff('day', starts_on, expires_on) + 1 as period_days,
    case
        when status = 'revoked' then ended_on
        when keep_access_after_expiry then null
        else expires_on
    end as valid_until
from typed
