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
        count(*) filter (where load_check = 'zero_load') as zero_load,
        count(*) filter (where load_check <> 'no_load') as loaded,
        count(*) filter (where is_substituted) as substituted
    from {{ ref('int_set_logs__load_checked') }}
),

sessions as (
    select
        count(*) as n,
        count(*) filter (where not is_completed) as abandoned,
        count(*) filter (where is_completed and not has_logged_sets) as finished_without_sets,
        count(*) filter (where not has_feedback) as without_feedback
    from {{ ref('fct_sessions') }}
),

feedback as (
    select
        count(*) as n,
        count(*) filter (where had_pain) as pain_reports,
        count(*) filter (where had_pain and pain_area is null) as pain_without_area,
        count(*) filter (where handling_status = 'pending') as pending
    from {{ ref('fct_feedback') }}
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
select 'load left at zero', 'set_logs', zero_load, loaded,
       'treated as not informed (null), not as 0 kg'
from clean_set_logs
union all
select 'set done on an alternative exercise', 'set_logs', substituted, n,
       'kept, analysed under the exercise actually performed'
from clean_set_logs
union all
select 'session abandoned', 'sessions', abandoned, n, 'kept, flagged is_completed = false'
from sessions
union all
select 'session finished without logged sets', 'sessions', finished_without_sets, n,
       'kept: counts for adherence, not for volume or strength'
from sessions
union all
select 'session without feedback', 'sessions', without_feedback, n, 'kept, feedback is optional'
from sessions
union all
select 'pain reported without area', 'session_feedback', pain_without_area, pain_reports,
       'kept: counts in the pain rate, not in per-joint analyses'
from feedback
union all
select 'feedback still pending at the end of the data', 'session_feedback', pending, n,
       'kept as pending (censored), not dropped'
from feedback
