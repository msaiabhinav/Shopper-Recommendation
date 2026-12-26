-- fct_customer_week is the purchases added up by customer and week. So for every week, five
-- figures must be the same in both tables: the pieces, the customers who bought, the spend,
-- the spend in whole numbers, and the last day with a purchase.
--
-- The check returns the weeks where they differ, or that are in one table only.
--
-- Pieces, customers, the spend in whole numbers and the last day must be equal exactly. The
-- plain spend is a sum of numbers with many decimals. Adding the same numbers in another
-- order can change the last decimals, so it may differ by one part in a billion. More than
-- that is a real difference.
with from_purchases as (
    select
        week_start,
        count(*) as pieces,
        count(distinct customer_key) as customers,
        sum(price) as spend,
        sum(cast(round(price * 1000000000) as int64)) as spend_in_billionths,
        max(purchase_date) as last_purchase_date
    from {{ ref('fct_purchases') }}
    group by week_start
),

from_customer_weeks as (
    select
        week_start,
        sum(pieces) as pieces,
        count(*) as customers,
        sum(spend) as spend,
        sum(spend_in_billionths) as spend_in_billionths,
        max(last_purchase_date) as last_purchase_date
    from {{ ref('fct_customer_week') }}
    group by week_start
)

select
    from_purchases.week_start as week_in_the_purchases,
    from_customer_weeks.week_start as week_in_the_customer_weeks
from from_purchases
full outer join from_customer_weeks
    on from_purchases.week_start = from_customer_weeks.week_start
where from_purchases.week_start is null
    or from_customer_weeks.week_start is null
    or from_purchases.pieces != from_customer_weeks.pieces
    or from_purchases.customers != from_customer_weeks.customers
    or abs(from_purchases.spend - from_customer_weeks.spend)
    > 0.000000001 * from_purchases.spend
    or from_purchases.spend_in_billionths != from_customer_weeks.spend_in_billionths
    or from_purchases.last_purchase_date != from_customer_weeks.last_purchase_date
