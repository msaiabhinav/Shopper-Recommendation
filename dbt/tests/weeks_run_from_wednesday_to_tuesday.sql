-- Every purchase lies inside its week, and every week starts a whole number of weeks before
-- the day after the last day of the data. That day is a Wednesday, so every week starts on a
-- Wednesday and ends on a Tuesday.
--
-- The check looks at every day that has a purchase, together with the week it was given. It
-- returns the days for which one of three things is wrong:
--   the day is before the start of its week
--   the day is more than six days after the start of its week
--   the start of the week is not a whole number of weeks away from that Wednesday
--
-- mod(a, 7) is what is left over when a is divided by 7. It is 0 for 7, 14, 21 and so on.
{% set wednesday_after_the_data = "(cast('" ~ var('last_day_of_data') ~ "' as date) + 1)" %}
with days as (
    select distinct
        purchase_date,
        week_start
    from {{ ref('fct_purchases') }}
)

select
    purchase_date,
    week_start
from days
where purchase_date < week_start
    or purchase_date > week_start + 6
    or mod({{ dbt.datediff("week_start", wednesday_after_the_data, "day") }}, 7) != 0
