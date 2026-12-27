-- Stage 4, step 4.1: what each buyer of a week had bought before it, product by product.
--
-- "Buy again" shows a customer the products they bought themselves. This query lists, for
-- every customer who bought in a week of the lists, the different products they bought in
-- the 52 weeks before that week, and puts them in the order of the list:
--
--   1. the product they bought most recently comes first,
--   2. among products last bought on the same day, the one they bought more pieces of,
--   3. among products that are still level, the one with the lower product number.
--
-- The product number says nothing about buying. It makes the order come out the same on
-- every build. All three are dates or whole numbers, never a sum of decimal numbers.
--
-- One row per customer, week and product bought before:
--
--   last_purchase_date   the last day before the week on which the customer bought it
--   pieces_before        how many pieces of it the customer bought in the 52 weeks
--   own_place            the place of the product among the customer's own products: 1 for
--                        the first in the order above
--   own_products         how many different products the customer bought in the 52 weeks
--
-- How the cut-off date is kept. The join below pairs a week of the lists only with
-- purchases of weeks that ended before it. So no row can hold a purchase from the first day
-- of the week on. dbt/tests/list_hits_follow_the_lists.sql counts it a second time, in
-- days, at every build.
--
-- A customer who bought in the week but not in the 52 weeks before it has no row here.
with bought_before as (
    select
        buyers.customer_key,
        buyers.week_start,
        earlier.article_id,
        max(earlier.purchase_date) as last_purchase_date,
        count(*) as pieces_before
    from {{ ref('int_list_buyers') }} as buyers
    inner join {{ ref('fct_purchases') }} as earlier
        on buyers.customer_key = earlier.customer_key
        -- Only purchases of weeks that ended before the cut-off date, ...
        and earlier.week_start < buyers.week_start
        -- ... and that began at most 52 weeks before it.
        and earlier.week_start >= buyers.week_start - {{ 7 * var('buy_again_weeks') }}
    group by buyers.customer_key, buyers.week_start, earlier.article_id
)

select
    customer_key,
    week_start,
    article_id,
    last_purchase_date,
    pieces_before,
    row_number() over (
        partition by customer_key, week_start
        order by last_purchase_date desc, pieces_before desc, article_id
    ) as own_place,
    count(*) over (partition by customer_key, week_start) as own_products
from bought_before
