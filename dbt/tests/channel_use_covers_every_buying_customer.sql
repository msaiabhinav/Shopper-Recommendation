-- customers_by_channel_use sorts every customer who bought into one of three groups. This
-- check returns a row if the groups together are not exactly the customers who bought:
-- the same number of customers, the same shopping days, the same pieces and the same spend
-- as in the customer-weeks.
with from_customer_weeks as (
    select
        count(distinct customer_key) as customers,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
),

from_the_groups as (
    select
        sum(customers) as customers,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('customers_by_channel_use') }}
)

select 'the groups are not exactly the customers who bought' as what_is_wrong
from from_customer_weeks
cross join from_the_groups
where from_customer_weeks.customers != from_the_groups.customers
    or from_customer_weeks.shopping_days != from_the_groups.shopping_days
    or from_customer_weeks.pieces != from_the_groups.pieces
    or abs(from_customer_weeks.spend - from_the_groups.spend)
    > 0.000000001 * from_customer_weeks.spend
