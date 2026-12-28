-- Stage 4, step 4.3: where each of the three lists was right in a live week. The products
-- that a customer bought in a live week and that stood on one of the customer's three
-- lists for that week.
--
--   1  Best-sellers   the products that sold the most pieces in the week before
--                     (fct_judged_best_sellers). The same list for every customer.
--   2  Buy again      the products the customer bought in the 52 weeks before, the most
--                     recent first, filled up with best-sellers
--                     (int_judged_buy_again_lists).
--   3  Ranked list    twelve products that a model put first, picked from three sources
--                     (int_judged_ranked_lists).
--
-- A list is made from purchases before the first day of its week. Then it is compared with
-- what the customer bought in the seven days of the week. A product that is on the list
-- and was bought is a hit.
--
-- One row per live week, customer, list and product that was a hit:
--
--   week_start     the Wednesday that starts the week
--   customer_key   the customer who bought the product in the week
--   article_id     the product
--   list_order     1, 2 or 3, as above
--   place          the place of the product on that list, 1 to 12
--
-- A product that stood on several lists of a customer and was bought has a row for each of
-- those lists. How many pieces of it were bought makes no difference: a product is a hit
-- once.
--
-- The hits are not stored. Step 4.1 stored the hits of its two lists, and the public log
-- of the build showed their number before the page was written. Here the number of hits
-- is a result of the judgement, so it is counted inside the queries that need it.
with bought_in_the_week as (
    select distinct
        bought.week_start,
        bought.customer_key,
        bought.article_id
    from {{ ref('int_judged_list_weeks') }} as list_weeks
    inner join {{ ref('fct_purchases') }} as bought
        on list_weeks.week_start = bought.week_start
)

select
    bought_in_the_week.week_start,
    bought_in_the_week.customer_key,
    bought_in_the_week.article_id,
    cast(1 as int64) as list_order,
    best_sellers.place
from bought_in_the_week
inner join {{ ref('fct_judged_best_sellers') }} as best_sellers
    on bought_in_the_week.week_start = best_sellers.week_start
    and bought_in_the_week.article_id = best_sellers.article_id

union all

select
    bought_in_the_week.week_start,
    bought_in_the_week.customer_key,
    bought_in_the_week.article_id,
    cast(2 as int64) as list_order,
    buy_again.place
from bought_in_the_week
inner join {{ ref('int_judged_buy_again_lists') }} as buy_again
    on bought_in_the_week.week_start = buy_again.week_start
    and bought_in_the_week.customer_key = buy_again.customer_key
    and bought_in_the_week.article_id = buy_again.article_id

union all

select
    week_start,
    customer_key,
    article_id,
    cast(3 as int64) as list_order,
    place
from {{ ref('int_judged_ranked_list_hits') }}
