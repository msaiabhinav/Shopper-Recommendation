-- Stage 4, step 4.1: the weeks for which the two simple lists are made and tried.
--
-- A list is made for a customer and a week. The week runs from Wednesday to Tuesday, like
-- every week of the project, and its first day is the cut-off date of the list: a list is
-- made from purchases before that day and from nothing after.
--
-- Step 4.1 tries the lists on the weeks before the live weeks: the 40 weeks from
-- 25 Sep 2019 to 30 Jun 2020, which stage 2 calls the weeks to learn from. The 12 live
-- weeks after them are left alone here. Step 4.3 judges the lists on later weeks, so no
-- list is tried on a live week before that step.
--
--   week_start   the Wednesday that starts the week, and the cut-off date of its lists
--
-- The weeks come from int_target_weeks, which counts them back from the day after the last
-- day of the data. So this list reads no table.
select week_start
from {{ ref('int_target_weeks') }}
where not is_live_week
