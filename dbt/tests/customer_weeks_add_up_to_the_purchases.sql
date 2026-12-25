-- fct_customer_week is the purchases added up by customer and week. So for every week, three
-- totals must be the same in both tables: the pieces, the customers who bought, and the spend.
--
-- The check returns the weeks where they differ, or that are in one table only.
--
-- Pieces and customers must be equal exactly. Spend is a sum of numbers with many decimals.
-- Adding the same numbers in another order can change the last decimals, so spend may differ
-- by one part in a billion. More than that is a real difference.
with from_purchases as (
    select
        week_start,
        count(*) as pieces,
        count(distinct customer_key) as customers,
        sum(price) as spend
    from {{ ref('fct_purchases') }}
    group by week_start
),

from_customer_weeks as (
    select
        week_start,
        sum(pieces) as pieces,
        count(*) as customers,
        sum(spend) as spend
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
