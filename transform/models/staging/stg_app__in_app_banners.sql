select
    cast(banner_id as integer)  as banner_id,
    placement,
    title,
    cast(starts_on as date)     as starts_on,
    cast(ends_on as date)       as ends_on,
    cast(datediff('day', cast(starts_on as date), cast(ends_on as date)) + 1 as integer) as campaign_days
from {{ source('app', 'in_app_banners') }}
