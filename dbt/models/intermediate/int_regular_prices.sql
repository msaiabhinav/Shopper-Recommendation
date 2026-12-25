-- One row per product that was ever sold: its regular price, found in three ways.
--
-- H&M's data has no column that says "this was the regular price" or "this was reduced". The
-- markdown check of step 1.3 asks whether the prices themselves can tell. For that, every
-- product needs a regular price to compare its other prices with.
--
--   regular_price   The main way, called "top tenth". Sort a product's pieces by their price,
--                   the highest first. The regular price is the highest price that at least
--                   a tenth of the pieces reached: they were sold at that price or above it.
--                   A few pieces at an odd high price cannot move it, and it still finds the
--                   full price of a product that sold nine pieces in ten at a reduced price.
--   highest_price   The second way: the highest price the product was ever sold at.
--   early_price     The third way: the most common price in the first four weeks in which
--                   the product was sold. If two prices are level, the higher one counts.
--
-- A result is only trusted if the three ways mostly agree. Each has a weak spot. The highest
-- price follows a single odd piece. The early price is wrong for a product that was already
-- reduced when the data starts. The top tenth is wrong for a product that sold fewer than a
-- tenth of its pieces at the full price.
--
-- The tenth and the four weeks are settings in dbt_project.yml.
--
-- dbt does not store this query as a table. It pastes it into every table that uses it.
with by_day as (
    select
        article_id,
        week_start,
        price,
        pieces
    from {{ ref('int_daily_prices') }}
),

products as (
    select
        article_id,
        min(week_start) as first_week,
        sum(pieces) as pieces,
        count(distinct price) as different_prices,
        max(price) as highest_price
    from by_day
    group by article_id
),

-- Every price a product was sold at, and how many pieces went at that price.
price_levels as (
    select
        article_id,
        price,
        sum(pieces) as pieces
    from by_day
    group by article_id, price
),

-- Walk down the prices of a product from the highest, and count the pieces passed so far.
from_the_top as (
    select
        article_id,
        price,
        sum(pieces) over (partition by article_id order by price desc) as pieces_at_or_above,
        sum(pieces) over (partition by article_id) as pieces_of_product
    from price_levels
),

-- The lowest price of a product is always reached by all its pieces, so every product gets
-- a regular price.
top_tenth as (
    select
        article_id,
        max(price) as regular_price
    from from_the_top
    where 100 * pieces_at_or_above >= {{ var('regular_price_top_percent') }} * pieces_of_product
    group by article_id
),

-- The prices of the first weeks. The week of the first sale is week 0.
early_levels as (
    select
        by_day.article_id,
        by_day.price,
        sum(by_day.pieces) as pieces
    from by_day
    inner join products
        on by_day.article_id = products.article_id
    where {{ dbt.datediff('products.first_week', 'by_day.week_start', 'day') }}
        < 7 * {{ var('early_weeks') }}
    group by by_day.article_id, by_day.price
),

early_ranked as (
    select
        article_id,
        price,
        row_number() over (partition by article_id order by pieces desc, price desc) as place
    from early_levels
)

select
    products.article_id,
    products.first_week,
    products.pieces,
    products.different_prices,
    top_tenth.regular_price,
    products.highest_price,
    early_ranked.price as early_price
from products
inner join top_tenth
    on products.article_id = top_tenth.article_id
inner join early_ranked
    on products.article_id = early_ranked.article_id
where early_ranked.place = 1
