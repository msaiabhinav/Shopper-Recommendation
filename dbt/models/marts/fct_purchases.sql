-- One row per piece bought: the day, the week, the customer, the product, the price and the
-- sales channel.
--
-- It has exactly as many rows as the raw purchases. Rows that are equal in every column are
-- separate purchases of the same product, so they all stay. That is also why this table has
-- no key of its own: the data has no order number and no line number.
--
-- week_start is the Wednesday that starts the week of the purchase. macros/week_start.sql
-- explains how the weeks are counted and why they run from Wednesday to Tuesday.
select
    purchase_date,
    {{ week_start('purchase_date') }} as week_start,
    customer_key,
    article_id,
    price,
    sales_channel_id
from {{ ref('stg_purchases') }}
