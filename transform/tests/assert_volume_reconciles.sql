-- Session totals must add up to the set-level fact (no fan-out in joins).
with by_sets as (select sum(volume_kg) as v, count(*) as n from {{ ref('fct_set_logs') }}),
     by_sessions as (select sum(volume_kg) as v, sum(sets_logged) as n from {{ ref('fct_sessions') }})
select *
from by_sets cross join by_sessions
where abs(by_sets.v - by_sessions.v) > 0.01 or by_sets.n <> by_sessions.n
