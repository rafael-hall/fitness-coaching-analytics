-- One banner per tab at a time.
select a.banner_id, b.banner_id as overlapping_banner_id
from {{ ref('stg_app__in_app_banners') }} as a
inner join {{ ref('stg_app__in_app_banners') }} as b
    on a.placement = b.placement
    and a.banner_id < b.banner_id
    and a.starts_on <= b.ends_on
    and b.starts_on <= a.ends_on
