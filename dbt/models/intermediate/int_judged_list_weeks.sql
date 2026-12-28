-- Stage 4, step 4.3: the weeks on which the three lists are judged.
--
-- Steps 4.1 and 4.2 tried their lists on weeks before the live weeks. Step 4.3 judges all
-- three lists on later weeks: the 12 live weeks of the design, 1 Jul to 22 Sep 2020. No
-- list of products was made for these weeks or tried on them before this step.
--
--   week_start   the Wednesday that starts the week, and the cut-off date of its lists
--
-- A list for a week is made from purchases before its first day. So the list of a later
-- live week may use what was bought in an earlier live week: by then that is the past.
select week_start
from {{ ref('int_target_weeks') }}
where is_live_week
