-- Step 3.3: the regular price of a product as it was known on the first day of a live week.
--
-- One row for each live week and each product that was sold before that week:
--
--   week_start      the Wednesday that starts the live week. It is the cut-off date: only
--                   pieces that were sold before this day count.
--   article_id      the product
--   regular_price   the regular price of the product, found in the way that step 1.3 calls
--                   "top tenth": sort the pieces by their price, the highest first. The
--                   regular price is the highest price that at least a tenth of the pieces
--                   reached. The tenth is the setting regular_price_top_percent.
--
-- Why a second list of regular prices. The markdown check of step 1.3 found one regular
-- price for each product, from all pieces that were ever sold (int_regular_prices.sql).
-- That was right for a look back over the whole data. The discount score is worked out for
-- a week as the retailer would have seen it on the first morning of that week. On that
-- morning nobody knows the prices of the weeks to come. So the score of a week may use only
-- prices from before the week, and a product has a regular price of its own for every week.
--
-- A product that was first sold in a week has no regular price for that week yet.
--
-- The label "reduced" that is built on these prices is a guess. Step 1.3 checked whether a
-- reduced price can be read from the prices, and the answer was no: two of its four
-- conditions failed (docs/markdown_check.md). The owner allowed the label for the discount
-- score as an exception on 28 Dec 2026, and docs/decisions.md says so under "Step 3.3".
--
-- dbt does not store this query as a table. It pastes it into every table that uses it.
with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

-- The purchases have one row per piece. Many pieces of a product are sold in the same week
-- at the same price, so this list is shorter and still holds every price that was paid.
sold as (
    select
        week_start as sold_in_week,
        article_id,
        price,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by week_start, article_id, price
),

-- For each live week: every price a product was sold at before the week, and how many
-- pieces went at that price. A week starts on a Wednesday, so "sold in an earlier week" is
-- the same as "sold before the first day of this week".
price_levels as (
    select
        live_weeks.week_start,
        sold.article_id,
        sold.price,
        sum(sold.pieces) as pieces
    from live_weeks
    inner join sold
        on sold.sold_in_week < live_weeks.week_start
    group by live_weeks.week_start, sold.article_id, sold.price
),

-- Walk down the prices of a product from the highest, and count the pieces passed so far.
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

-- The lowest price of a product is always reached by all its pieces, so every product that
-- was sold before the week gets a regular price.
select
    week_start,
    article_id,
    max(price) as regular_price
from from_the_top
where 100 * pieces_at_or_above >= {{ var('regular_price_top_percent') }} * pieces_of_product
group by week_start, article_id
