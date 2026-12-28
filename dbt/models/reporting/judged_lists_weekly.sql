-- Stage 4, step 4.3: what the three lists found on the live weeks, week by week.
--
-- One row per live week and per list: 12 weeks times three. The lists are made by the
-- rules of steps 4.1 and 4.2, for weeks on which no list had been tried before. A list is
-- made from purchases before the first day of the week, and then compared with what the
-- customer bought in the week.
--
--   week_start, last_day                   the week, from Wednesday to Tuesday
--   list_order, list_name                  1 Best-sellers, 2 Buy again, 3 Ranked list
--   buying_customers                       how many customers bought in the week. A list
--                                          can only be tried on them.
--   customers_with_a_hit                   how many of them bought at least one product
--                                          that stood on their list
--   share_of_customers_with_a_hit          the second divided by the first: the main
--                                          measure of the step
--   bought_products                        the different products that the buyers bought
--                                          in the week, added up over the buyers
--   bought_products_on_the_list            how many of those stood on the buyer's list
--   share_of_bought_products_on_the_list   the second divided by the first
--   map_at_12                              the measure of the Kaggle competition, "mean
--                                          average precision at 12" (int_list_results
--                                          explains it)
--
-- The columns are those of ranked_lists_weekly, so the judgement can be set next to the
-- first look of step 4.2.
--
-- A count of 1 to 9 customers is left empty, and so is every figure that rests on it.
with counted as (
    select
        week_start,
        list_order,
        count(*) as buying_customers,
        sum(case when products_found > 0 then 1 else 0 end) as customers_with_a_hit,
        sum(bought_products) as bought_products,
        sum(products_found) as bought_products_on_the_list,
        sum(average_precision_parts) as average_precision_parts
    from {{ ref('int_judged_list_results') }}
    group by week_start, list_order
),

three_lists as (
    {{ all_ranked_lists() }}
),

-- Every week and list has a row, also a week in which nobody bought.
complete as (
    select
        list_weeks.week_start,
        three_lists.list_order,
        coalesce(counted.buying_customers, 0) as buying_customers,
        coalesce(counted.customers_with_a_hit, 0) as customers_with_a_hit,
        coalesce(counted.bought_products, 0) as bought_products,
        coalesce(counted.bought_products_on_the_list, 0) as bought_products_on_the_list,
        coalesce(counted.average_precision_parts, 0) as average_precision_parts
    from {{ ref('int_judged_list_weeks') }} as list_weeks
    cross join three_lists
    left join counted
        on list_weeks.week_start = counted.week_start
        and three_lists.list_order = counted.list_order
),

with_the_rule as (
    select
        complete.*,
        buying_customers = 0 or buying_customers >= {{ var('smallest_group') }}
            as buyers_are_shown,
        (buying_customers = 0 or buying_customers >= {{ var('smallest_group') }})
        and (customers_with_a_hit = 0 or customers_with_a_hit >= {{ var('smallest_group') }})
            as hits_are_shown
    from complete
)

select
    week_start,
    week_start + 6 as last_day,
    list_order,
    {{ ranked_list_name('list_order') }} as list_name,
    case when buyers_are_shown then buying_customers end as buying_customers,
    case when hits_are_shown then customers_with_a_hit end as customers_with_a_hit,
    case when hits_are_shown then customers_with_a_hit / nullif(buying_customers, 0) end
        as share_of_customers_with_a_hit,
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
                / nullif(buying_customers, 0)
    end as map_at_12
from with_the_rule
