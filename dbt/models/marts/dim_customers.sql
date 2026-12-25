-- One row per customer: who they are, as far as the file says.
--
-- This is the only clean table that still holds the long customer id from the file. Every
-- other table uses the short number, customer_key. So a customer can always be traced back to
-- the raw data, through this table and nowhere else.
--
-- The table says nothing about what a customer bought. That is in fct_purchases and
-- fct_customer_week. Keeping it apart matters later: a model may only use what was known
-- before its cut-off date, and a total over all purchases would give away the future.
select
    customer_key,
    customer_id,
    fn_flag,
    active_flag,
    club_member_status,
    fashion_news_frequency,
    age,
    postal_code_key
from {{ ref('stg_customers') }}
