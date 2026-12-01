-- Pain area and intensity only exist when pain was reported (the student may
-- report pain without saying where or how much).
select session_id, had_pain, pain_area, pain_intensity
from {{ ref('fct_sessions') }}
where has_feedback
  and not had_pain
  and (pain_area is not null or pain_intensity is not null)
