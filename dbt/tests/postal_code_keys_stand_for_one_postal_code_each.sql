-- postal_code_key is a number in place of the postal code. This check makes sure that the
-- number means the same as the code: two customers have the same number exactly when they have
-- the same postal code in the file.
--
-- It counts the different postal codes, the different numbers, and the different pairs of
-- both. If the numbers stand for the codes one to one, the three counts are equal. The check
-- returns a row when they are not.
with pairs as (
    select distinct
        raw_customers.postal_code,
        clean_customers.postal_code_key
    from {{ source('raw', 'customers') }} as raw_customers
    inner join {{ ref('dim_customers') }} as clean_customers
        on raw_customers.customer_id = clean_customers.customer_id
),

counted as (
    select
        count(*) as different_pairs,
        count(distinct postal_code) as different_postal_codes,
        count(distinct postal_code_key) as different_keys
    from pairs
)

select *
from counted
where different_pairs != different_postal_codes
    or different_pairs != different_keys
