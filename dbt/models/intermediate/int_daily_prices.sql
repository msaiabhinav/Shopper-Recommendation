-- One row for each product, sales channel, day and price: how many pieces were sold.
--
-- The purchases have one row per piece. Many pieces of a product are sold on the same day at
-- the same price, so this list is shorter and still holds every price that was paid. All
-- tables of the markdown check start from it.
--
-- dbt does not store this query as a table. It pastes it into every table that uses it.
select
    article_id,
    sales_channel_id,
    purchase_date,
    week_start,
    price,
    count(*) as pieces
from {{ ref('fct_purchases') }}
group by article_id, sales_channel_id, purchase_date, week_start, price
