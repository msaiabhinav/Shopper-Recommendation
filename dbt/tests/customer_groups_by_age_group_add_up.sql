-- customer_groups_by_age_group says how many customers of each customer group are in each
-- age group. This check returns a row for everything that cannot be right:
--
--   the table does not have exactly one row for every pair of a customer group and an age
--   group, 8 times 9, under their own names
--   a count is not the customers of that pair, counted here once more with the age groups
--   written as a table of ages "from" and "to", or a count of 1 to 9 customers is shown
--   a share is not the count divided by the customers of the customer group
--   the customer groups of an age group do not add up to the customers of that age group in
--   customers_by_age_group, the table of question 7
--   the age groups of a customer group do not add up to the customers of that group in
--   customer_groups
--
-- The last two are asked only where every count is shown.
with all_groups as (
    {{ all_customer_groups() }}
),

-- The age groups of question 7, as the youngest and the oldest age of each.
age_groups as (
    select 1 as age_group_order, '16 to 19' as age_group, 0 as from_age, 19 as to_age
    union all
    select 2 as age_group_order, '20 to 24' as age_group, 20 as from_age, 24 as to_age
    union all
    select 3 as age_group_order, '25 to 29' as age_group, 25 as from_age, 29 as to_age
    union all
    select 4 as age_group_order, '30 to 39' as age_group, 30 as from_age, 39 as to_age
    union all
    select 5 as age_group_order, '40 to 49' as age_group, 40 as from_age, 49 as to_age
    union all
    select 6 as age_group_order, '50 to 59' as age_group, 50 as from_age, 59 as to_age
    union all
    select 7 as age_group_order, '60 to 69' as age_group, 60 as from_age, 69 as to_age
    union all
    select 8 as age_group_order, '70 and older' as age_group, 70 as from_age, 999 as to_age
    union all
    -- A customer whose age is not known is given the age -1 below.
    select 9 as age_group_order, 'Age not known' as age_group, -1 as from_age, -1 as to_age
),

counted as (
    select
        grouped.group_order,
        age_groups.age_group_order,
        count(*) as customers
    from {{ ref('dim_customer_groups') }} as grouped
    inner join {{ ref('dim_customers') }} as customers
        on grouped.customer_key = customers.customer_key
    inner join age_groups
        on coalesce(customers.age, -1) between age_groups.from_age and age_groups.to_age
    group by grouped.group_order, age_groups.age_group_order
),

sizes as (
    select
        group_order,
        count(*) as customers
    from {{ ref('dim_customer_groups') }}
    group by group_order
),

expected as (
    select
        all_groups.group_order,
        age_groups.age_group_order,
        age_groups.age_group,
        coalesce(counted.customers, 0) as customers,
        coalesce(sizes.customers, 0) as customers_of_the_group
    from all_groups
    cross join age_groups
    left join counted
        on all_groups.group_order = counted.group_order
        and age_groups.age_group_order = counted.age_group_order
    left join sizes
        on all_groups.group_order = sizes.group_order
),

found as (
    select
        group_order,
        age_group_order,
        count(*) as how_often,
        min(customer_group) as customer_group,
        min(age_group) as age_group,
        min(customers) as customers,
        min(share_of_group) as share_of_group
    from {{ ref('customer_groups_by_age_group') }}
    group by group_order, age_group_order
),

by_age_group as (
    select
        age_group_order,
        sum(case when customers is null then 1 else 0 end) as counts_not_shown,
        sum(customers) as customers
    from {{ ref('customer_groups_by_age_group') }}
    group by age_group_order
),

by_customer_group as (
    select
        group_order,
        sum(case when customers is null then 1 else 0 end) as counts_not_shown,
        sum(customers) as customers
    from {{ ref('customer_groups_by_age_group') }}
    group by group_order
)

select 'a pair of a customer group and an age group is missing, twice or wrong'
    as what_is_wrong
from expected
full outer join found
    on expected.group_order = found.group_order
    and expected.age_group_order = found.age_group_order
where expected.group_order is null
    or found.group_order is null
    or found.how_often != 1
    or found.customer_group is null
    or found.customer_group != {{ customer_group_name('expected.group_order') }}
    or found.age_group is null
    or found.age_group != expected.age_group
    -- A count of nobody, or of at least the smallest group, is shown as it is.
    or (
        (expected.customers = 0 or expected.customers >= {{ var('smallest_group') }})
        and (found.customers is null or found.customers != expected.customers)
    )
    or (
        expected.customers >= {{ var('smallest_group') }}
        and (
            found.share_of_group is null
            or abs(
                found.share_of_group
                - expected.customers / nullif(expected.customers_of_the_group, 0)
            ) > 0.000000001
        )
    )
    -- A count of 1 to 9 customers is left empty, and so is its share.
    or (
        expected.customers > 0
        and expected.customers < {{ var('smallest_group') }}
        and (found.customers is not null or found.share_of_group is not null)
    )

union all

select 'the customer groups of an age group do not add up to its customers' as what_is_wrong
from by_age_group
left join {{ ref('customers_by_age_group') }} as question_7
    on by_age_group.age_group_order = question_7.age_group_order
-- An age group without any customer has no row in the table of question 7.
where by_age_group.counts_not_shown = 0
    and by_age_group.customers != coalesce(question_7.customers, 0)

union all

select 'the age groups of a customer group do not add up to its customers' as what_is_wrong
from by_customer_group
left join {{ ref('customer_groups') }} as all_of_them
    on by_customer_group.group_order = all_of_them.group_order
where by_customer_group.counts_not_shown = 0
    and all_of_them.customers is not null
    and by_customer_group.customers != all_of_them.customers
