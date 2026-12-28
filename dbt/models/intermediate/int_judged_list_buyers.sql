-- Stage 4, step 4.3: the customers who bought in a live week.
--
-- A list of products can only be tried on a customer who buys something in the week, as in
-- steps 4.1 and 4.2 (int_list_buyers says why that is no look ahead). So the three lists
-- are judged on the buyers of each live week.
--
-- One row per customer and live week in which the customer bought:
--
--   bought_products   how many different products the customer bought in the week
--
-- fct_customer_week has a row for a customer and a week only if the customer bought in it.
select
    bought.customer_key,
    bought.week_start,
    bought.different_articles as bought_products
from {{ ref('int_judged_list_weeks') }} as list_weeks
inner join {{ ref('fct_customer_week') }} as bought
    on list_weeks.week_start = bought.week_start
