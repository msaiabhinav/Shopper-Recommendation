-- The regular price of each product as it was known on the first day of the week of the
-- final list (step 5.1), found from the pieces sold before that day.
--
-- This is the step int_regular_prices_before of step 3.3 for one more week. The rule is the
-- same, "top tenth": put all pieces of a product that were sold before the week in a line,
-- the dearest first. The regular price is the price of the piece that ends the first tenth
-- of the line. A product that was never sold before the week has no regular price here.
--
-- "Reduced" stays a guess: the check of step 1.3 said that a reduced price cannot be read
-- from the prices reliably. The discount score uses it all the same, as the one exception
-- that the owner allowed on 28 Dec 2026.
--
--   week_start      the week of the list
--   article_id      the product
--   regular_price   its regular price as of the first day of that week

with sold as (
    select
        week_start as sold_in_week,
        article_id,
        price,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by week_start, article_id, price
),

price_levels as (
    select
        weeks.week_start,
        sold.article_id,
        sold.price,
        sum(sold.pieces) as pieces
    from {{ ref('int_final_list_weeks') }} as weeks
    inner join sold
        -- Only what was sold before the cut-off date.
        on sold.sold_in_week < weeks.week_start
    group by weeks.week_start, sold.article_id, sold.price
),

from_the_top as (
    select
        week_start,
        article_id,
        price,
        sum(pieces) over (
            partition by week_start, article_id
            order by price desc
        ) as pieces_at_or_above,
        sum(pieces) over (partition by week_start, article_id) as pieces_of_product
    from price_levels
)

select
    week_start,
    article_id,
    max(price) as regular_price
from from_the_top
where 100 * pieces_at_or_above >= {{ var('regular_price_top_percent') }} * pieces_of_product
group by week_start, article_id
