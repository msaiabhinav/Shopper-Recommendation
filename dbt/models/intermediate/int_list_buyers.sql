-- Stage 4, step 4.1: the customers who bought in a week of the lists.
--
-- A list of products can only be tried on a customer who buys something in the week: where
-- nothing is bought, no list can be right or wrong. So the lists are tried on the buyers of
-- each week. That is no look ahead. The list of a customer is made from purchases before
-- the week, whether or not the customer buys in it. Who bought only decides whose list can
-- be compared with what happened.
--
-- One row per customer and week of the lists in which the customer bought:
--
--   bought_products   how many different products the customer bought in the week
--
-- fct_customer_week has a row for a customer and a week only if the customer bought in it.
select
    bought.customer_key,
    bought.week_start,
    bought.different_articles as bought_products
from {{ ref('int_list_weeks') }} as list_weeks
inner join {{ ref('fct_customer_week') }} as bought
    on list_weeks.week_start = bought.week_start
