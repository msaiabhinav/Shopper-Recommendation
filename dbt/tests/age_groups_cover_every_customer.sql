-- customers_by_age_group sorts every customer into an age group, or into "Age not known".
-- This check returns a row for everything that cannot be right:
--
--   the groups together are not exactly the customers of the customer table
--   their buyers, pieces and spend are not those of the customer-weeks
--   a group has more buyers than customers
with all_customers as (
    select count(*) as customers
    from {{ ref('dim_customers') }}
),

from_customer_weeks as (
    select
        count(distinct customer_key) as buying_customers,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
),

from_the_groups as (
    select
        sum(customers) as customers,
        sum(buying_customers) as buying_customers,
        sum(pieces) as pieces,
        sum(spend) as spend,
        sum(case when buying_customers > customers then 1 else 0 end)
            as groups_with_more_buyers_than_customers
    from {{ ref('customers_by_age_group') }}
)

select 'the age groups are not exactly the customers' as what_is_wrong
from from_the_groups
cross join all_customers
cross join from_customer_weeks
where from_the_groups.customers != all_customers.customers
    or from_the_groups.buying_customers != from_customer_weeks.buying_customers
    or from_the_groups.pieces != from_customer_weeks.pieces
    or abs(from_the_groups.spend - from_customer_weeks.spend)
    > 0.000000001 * from_customer_weeks.spend
    or from_the_groups.groups_with_more_buyers_than_customers != 0
