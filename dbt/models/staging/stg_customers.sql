-- The customers with proper types and a short key. One row is one customer.
--
-- What changes against the raw table:
--
--   customer_key            New. The id in the file is a code of 64 characters. Here every
--                           customer also gets a number: 1, 2, 3 and so on, counted in the
--                           order of the ids. The other tables use the number. It is far
--                           smaller than a text of 64 characters, and quicker to compare.
--   fn_flag, active_flag    In the file the value is 1.0 or missing. Here it is true or false.
--   fashion_news_frequency  Written in capitals, so that "None" and "NONE" are one value.
--   age                     A whole number instead of text.
--   postal_code_key         The postal code is a code of 64 characters as well. It becomes a
--                           number: customers with the same postal code get the same number.
--
-- A value that is missing in the file stays missing (NULL) here. Nothing is filled in.
select
    row_number() over (order by customer_id) as customer_key,
    customer_id,
    coalesce(FN = '1.0', false) as fn_flag,
    coalesce(Active = '1.0', false) as active_flag,
    club_member_status,
    upper(fashion_news_frequency) as fashion_news_frequency,
    cast(age as int64) as age,
    dense_rank() over (order by postal_code) as postal_code_key
from {{ source('raw', 'customers') }}
