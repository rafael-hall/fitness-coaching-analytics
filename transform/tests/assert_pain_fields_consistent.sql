-- Pain area and intensity exist if and only if pain was reported.
select session_id, had_pain, pain_area, pain_intensity
from {{ ref('fct_sessions') }}
where has_feedback
  and (had_pain <> (pain_area is not null) or had_pain <> (pain_intensity is not null))
