-- dim_customers holds exactly the customers of the raw table, with the same values.
--
-- Every customer of the raw table is matched with the clean table by the long id. A customer
-- is returned when it is on one side only, or when a value of the clean table does not lead
-- back to the value in the file:
--
--   fn_flag, active_flag     true must be 1.0 in the file, false must be missing there
--   club_member_status       the same text
--   fashion_news_frequency   the text of the file in capitals
--   age                      the same number
--
-- "is distinct from" compares like "!=", and also sees a difference when one side is missing.
--
-- The check passes when nothing is returned.
select
    raw_customers.customer_id as id_in_the_raw_table,
    clean_customers.customer_id as id_in_the_clean_table
from {{ source('raw', 'customers') }} as raw_customers
full outer join {{ ref('dim_customers') }} as clean_customers
    on raw_customers.customer_id = clean_customers.customer_id
where raw_customers.customer_id is null
    or clean_customers.customer_id is null
    or (case when clean_customers.fn_flag then '1.0' end) is distinct from raw_customers.FN
    or (case when clean_customers.active_flag then '1.0' end)
    is distinct from raw_customers.Active
    or clean_customers.club_member_status is distinct from raw_customers.club_member_status
    or clean_customers.fashion_news_frequency
    is distinct from upper(raw_customers.fashion_news_frequency)
    or cast(clean_customers.age as string) is distinct from raw_customers.age
