-- Step 3.3: the answers of the discount score by customer group, in the week that starts on
-- the day of the groups.
--
-- One row per customer group of dim_customer_groups, eight in all. The groups are formed on
-- the day of the groups, 1 Jul 2020, which is the first day of the first live week. This
-- table counts the answers of that one week: in a later week the groups would be out of
-- date.
--
-- A customer has a score if they bought in the 52 weeks before the week. So every customer
-- of the groups Frequent, Regular, Occasional, New, Back and Slipping away has one, and
-- nobody in "Gone" or "No purchase yet" has.
--
--   scored_customers                       how many customers of the group have a score
--   yes_customers                          for how many of them the answer is yes ("give a
--                                          discount")
--   share_of_scored_customers_with_a_yes   the second divided by the first
--   share_of_yes_customers                 which part of all yes customers of the week the
--                                          group makes up
--
-- What is to be expected. A yes needs a customer who is unlikely to buy, and the customers
-- who buy seldom are in the groups further down. A very high score can belong to a customer
-- who is slipping away and would not come back for a lower price either. The page of the
-- step says so.
--
-- A count of 1 to 9 customers is left empty, together with the shares that rest on it (the
-- setting "smallest_group" in dbt_project.yml).
with all_groups as (
    {{ all_customer_groups() }}
),

scored as (
    select
        customer_key,
        is_yes
    from {{ ref('int_discount_customer_weeks') }}
    where week_start = {{ day_of_the_groups() }}
),

counted as (
    select
        grouped.group_order,
        sum(case when scored.customer_key is null then 0 else 1 end) as scored_customers,
        sum(case when scored.is_yes then 1 else 0 end) as yes_customers
    from {{ ref('dim_customer_groups') }} as grouped
    left join scored
        on grouped.customer_key = scored.customer_key
    group by grouped.group_order
),

-- Every group has a row, also one without a customer.
complete as (
    select
        all_groups.group_order,
        coalesce(counted.scored_customers, 0) as scored_customers,
        coalesce(counted.yes_customers, 0) as yes_customers
    from all_groups
    left join counted
        on all_groups.group_order = counted.group_order
),

with_the_rule as (
    select
        complete.*,
        sum(yes_customers) over () as yes_customers_of_the_week,
        {{ count_may_be_shown('scored_customers') }} as group_is_shown,
        {{ count_may_be_shown('yes_customers') }} as yes_is_shown
    from complete
)

select
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    case when group_is_shown then scored_customers end as scored_customers,
    case when group_is_shown and yes_is_shown then yes_customers end as yes_customers,
    case
        when group_is_shown and yes_is_shown
            then yes_customers / nullif(scored_customers, 0)
    end as share_of_scored_customers_with_a_yes,
    case
        when group_is_shown and yes_is_shown
            then yes_customers / nullif(yes_customers_of_the_week, 0)
    end as share_of_yes_customers
from with_the_rule
