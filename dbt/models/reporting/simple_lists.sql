-- Stage 4, step 4.1: the two simple lists over all 40 weeks together, and the list to beat.
--
-- One row per list: 1 Best-sellers, 2 Buy again. Each figure adds up the weeks of
-- simple_lists_weekly, so a customer who bought in three of the weeks counts three times.
-- Such a pair of a customer and a week is called a customer-week here.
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
--   weeks_ahead                            in how many of the weeks more buyers had a hit
--                                          on this list than on the other one
--   is_the_list_to_beat                    true for the simple list that a later list has
--                                          to beat
--
-- The list to beat, by the rule that was written down before any list was tried: the list
-- with more customer-weeks with a hit. Both lists are tried on the same customer-weeks, so
-- that is also the list with the higher share. If the two are level, it is the best-seller
-- list, because it is the simpler one. The rule compares whole numbers.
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
    from {{ ref('int_list_results') }}
    group by week_start, list_order
),

-- In how many weeks a list found more buyers than the other one.
ahead as (
    select
        this_list.list_order,
        sum(
            case
                when this_list.customers_with_a_hit > other_list.customers_with_a_hit then 1
                else 0
            end
        ) as weeks_ahead
    from by_week as this_list
    inner join by_week as other_list
        on this_list.week_start = other_list.week_start
        and this_list.list_order <> other_list.list_order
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

both_lists as (
    {{ all_lists() }}
),

how_many_weeks as (
    select count(*) as weeks
    from {{ ref('int_list_weeks') }}
),

-- Each list has a row, also if nobody bought in any week.
complete as (
    select
        both_lists.list_order,
        how_many_weeks.weeks,
        coalesce(counted.customer_weeks, 0) as customer_weeks,
        coalesce(counted.customer_weeks_with_a_hit, 0) as customer_weeks_with_a_hit,
        coalesce(counted.bought_products, 0) as bought_products,
        coalesce(counted.bought_products_on_the_list, 0) as bought_products_on_the_list,
        coalesce(counted.average_precision_parts, 0) as average_precision_parts,
        coalesce(ahead.weeks_ahead, 0) as weeks_ahead
    from both_lists
    cross join how_many_weeks
    left join counted
        on both_lists.list_order = counted.list_order
    left join ahead
        on both_lists.list_order = ahead.list_order
),

-- The rule that names the list to beat: the most customer-weeks with a hit, and among
-- lists that are level the one with the lower number, which is the best-seller list.
with_the_rule as (
    select
        complete.*,
        row_number() over (order by customer_weeks_with_a_hit desc, list_order) = 1
            as is_the_list_to_beat,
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
    {{ list_name('list_order') }} as list_name,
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
    weeks_ahead,
    is_the_list_to_beat
from with_the_rule
