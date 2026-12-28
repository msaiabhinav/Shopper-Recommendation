-- Step 3.3: what the buyers of a live week paid. It is what the discount score is tested
-- against, so it is kept apart from the score itself.
--
-- One row for each customer who bought in one of the 12 live weeks, and that week:
--
--   week_start                  the Wednesday that starts the live week
--   customer_key                the customer who bought in the week
--   pieces                      how many pieces the customer bought in the week
--   pieces_with_regular_price   how many of them were pieces of a product that had been
--                               sold before the week. Only such a product has a regular
--                               price on the first day of the week
--                               (intermediate/int_regular_prices_before.sql).
--   reduced_pieces              how many of those cost 95 percent of that regular price or
--                               less. This is what the project means by a reduced price.
--                               The 95 is the setting reduced_at_most_percent.
--
-- A price is compared as a whole percentage, as in step 1.3: 100 times the price, divided
-- by the regular price, rounded to the nearest whole number. A half is rounded up.
--
-- A piece of a product that is first sold in the week has no regular price to be compared
-- with. It is counted in "pieces" and left out of the two other columns.
--
-- The regular price is the one of the first day of the week, the same that the discount
-- score of the week uses. So one row of a result table reads everything by one yardstick:
-- the score of a week and what happened in it.
--
-- This table holds what happened in a week. Nothing here may be used to work out the score
-- of that week or of an earlier one, and fct_discount_scores does not read it.
--
-- A customer is a number in this table, never a name or an id. The table is still about
-- single customers, so nothing public reads it. The result tables that are built from it
-- hold totals only (models/reporting, the tables whose names start with "discount_score").
with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

-- Many pieces of a product are bought by one customer in one week at one price.
bought as (
    select
        purchases.week_start,
        purchases.customer_key,
        purchases.article_id,
        purchases.price,
        count(*) as pieces
    from {{ ref('fct_purchases') }} as purchases
    inner join live_weeks
        on purchases.week_start = live_weeks.week_start
    group by
        purchases.week_start,
        purchases.customer_key,
        purchases.article_id,
        purchases.price
),

-- A product without a sale before the week has no row among the regular prices. Its
-- percentage is empty then, and an empty percentage is not "95 or less".
compared as (
    select
        bought.week_start,
        bought.customer_key,
        bought.pieces,
        regular.article_id is not null as has_regular_price,
        cast(round(100 * bought.price / regular.regular_price) as int64) as percent_of_regular
    from bought
    left join {{ ref('int_regular_prices_before') }} as regular
        on bought.week_start = regular.week_start
        and bought.article_id = regular.article_id
)

select
    week_start,
    customer_key,
    sum(pieces) as pieces,
    sum(case when has_regular_price then pieces else 0 end) as pieces_with_regular_price,
    sum(
        case
            when percent_of_regular <= {{ var('reduced_at_most_percent') }} then pieces
            else 0
        end
    ) as reduced_pieces
from compared
group by week_start, customer_key
