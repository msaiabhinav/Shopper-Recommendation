-- features_customer_week has one row for a customer and a week that is predicted, never two.
-- The customer and the week together are the key of the table.
--
-- This check returns every pair of customer and week that appears more than once, and every
-- row without a customer or without a week.
select
    customer_key,
    week_start,
    count(*) as n_rows
from {{ ref('features_customer_week') }}
group by customer_key, week_start
having count(*) > 1
    or customer_key is null
    or week_start is null
