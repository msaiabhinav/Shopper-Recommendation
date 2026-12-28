-- Stage 4, step 4.3: for which customers the three lists work on the live weeks, by the
-- customer groups of step 2B.1.
--
-- Step 2B.1 sorted every customer into one of eight groups, as the retailer would have
-- seen them on 1 Jul 2020, the first day of the first live week (dim_customer_groups). That
-- day is the cut-off date of the groups: a group says nothing about what the customer did
-- in a live week. This table sorts the buyers of the 12 live weeks by that group and counts
-- what each list found for them. One row per list and group: 3 times 8.
--
--   list_order, list_name                  1 Best-sellers, 2 Buy again, 3 Ranked list
--   group_order, customer_group            the group of step 2B.1, from "Frequent" to "No
--                                          purchase yet"
--   customer_weeks                         the buyers of that group, added up over the
--                                          live weeks
--   share_of_customer_weeks                them as a share of all buyers of the live weeks
--   customer_weeks_with_a_hit              how many of them bought at least one product
--                                          that stood on their list
--   share_of_customer_weeks_with_a_hit     the second divided by customer_weeks
--   bought_products                        the different products that they bought in
--                                          their week, added up
--   bought_products_on_the_list            how many of those stood on the buyer's list
--   share_of_bought_products_on_the_list   the second divided by the first
--   map_at_12                              the measure of the Kaggle competition for these
--                                          customer-weeks (int_list_results explains it)
--
-- The group is the one of the day before the live weeks began, for all 12 weeks. A customer
-- who was "Gone" on that day and bought in two live weeks counts twice under "Gone", though
-- by the second of those weeks they had bought again. "No purchase yet" holds the customers
-- whose first purchase in the data lies in a live week.
--
-- A count of 1 to 9 customer-weeks is left empty, and so is every figure that rests on it.
with with_the_group as (
    select
        results.list_order,
        customer_groups.group_order,
        results.bought_products,
        results.products_found,
        results.average_precision_parts
    from {{ ref('int_judged_list_results') }} as results
    inner join {{ ref('dim_customer_groups') }} as customer_groups
        on results.customer_key = customer_groups.customer_key
),

counted as (
    select
        list_order,
        group_order,
        count(*) as customer_weeks,
        sum(case when products_found > 0 then 1 else 0 end) as customer_weeks_with_a_hit,
        sum(bought_products) as bought_products,
        sum(products_found) as bought_products_on_the_list,
        sum(average_precision_parts) as average_precision_parts
    from with_the_group
    group by list_order, group_order
),

three_lists as (
    {{ all_ranked_lists() }}
),

all_groups as (
    {{ all_customer_groups() }}
),

-- Every list and group has a row, also a group of which nobody bought in a live week.
complete as (
    select
        three_lists.list_order,
        all_groups.group_order,
        coalesce(counted.customer_weeks, 0) as customer_weeks,
        coalesce(counted.customer_weeks_with_a_hit, 0) as customer_weeks_with_a_hit,
        coalesce(counted.bought_products, 0) as bought_products,
        coalesce(counted.bought_products_on_the_list, 0) as bought_products_on_the_list,
        coalesce(counted.average_precision_parts, 0) as average_precision_parts
    from three_lists
    cross join all_groups
    left join counted
        on three_lists.list_order = counted.list_order
        and all_groups.group_order = counted.group_order
),

with_the_rule as (
    select
        complete.*,
        sum(customer_weeks) over (partition by list_order) as all_customer_weeks,
        customer_weeks = 0 or customer_weeks >= {{ var('smallest_group') }}
            as buyers_are_shown,
        (customer_weeks = 0 or customer_weeks >= {{ var('smallest_group') }})
        and (
            customer_weeks_with_a_hit = 0
            or customer_weeks_with_a_hit >= {{ var('smallest_group') }}
        ) as hits_are_shown
    from complete
)

select
    list_order,
    {{ ranked_list_name('list_order') }} as list_name,
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    case when buyers_are_shown then customer_weeks end as customer_weeks,
    case when buyers_are_shown then customer_weeks / nullif(all_customer_weeks, 0) end
        as share_of_customer_weeks,
    case when hits_are_shown then customer_weeks_with_a_hit end as customer_weeks_with_a_hit,
    case
        when hits_are_shown then customer_weeks_with_a_hit / nullif(customer_weeks, 0)
    end as share_of_customer_weeks_with_a_hit,
    case when buyers_are_shown then bought_products end as bought_products,
    case when hits_are_shown then bought_products_on_the_list end
        as bought_products_on_the_list,
    case
        when hits_are_shown then bought_products_on_the_list / nullif(bought_products, 0)
    end as share_of_bought_products_on_the_list,
    case
        when hits_are_shown
            then
                average_precision_parts
                / ({{ var('precision_scale') }} * {{ var('precision_scale') }})
                / nullif(customer_weeks, 0)
    end as map_at_12
from with_the_rule
