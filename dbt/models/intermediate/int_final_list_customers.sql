-- Who stands on the final list (step 5.1): one row for each customer who bought at least
-- one piece in the 52 weeks before the week of the list.
--
-- This is the rule of step 2.1 for who gets a score of the purchase model. A customer
-- without a purchase in those 52 weeks is not on the list: nothing recent is known about
-- them, and no model of this project was ever tried on such customers.
--
-- fct_customer_week has a row for each week in which a customer bought. The weeks from
-- 52 weeks before the week of the list up to the week before it are counted, and no later
-- one: the first day of the week of the list is the cut-off date.
--
--   week_start                    the week of the list
--   customer_key                  the customer
--   weeks_with_purchase_last_52   in how many of the 52 weeks before the customer bought
--   pieces_last_52                how many pieces the customer bought in them

select
    weeks.week_start,
    bought.customer_key,
    count(*) as weeks_with_purchase_last_52,
    sum(bought.pieces) as pieces_last_52
from {{ ref('int_final_list_weeks') }} as weeks
inner join {{ ref('fct_customer_week') }} as bought
    -- Only weeks before the cut-off date ...
    on bought.week_start < weeks.week_start
    -- ... and not more than 52 weeks before it.
    and bought.week_start >= weeks.week_start - {{ 7 * 52 }}
group by weeks.week_start, bought.customer_key
