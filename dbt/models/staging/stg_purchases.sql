-- The purchases with proper types and short keys. One row is one piece bought.
--
-- What changes against the raw table:
--
--   purchase_date      A real date instead of text.
--   customer_key       The customer's number from stg_customers, in place of the long id.
--   article_id         The product id as a number.
--   price              A number instead of text. It is a scaled number, not an amount in a
--                      currency.
--   sales_channel_id   1 or 2, as a number.
--
-- No row is dropped and none is added. Rows that are equal in every column are separate
-- purchases, so they all stay.
--
-- "left join" keeps a purchase even if its customer were missing from the customers table.
-- Its customer_key would then be empty, and a check on the clean table would fail. That is
-- wanted: a purchase must never disappear without anyone noticing.
select
    cast(purchases.t_dat as date) as purchase_date,
    customers.customer_key,
    cast(purchases.article_id as int64) as article_id,
    cast(purchases.price as float64) as price,
    cast(purchases.sales_channel_id as int64) as sales_channel_id
from {{ source('raw', 'transactions_train') }} as purchases
left join {{ ref('stg_customers') }} as customers
    on purchases.customer_id = customers.customer_id
