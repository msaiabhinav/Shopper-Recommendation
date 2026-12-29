-- The own products of every customer of the final list (step 5.1): the different products
-- that the customer bought in the 52 weeks before the week of the list, in the order of
-- "Buy again".
--
-- This is the step int_judged_own_products of step 4.3 for the week of the final list. The
-- rule is the one of step 4.1: the most recently bought product stands first, then the one
-- bought in more pieces, and a level place goes to the lower product number. Everybody who
-- bought in those 52 weeks is on the list, so every purchase of those weeks counts.
--
--   customer_key         the customer
--   week_start           the week of the list
--   article_id           one of the customer's own products
--   last_purchase_date   the last day before the week on which the customer bought it
--   pieces_before        how many pieces of it the customer bought in the 52 weeks
--   own_place            its place among the customer's own products, 1 for the first
--   own_products         how many own products the customer has

with bought_before as (
    select
        earlier.customer_key,
        weeks.week_start,
        earlier.article_id,
        max(earlier.purchase_date) as last_purchase_date,
        count(*) as pieces_before
    from {{ ref('int_final_list_weeks') }} as weeks
    inner join {{ ref('fct_purchases') }} as earlier
        -- Only purchases before the cut-off date ...
        on earlier.week_start < weeks.week_start
        -- ... and not more than 52 weeks before it.
        and earlier.week_start >= weeks.week_start - {{ 7 * var('buy_again_weeks') }}
    group by earlier.customer_key, weeks.week_start, earlier.article_id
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
