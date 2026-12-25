-- Every age in the file is a whole number from 16 to 99, or it is missing. This check returns
-- the customers with an age outside that range. A value like 0 or 150 would mean that the age
-- column was filled with something else.
select customer_key
from {{ ref('dim_customers') }}
where age < 16
    or age > 99
