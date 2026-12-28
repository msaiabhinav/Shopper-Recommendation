-- Stage 4, step 4.2: the weeks for which the ranked list is made and tried.
--
-- The ranked list needs a model, and a model has to be tried on weeks it has not learned
-- from. So the weeks before the live weeks are used as in stage 2: the model learns from
-- the buyers of the first 28 of them, and the lists are made for the last 12, the judging
-- weeks, from 8 Apr to 30 Jun 2020. The two simple lists of step 4.1 were tried on those
-- weeks too, so all three lists can be set side by side on the same buyers.
--
-- No list is made for a live week in this step. Step 4.3 judges the lists on later weeks.
--
--   week_start   the Wednesday that starts the week, and the cut-off date of its lists
select week_start
from {{ ref('int_target_weeks') }}
where is_judging_week
