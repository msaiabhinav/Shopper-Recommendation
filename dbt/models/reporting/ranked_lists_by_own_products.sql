-- Stage 4, step 4.2: for whom the three lists work, by how much is known of the buyer.
--
-- The buyers of the 12 judging weeks are sorted as in step 4.1: by how many places of their
-- "Buy again" list hold products that they bought in the 52 weeks before the week. One row
-- per list and number: 3 times 13.
--
--   list_order, list_name                  1 Best-sellers, 2 Buy again, 3 Ranked list
--   own_products_on_the_list               0 to 12. 0 is a buyer who did not buy in the
--                                          52 weeks before. 12 is a buyer with twelve or
--                                          more own products.
--   customer_weeks                         the buyers with that number, added up over the
--                                          weeks
--   share_of_customer_weeks                them as a share of all buyers of the weeks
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
-- All three lists sort the buyers by the same number, so they can be set next to each
-- other for the same buyers. For a buyer with 0 the ranked list can only pick among the
-- best-sellers of the week: it holds the same products as the best-seller list, in the
-- order of the model. So in the rows with 0 the two lists have the same hits, and only the
-- measure of the competition, which looks at the order, can differ.
--
-- A count of 1 to 9 customer-weeks is left empty, and so is every figure that rests on it.
with own_products as (
    -- int_own_products has one row for every product a buyer bought before.
    select
        customer_key,
        week_start,
        count(*) as own_products
    from {{ ref('int_own_products') }}
    group by customer_key, week_start
),

with_the_number as (
    select
        results.list_order,
        least(coalesce(own_products.own_products, 0), {{ var('list_places') }})
            as own_products_on_the_list,
        results.bought_products,
        results.products_found,
        results.average_precision_parts
    from {{ ref('int_ranked_list_results') }} as results
    left join own_products
        on results.customer_key = own_products.customer_key
        and results.week_start = own_products.week_start
),

counted as (
    select
        list_order,
        own_products_on_the_list,
        count(*) as customer_weeks,
        sum(case when products_found > 0 then 1 else 0 end) as customer_weeks_with_a_hit,
        sum(bought_products) as bought_products,
        sum(products_found) as bought_products_on_the_list,
        sum(average_precision_parts) as average_precision_parts
    from with_the_number
    group by list_order, own_products_on_the_list
),

three_lists as (
    {{ all_ranked_lists() }}
),

all_numbers as (
    {{ whole_numbers(0, var('list_places'), 'own_products_on_the_list') }}
),

-- Every list and number has a row, also a number that no buyer has.
complete as (
    select
        three_lists.list_order,
        all_numbers.own_products_on_the_list,
        coalesce(counted.customer_weeks, 0) as customer_weeks,
        coalesce(counted.customer_weeks_with_a_hit, 0) as customer_weeks_with_a_hit,
        coalesce(counted.bought_products, 0) as bought_products,
        coalesce(counted.bought_products_on_the_list, 0) as bought_products_on_the_list,
        coalesce(counted.average_precision_parts, 0) as average_precision_parts
    from three_lists
    cross join all_numbers
    left join counted
        on three_lists.list_order = counted.list_order
        and all_numbers.own_products_on_the_list = counted.own_products_on_the_list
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
    own_products_on_the_list,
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
