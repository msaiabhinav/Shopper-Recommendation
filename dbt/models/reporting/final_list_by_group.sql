-- Step 5.1, the final list by customer group: how many customers of each group stand on
-- the list for the week from 23 Sep 2020, and how many of them have the discount answer
-- "give a discount".
--
-- The group is the one that the rules of step 2B.1 give on 23 Sep 2020, the first day of
-- the week of the list (dim_customer_moves, the later day). One row for each of the eight
-- groups. "Gone" and "No purchase yet" have nobody on the list, by the rules: a customer
-- of the list bought in the 52 weeks before.
--
--   group_order, customer_group   the group
--   customers                     how many customers of the group are on the list
--   share_of_customers            that number as a share of all customers of the list
--   customers_with_a_yes          how many of them have the answer "give a discount"
--   share_with_a_yes              that number as a share of the customers of the group
--
-- The discount score behind the yes passed one of the two pass lines of its test and
-- missed the other (docs/discount_score.md). A yes is a hint for a person to look at a
-- customer, and no finding that a discount is needed.
--
-- A count of 1 to 9 customers is not shown, and neither is a share that is built on one.

with all_of_them as (
    {{ all_customer_groups() }}
),

counted as (
    select
        group_order,
        count(*) as customers,
        sum(case when is_yes then 1 else 0 end) as customers_with_a_yes
    from {{ ref('final_list') }}
    group by group_order
),

complete as (
    select
        all_of_them.group_order,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_with_a_yes, 0) as customers_with_a_yes
    from all_of_them
    left join counted
        on all_of_them.group_order = counted.group_order
),

with_the_rule as (
    select
        complete.*,
        sum(customers) over () as customers_of_the_list,
        {{ count_may_be_shown('customers') }} as the_group_is_shown,
        {{ count_may_be_shown('customers_with_a_yes') }} as the_yes_are_shown
    from complete
)

select
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    case when the_group_is_shown then customers end as customers,
    case when the_group_is_shown then customers / nullif(customers_of_the_list, 0) end
        as share_of_customers,
    case when the_group_is_shown and the_yes_are_shown then customers_with_a_yes end
        as customers_with_a_yes,
    case
        when the_group_is_shown and the_yes_are_shown
            then customers_with_a_yes / nullif(customers, 0)
    end as share_with_a_yes
from with_the_rule
