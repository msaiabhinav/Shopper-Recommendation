-- Every customer of the customer file is in exactly one customer group, and the result table
-- customer_groups says how many are in each. This check returns a row for everything that
-- cannot be right:
--
--   dim_customer_groups does not have exactly one row for every customer of dim_customers
--   customer_groups does not have exactly the eight groups, each once, under its own name
--   a group's customers in customer_groups are not the rows of the group in
--   dim_customer_groups, or a count of 1 to 9 customers is shown
--   a group's share of the customers is not its customers divided by all customers
with all_customers as (
    select count(*) as customers
    from {{ ref('dim_customers') }}
),

in_groups as (
    select
        count(*) as how_many_rows,
        count(distinct customer_key) as customers
    from {{ ref('dim_customer_groups') }}
),

counted as (
    select
        group_order,
        count(*) as customers
    from {{ ref('dim_customer_groups') }}
    group by group_order
),

all_groups as (
    {{ all_customer_groups() }}
),

expected as (
    select
        all_groups.group_order,
        coalesce(counted.customers, 0) as customers
    from all_groups
    left join counted
        on all_groups.group_order = counted.group_order
),

found as (
    select
        group_order,
        count(*) as how_often,
        min(customer_group) as customer_group,
        min(customers) as customers,
        min(share_of_customers) as share_of_customers
    from {{ ref('customer_groups') }}
    group by group_order
)

select 'the table of customers with their group does not hold every customer once'
    as what_is_wrong
from in_groups
cross join all_customers
where in_groups.how_many_rows != all_customers.customers
    or in_groups.customers != all_customers.customers

union all

select 'a group is missing, is there twice, has a wrong name or a wrong count'
    as what_is_wrong
from expected
full outer join found
    on expected.group_order = found.group_order
cross join all_customers
where expected.group_order is null
    or found.group_order is null
    or found.how_often != 1
    or found.customer_group is null
    or found.customer_group != {{ customer_group_name('expected.group_order') }}
    -- A count of nobody, or of at least the smallest group, is shown as it is.
    or (
        (expected.customers = 0 or expected.customers >= {{ var('smallest_group') }})
        and (
            found.customers is null
            or found.customers != expected.customers
            or found.share_of_customers is null
            or abs(
                found.share_of_customers
                - expected.customers / nullif(all_customers.customers, 0)
            ) > 0.000000001
        )
    )
    -- A count of 1 to 9 customers is left empty, and so is its share.
    or (
        expected.customers > 0
        and expected.customers < {{ var('smallest_group') }}
        and (found.customers is not null or found.share_of_customers is not null)
    )
