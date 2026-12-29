-- Step 5.1, the final list by "how much we know": on how many pieces the second part of
-- the discount score rests, for the customers of the list for the week from 23 Sep 2020.
--
-- Part 2 of the score is a share of the pieces that a customer bought in the 52 weeks
-- before the week. A share of two pieces says little. So the list tells its reader how
-- much is known about a customer:
--
--   1   high     10 pieces or more
--   2   medium   4 to 9 pieces
--   3   low      1 to 3 pieces
--
--   knowledge_order, how_much_we_know   the level
--   customers                           how many customers of the list are at that level
--   share_of_customers                  that number as a share of all customers of the list
--   customers_with_a_yes                how many of them have the answer "give a discount"
--   share_with_a_yes                    that number as a share of the customers of the level
--
-- A count of 1 to 9 customers is not shown, and neither is a share that is built on one.

with three_levels as (
    {{ all_levels_of_knowledge() }}
),

counted as (
    select
        knowledge_order,
        count(*) as customers,
        sum(case when is_yes then 1 else 0 end) as customers_with_a_yes
    from {{ ref('final_list') }}
    group by knowledge_order
),

complete as (
    select
        three_levels.knowledge_order,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_with_a_yes, 0) as customers_with_a_yes
    from three_levels
    left join counted
        on three_levels.knowledge_order = counted.knowledge_order
),

with_the_rule as (
    select
        complete.*,
        sum(customers) over () as customers_of_the_list,
        {{ count_may_be_shown('customers') }} as the_level_is_shown,
        {{ count_may_be_shown('customers_with_a_yes') }} as the_yes_are_shown
    from complete
)

select
    knowledge_order,
    {{ knowledge_name('knowledge_order') }} as how_much_we_know,
    case when the_level_is_shown then customers end as customers,
    case when the_level_is_shown then customers / nullif(customers_of_the_list, 0) end
        as share_of_customers,
    case when the_level_is_shown and the_yes_are_shown then customers_with_a_yes end
        as customers_with_a_yes,
    case
        when the_level_is_shown and the_yes_are_shown
            then customers_with_a_yes / nullif(customers, 0)
    end as share_with_a_yes
from with_the_rule
