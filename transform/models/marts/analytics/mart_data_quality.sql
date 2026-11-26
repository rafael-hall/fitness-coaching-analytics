-- Data quality scorecard of each run: what was found in the raw export and
-- what the pipeline did about it.

with raw_set_logs as (
    select count(*) as n from {{ source('app', 'set_logs') }}
),

clean_set_logs as (
    select
        count(*) as n,
        count(*) filter (where load_check = 'decimal_shift') as decimal_shift,
        count(*) filter (where load_check = 'excluded') as excluded,
        count(*) filter (where load_check <> 'no_load') as loaded
    from {{ ref('int_set_logs__load_checked') }}
),

sessions as (
    select
        count(*) as n,
        count(*) filter (where not is_completed) as abandoned,
        count(*) filter (where not has_feedback) as without_feedback
    from {{ ref('fct_sessions') }}
)

select 'duplicate set logs removed' as check_name, 'set_logs' as entity,
       raw_set_logs.n - clean_set_logs.n as affected_rows, raw_set_logs.n as total_rows,
       'removed' as action
from raw_set_logs cross join clean_set_logs
union all
select 'load typo corrected (decimal point)', 'set_logs',
       decimal_shift, loaded, 'load divided by 10'
from clean_set_logs
union all
select 'load outlier excluded', 'set_logs', excluded, loaded, 'load set to null'
from clean_set_logs
union all
select 'session abandoned', 'sessions', abandoned, n, 'kept, flagged is_completed = false'
from sessions
union all
select 'session without feedback', 'sessions', without_feedback, n, 'kept, feedback is optional'
from sessions
