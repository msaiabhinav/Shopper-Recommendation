-- Every customer of the customer file is in the table of moves exactly once: they were in
-- one group on the earlier day and are in one group on the later day. The result table
-- customer_moves says how many customers are in each pair of groups. This check returns a
-- row for everything that cannot be right:
--
--   dim_customer_moves does not have exactly one row for every customer of dim_customers
--   customer_moves does not have exactly the 6 times 8 pairs, each once, under their names
--   the customers of a pair are not the rows of the pair in dim_customer_moves, or a count
--   of 1 to 9 customers is shown
--   the customers of an earlier group or of a later group are not the rows of that group,
--   or a share is not the count divided by the customers of the group
--   a pair that cannot happen has a customer: somebody who bought in year 1 cannot be "New"
--   or in "No purchase yet" a year later
with all_customers as (
    select count(*) as customers
    from {{ ref('dim_customers') }}
),

in_the_table as (
    select
        count(*) as how_many_rows,
        count(distinct customer_key) as customers
    from {{ ref('dim_customer_moves') }}
),

counted as (
    select
        earlier_group_order,
        later_group_order,
        count(*) as customers
    from {{ ref('dim_customer_moves') }}
    group by earlier_group_order, later_group_order
),

earlier_sizes as (
    select
        earlier_group_order,
        count(*) as customers
    from {{ ref('dim_customer_moves') }}
    group by earlier_group_order
),

later_sizes as (
    select
        later_group_order,
        count(*) as customers
    from {{ ref('dim_customer_moves') }}
    group by later_group_order
),

earlier_groups as (
    {{ earlier_customer_groups() }}
),

later_groups as (
    {{ all_customer_groups() }}
),

expected as (
    select
        earlier_groups.group_order as earlier_group_order,
        later_groups.group_order as later_group_order,
        coalesce(counted.customers, 0) as customers,
        coalesce(earlier_sizes.customers, 0) as customers_of_the_earlier_group,
        coalesce(later_sizes.customers, 0) as customers_of_the_later_group
    from earlier_groups
    cross join later_groups
    left join counted
        on earlier_groups.group_order = counted.earlier_group_order
        and later_groups.group_order = counted.later_group_order
    left join earlier_sizes
        on earlier_groups.group_order = earlier_sizes.earlier_group_order
    left join later_sizes
        on later_groups.group_order = later_sizes.later_group_order
),

found as (
    select
        earlier_group_order,
        later_group_order,
        count(*) as how_often,
        min(earlier_group) as earlier_group,
        min(later_group) as later_group,
        min(customers) as customers,
        min(customers_of_the_earlier_group) as customers_of_the_earlier_group,
        min(share_of_the_earlier_group) as share_of_the_earlier_group,
        min(customers_of_the_later_group) as customers_of_the_later_group,
        min(share_of_the_later_group) as share_of_the_later_group
    from {{ ref('customer_moves') }}
    group by earlier_group_order, later_group_order
),

compared as (
    select
        expected.earlier_group_order,
        expected.later_group_order,
        expected.customers,
        expected.customers_of_the_earlier_group,
        expected.customers_of_the_later_group,
        -- A count of nobody, or of at least the smallest group, is shown as it is.
        expected.customers = 0 or expected.customers >= {{ var('smallest_group') }}
            as count_is_shown,
        expected.customers_of_the_earlier_group = 0
        or expected.customers_of_the_earlier_group >= {{ var('smallest_group') }}
            as earlier_group_is_shown,
        expected.customers_of_the_later_group = 0
        or expected.customers_of_the_later_group >= {{ var('smallest_group') }}
            as later_group_is_shown,
        found.earlier_group_order as found_earlier_group_order,
        found.how_often,
        found.earlier_group as found_earlier_group,
        found.later_group as found_later_group,
        found.customers as found_customers,
        found.customers_of_the_earlier_group as found_customers_of_the_earlier_group,
        found.share_of_the_earlier_group as found_share_of_the_earlier_group,
        found.customers_of_the_later_group as found_customers_of_the_later_group,
        found.share_of_the_later_group as found_share_of_the_later_group
    from expected
    left join found
        on expected.earlier_group_order = found.earlier_group_order
        and expected.later_group_order = found.later_group_order
)

select 'the table of customers with their two groups does not hold every customer once'
    as what_is_wrong
from in_the_table
cross join all_customers
where in_the_table.how_many_rows != all_customers.customers
    or in_the_table.customers != all_customers.customers

union all

select 'the table of moves has a pair that is not a pair of an earlier and a later group'
    as what_is_wrong
from found
left join expected
    on found.earlier_group_order = expected.earlier_group_order
    and found.later_group_order = expected.later_group_order
where expected.earlier_group_order is null

union all

select 'a pair is missing, is there twice or has a wrong name' as what_is_wrong
from compared
where found_earlier_group_order is null
    or how_often != 1
    or found_earlier_group is null
    or found_earlier_group != {{ earlier_group_name('earlier_group_order') }}
    or found_later_group is null
    or found_later_group != {{ customer_group_name('later_group_order') }}

union all

select 'the customers of a pair or of a group are not the rows of dim_customer_moves'
    as what_is_wrong
from compared
where (count_is_shown and (found_customers is null or found_customers != customers))
    or (
        earlier_group_is_shown
        and (
            found_customers_of_the_earlier_group is null
            or found_customers_of_the_earlier_group != customers_of_the_earlier_group
        )
    )
    or (
        later_group_is_shown
        and (
            found_customers_of_the_later_group is null
            or found_customers_of_the_later_group != customers_of_the_later_group
        )
    )

union all

select 'a share is not the customers of the pair divided by the customers of the group'
    as what_is_wrong
from compared
where (
    count_is_shown
    and earlier_group_is_shown
    -- A group without any customer has no shares.
    and (
        (customers_of_the_earlier_group = 0 and found_share_of_the_earlier_group is not null)
        or (
            customers_of_the_earlier_group > 0
            and (
                found_share_of_the_earlier_group is null
                or abs(
                    found_share_of_the_earlier_group
                    - customers / nullif(customers_of_the_earlier_group, 0)
                ) > 0.000000001
            )
        )
    )
)
or (
    count_is_shown
    and later_group_is_shown
    and (
        (customers_of_the_later_group = 0 and found_share_of_the_later_group is not null)
        or (
            customers_of_the_later_group > 0
            and (
                found_share_of_the_later_group is null
                or abs(
                    found_share_of_the_later_group
                    - customers / nullif(customers_of_the_later_group, 0)
                ) > 0.000000001
            )
        )
    )
)

union all

select 'a figure about 1 to 9 customers is shown' as what_is_wrong
from compared
where (
    not count_is_shown
    and (
        found_customers is not null
        or found_share_of_the_earlier_group is not null
        or found_share_of_the_later_group is not null
    )
)
or (
    not earlier_group_is_shown
    and (
        found_customers_of_the_earlier_group is not null
        or found_share_of_the_earlier_group is not null
    )
)
or (
    not later_group_is_shown
    and (
        found_customers_of_the_later_group is not null
        or found_share_of_the_later_group is not null
    )
)

union all

select 'a customer who bought in year 1 is New or without a purchase a year later'
    as what_is_wrong
from expected
-- 7 is "Gone or No purchase yet" on the earlier day. On the later day 4 is "New" and 8 is
-- "No purchase yet".
where earlier_group_order != 7
    and later_group_order in (4, 8)
    and customers != 0
