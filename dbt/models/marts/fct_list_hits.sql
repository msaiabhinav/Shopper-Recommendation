-- Stage 4, step 4.1: where a simple list was right. The products that a customer bought in
-- a week and that stood on one of the customer's two lists for that week.
--
-- Step 4.1 makes two lists of up to twelve products for a customer and a week:
--
--   1  Best-sellers   the products that sold the most pieces in the week before
--                     (fct_best_sellers). The same list for every customer.
--   2  Buy again      the products the customer bought in the 52 weeks before, the most
--                     recent first, filled up with best-sellers (int_buy_again_lists).
--
-- A list is made from purchases before the first day of its week. Then it is compared with
-- what the customer bought in the seven days of the week. A product that is on the list and
-- was bought is a hit. This table holds the hits, and nothing else of the lists: twelve
-- rows for every buyer of every week would take more room than the project has left.
--
-- One row per week, customer, list and product that was a hit:
--
--   week_start           the Wednesday that starts the week
--   customer_key         the customer who bought the product in the week
--   article_id           the product
--   list_order           1 for the best-seller list, 2 for "Buy again"
--   place                the place of the product on that list, 1 to 12
--   from_own_purchases   true if the product stood on "Buy again" because the customer had
--                        bought it before. False for a best-seller that filled that list,
--                        and for every hit of the best-seller list.
--
-- A product that stood on both lists of a customer and was bought has two rows, one for
-- each list. How many pieces of it were bought makes no difference: a product is a hit once.
--
-- A customer is a number in this table, never a name or an id. The table is still about
-- single customers, so nothing public reads it. The result tables that are built from it
-- hold totals only (models/reporting, the tables whose names start with "simple_lists").
with bought_in_the_week as (
    select distinct
        bought.week_start,
        bought.customer_key,
        bought.article_id
    from {{ ref('int_list_weeks') }} as list_weeks
    inner join {{ ref('fct_purchases') }} as bought
        on list_weeks.week_start = bought.week_start
)

select
    bought_in_the_week.week_start,
    bought_in_the_week.customer_key,
    bought_in_the_week.article_id,
    cast(1 as int64) as list_order,
    best_sellers.place,
    false as from_own_purchases
from bought_in_the_week
inner join {{ ref('fct_best_sellers') }} as best_sellers
    on bought_in_the_week.week_start = best_sellers.week_start
    and bought_in_the_week.article_id = best_sellers.article_id

union all

select
    bought_in_the_week.week_start,
    bought_in_the_week.customer_key,
    bought_in_the_week.article_id,
    cast(2 as int64) as list_order,
    buy_again.place,
    buy_again.from_own_purchases
from bought_in_the_week
inner join {{ ref('int_buy_again_lists') }} as buy_again
    on bought_in_the_week.week_start = buy_again.week_start
    and bought_in_the_week.customer_key = buy_again.customer_key
    and bought_in_the_week.article_id = buy_again.article_id
