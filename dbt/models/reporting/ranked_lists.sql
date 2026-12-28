-- Stage 4, step 4.2: the ranked list next to the two simple lists, over all 12 weeks
-- together.
--
-- Step 4.2 makes a third list of twelve products for a customer and a week. It gathers
-- products from three sources, and a model puts them in order (src/retail/recommend). The
-- three lists are tried on the same buyers: the customers who bought in one of the 12
-- judging weeks, 8 Apr to 30 Jun 2020. One row per list: 1 Best-sellers, 2 Buy again,
-- 3 Ranked list. Each figure adds up the weeks of ranked_lists_weekly, so a customer who
-- bought in three of the weeks counts three times: a customer-week.
--
--   weeks                                  how many weeks the lists were tried on
--   customer_weeks                         the buyers of all those weeks added up
--   customer_weeks_with_a_hit              how many of them bought at least one product
--                                          that stood on their list
--   share_of_customer_weeks_with_a_hit     the second divided by the first: the main
--                                          measure of the step
--   bought_products                        the different products that the buyers bought
--                                          in their week, added up
--   bought_products_on_the_list            how many of those stood on the buyer's list
--   share_of_bought_products_on_the_list   the second divided by the first
--   map_at_12                              the measure of the Kaggle competition over all
--                                          customer-weeks (int_list_results explains it)
--   is_the_list_to_beat                    true for the simple list that step 4.1 named as
--                                          the list to beat (reporting.simple_lists)
--   weeks_ahead_of_the_list_to_beat        in how many of the weeks more buyers had a hit
--                                          on this list than on the list to beat. Empty
--                                          for the list to beat itself.
--
-- The figures of the two simple lists are those of step 4.1 for these 12 weeks. Step 4.1
-- tried them on 40 weeks, and these are the last 12 of them.
--
-- A count of 1 to 9 customer-weeks is left empty, and so is every figure that rests on it.
with by_week as (
    select
        week_start,
        list_order,
        count(*) as buying_customers,
        sum(case when products_found > 0 then 1 else 0 end) as customers_with_a_hit,
        sum(bought_products) as bought_products,
        sum(products_found) as bought_products_on_the_list,
        sum(average_precision_parts) as average_precision_parts
    from {{ ref('int_ranked_list_results') }}
    group by week_start, list_order
),

-- The simple list that step 4.1 named, over its 40 weeks.
the_list_to_beat as (
    select list_order
    from {{ ref('simple_lists') }}
    where is_the_list_to_beat
),

-- In how many weeks a list found more buyers than the list to beat.
ahead as (
    select
        this_list.list_order,
        sum(
            case
                when this_list.customers_with_a_hit > to_beat.customers_with_a_hit then 1
                else 0
            end
        ) as weeks_ahead
    from by_week as this_list
    cross join the_list_to_beat
    inner join by_week as to_beat
        on this_list.week_start = to_beat.week_start
        and the_list_to_beat.list_order = to_beat.list_order
    group by this_list.list_order
),

counted as (
    select
        list_order,
        sum(buying_customers) as customer_weeks,
        sum(customers_with_a_hit) as customer_weeks_with_a_hit,
        sum(bought_products) as bought_products,
        sum(bought_products_on_the_list) as bought_products_on_the_list,
        sum(average_precision_parts) as average_precision_parts
    from by_week
    group by list_order
),

three_lists as (
    {{ all_ranked_lists() }}
),

how_many_weeks as (
    select count(*) as weeks
    from {{ ref('int_ranked_list_weeks') }}
),

-- Each list has a row, also if nobody bought in any week.
complete as (
    select
        three_lists.list_order,
        how_many_weeks.weeks,
        coalesce(counted.customer_weeks, 0) as customer_weeks,
        coalesce(counted.customer_weeks_with_a_hit, 0) as customer_weeks_with_a_hit,
        coalesce(counted.bought_products, 0) as bought_products,
        coalesce(counted.bought_products_on_the_list, 0) as bought_products_on_the_list,
        coalesce(counted.average_precision_parts, 0) as average_precision_parts,
        coalesce(ahead.weeks_ahead, 0) as weeks_ahead,
        coalesce(three_lists.list_order = the_list_to_beat.list_order, false)
            as is_the_list_to_beat
    from three_lists
    cross join how_many_weeks
    left join the_list_to_beat
        on three_lists.list_order = the_list_to_beat.list_order
    left join counted
        on three_lists.list_order = counted.list_order
    left join ahead
        on three_lists.list_order = ahead.list_order
),

with_the_rule as (
    select
        complete.*,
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
    weeks,
    case when buyers_are_shown then customer_weeks end as customer_weeks,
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
    end as map_at_12,
    is_the_list_to_beat,
    case when not is_the_list_to_beat then weeks_ahead end as weeks_ahead_of_the_list_to_beat
from with_the_rule
