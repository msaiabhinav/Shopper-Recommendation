-- The week of the final list (step 5.1), as a table with one row.
--
-- The final list is made for one week: the week from 23 Sep 2020, the first week after the
-- data ends. The steps of the list read the week from here, in the same way in which the
-- steps of the judged lists read the live weeks from int_judged_list_weeks. So a query of
-- the list looks like the query it was modelled on, with another week.
--
--   week_start   the Wednesday that starts the week of the list, and its cut-off date

select {{ first_day_of_the_final_week() }} as week_start
