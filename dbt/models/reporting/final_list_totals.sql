-- Step 5.1, the final list in one row: how many customers stand on the list for the week
-- from 23 Sep 2020, and how many of them carry each mark.
--
-- The list itself is private (marts.fct_final_list). This table holds totals only.
--
--   week_start                     the week of the list
--   customers                      how many customers are on the list: everybody who
--                                  bought in the 52 weeks before the week
--   customers_in_top_tenth         how many stand in the top tenth of the order of the
--                                  purchase model. It is a tenth of the list by the rule,
--                                  so it says nothing about the customers.
--   customers_with_a_high_chance   how many have the word "high" for their chance of
--                                  buying: a part 1 below 50, the upper half of the order
--   share_with_a_high_chance       that number as a share of the customers of the list
--   customers_with_a_yes           how many have the discount answer "give a discount"
--   share_with_a_yes               that number as a share of the customers of the list
--   customers_to_look_up           how many the look-up page shows: the top tenth and the
--                                  customers with a yes (marts.look_up_customers)
--   products_on_the_lists          how many places of all lists hold a product
--   different_products             how many different products stand on at least one list
--
-- Nothing in this table can be checked against what happened: the week of the list lies
-- after the data. And the discount score behind the yes passed one of the two pass lines
-- of its test and missed the other (docs/discount_score.md).
--
-- A count of 1 to 9 customers is not shown, and neither is a share that is built on one.

with counted as (
    select
        week_start,
        count(*) as customers,
        sum(case when in_top_tenth then 1 else 0 end) as customers_in_top_tenth,
        sum(case when chance_of_buying = 'high' then 1 else 0 end)
            as customers_with_a_high_chance,
        sum(case when is_yes then 1 else 0 end) as customers_with_a_yes,
        sum(case when in_top_tenth or is_yes then 1 else 0 end) as customers_to_look_up,
        sum(products_on_the_list) as products_on_the_lists
    from {{ ref('final_list') }}
    group by week_start
),

on_the_lists as (
    select
        week_start,
        count(distinct article_id) as different_products
    from {{ ref('int_final_list_places') }}
    group by week_start
),

complete as (
    select
        weeks.week_start,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_in_top_tenth, 0) as customers_in_top_tenth,
        coalesce(counted.customers_with_a_high_chance, 0) as customers_with_a_high_chance,
        coalesce(counted.customers_with_a_yes, 0) as customers_with_a_yes,
        coalesce(counted.customers_to_look_up, 0) as customers_to_look_up,
        coalesce(counted.products_on_the_lists, 0) as products_on_the_lists,
        coalesce(on_the_lists.different_products, 0) as different_products
    from {{ ref('int_final_list_weeks') }} as weeks
    left join counted
        on weeks.week_start = counted.week_start
    left join on_the_lists
        on weeks.week_start = on_the_lists.week_start
),

with_the_rule as (
    select
        complete.*,
        {{ count_may_be_shown('customers') }} as the_list_is_shown,
        {{ count_may_be_shown('customers_in_top_tenth') }} as the_tenth_is_shown,
        {{ count_may_be_shown('customers_with_a_high_chance') }} as the_high_are_shown,
        {{ count_may_be_shown('customers_with_a_yes') }} as the_yes_are_shown,
        {{ count_may_be_shown('customers_to_look_up') }} as the_look_up_is_shown
    from complete
)

select
    week_start,
    case when the_list_is_shown then customers end as customers,
    case when the_list_is_shown and the_tenth_is_shown then customers_in_top_tenth end
        as customers_in_top_tenth,
    case when the_list_is_shown and the_high_are_shown then customers_with_a_high_chance end
        as customers_with_a_high_chance,
    case
        when the_list_is_shown and the_high_are_shown
            then customers_with_a_high_chance / nullif(customers, 0)
    end as share_with_a_high_chance,
    case when the_list_is_shown and the_yes_are_shown then customers_with_a_yes end
        as customers_with_a_yes,
    case
        when the_list_is_shown and the_yes_are_shown
            then customers_with_a_yes / nullif(customers, 0)
    end as share_with_a_yes,
    case when the_list_is_shown and the_look_up_is_shown then customers_to_look_up end
        as customers_to_look_up,
    case when the_list_is_shown then products_on_the_lists end as products_on_the_lists,
    case when the_list_is_shown then different_products end as different_products
from with_the_rule
