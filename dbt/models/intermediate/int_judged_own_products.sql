-- Stage 4, step 4.3: what each buyer of a live week had bought before it, product by
-- product.
--
-- The same query as int_own_products of step 4.1, for the buyers of the live weeks: the
-- different products a buyer bought in the 52 weeks before the week, in the order of the
-- list "Buy again":
--
--   1. the product they bought most recently comes first,
--   2. among products last bought on the same day, the one they bought more pieces of,
--   3. among products that are still level, the one with the lower product number.
--
-- One row per customer, live week and product bought before:
--
--   last_purchase_date   the last day before the week on which the customer bought it
--   pieces_before        how many pieces of it the customer bought in the 52 weeks
--   own_place            the place of the product among the customer's own products: 1 for
--                        the first in the order above
--   own_products         how many different products the customer bought in the 52 weeks
--
-- How the cut-off date is kept. The join below pairs a live week only with purchases of
-- weeks that ended before it. So no row can hold a purchase from the first day of the week
-- on. For a later live week those 52 weeks reach into the earlier live weeks: what was
-- bought there is the past by then. dbt/tests/judged_lists_weekly_adds_up.sql counts it a
-- second time, in days, at every build.
--
-- A customer who bought in the week but not in the 52 weeks before it has no row here.
with bought_before as (
    select
        buyers.customer_key,
        buyers.week_start,
        earlier.article_id,
        max(earlier.purchase_date) as last_purchase_date,
        count(*) as pieces_before
    from {{ ref('int_judged_list_buyers') }} as buyers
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
