-- Step 3.3: the two pass lines of the test of the discount score, and in how many of the
-- live weeks each holds.
--
-- Two rows:
--
--   1  Bought anyway         in a week, fewer of the yes customers bought than of the
--                            scored customers in general
--   2  Reduced share later   in a week, the yes customers who bought paid a reduced price
--                            for a larger share of their pieces than the no customers did
--
--   weeks              how many live weeks there are
--   weeks_needed       in how many of them the line has to hold: the setting
--                      discount_lines_hold_in_weeks
--   weeks_that_hold    in how many it holds (discount_score_weekly has each week)
--   weeks_not_judged   in how many it cannot be judged, because a count it needs is a
--                      count of 1 to 9 customers and is not shown. Such a week does not
--                      count as a week in which the line holds.
--   holds              true if weeks_that_hold is at least weeks_needed
--
-- The score passes its test if both lines hold. The rules were written down before any
-- score was worked out from the real data: docs/decisions.md, "Step 3.3". The first line
-- was foreseeable from how the score is built, and the rules say so. The second line is
-- the one that could go either way.
--
-- The check itself is worked out in src/retail/reports/discount_score.py, from the weekly
-- table. A test makes sure that this table says the same.
with weeks as (
    select
        bought_anyway_holds,
        reduced_share_later_holds
    from {{ ref('discount_score_weekly') }}
),

counted as (
    select
        1 as line_order,
        count(*) as weeks,
        sum(case when bought_anyway_holds then 1 else 0 end) as weeks_that_hold,
        sum(case when bought_anyway_holds is null then 1 else 0 end) as weeks_not_judged
    from weeks
    union all
    select
        2 as line_order,
        count(*) as weeks,
        sum(case when reduced_share_later_holds then 1 else 0 end) as weeks_that_hold,
        sum(case when reduced_share_later_holds is null then 1 else 0 end)
            as weeks_not_judged
    from weeks
)

select
    line_order,
    case line_order when 1 then 'Bought anyway' else 'Reduced share later' end as line,
    weeks,
    {{ var('discount_lines_hold_in_weeks') }} as weeks_needed,
    coalesce(weeks_that_hold, 0) as weeks_that_hold,
    coalesce(weeks_not_judged, 0) as weeks_not_judged,
    coalesce(weeks_that_hold, 0) >= {{ var('discount_lines_hold_in_weeks') }} as holds
from counted
