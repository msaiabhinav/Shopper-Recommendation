-- Two tables sum up the three lists over all live weeks (step 4.3): judged_lists has one
-- row for each list, and judged_lists_by_own_products sorts the buyers by how many products
-- of their own stand on their "Buy again" list. This check counts their figures a second
-- time and returns a row for everything that cannot be right:
--
--   judged_lists does not have exactly one row for each list, or
--   judged_lists_by_own_products not one row for each list and each number from 0 to 12
--   the number of weeks is not the number of live weeks
--   a count of judged_lists is not the sum of the weeks of judged_lists_weekly
--   the list to beat is not the one that step 4.1 named (simple_lists), or the ranked list
--   is marked as the list to beat. The list to beat is not chosen anew on the live weeks.
--   "weeks ahead of the list to beat" is not the number of weeks in which the list had
--   more buyers with a hit than the list to beat, counted from the weekly table, or it is
--   filled for the list to beat itself
--   the buyers of a number of own products differ between the three lists, though all
--   three are tried on the same buyers
--   the buyers without an own product are not the buyers without a score that the replay
--   of step 2.3 counted for the live weeks (replay_weekly), or the buyers with one are not
--   its buyers with a score. A customer has a score for a week if they bought in the 52
--   weeks before it, and exactly those customers have a product of their own.
--   the rows of a list do not add up to its row in judged_lists
--   for the buyers without an own product the ranked list holds the best-sellers of the
--   week in another order, and still it has other hits than the best-seller list
--   a count of 1 to 9 customer-weeks is shown, a share is not one figure divided by the
--   other, or the measure of the competition is out of its bounds
--
-- A line is asked only where the counts that it compares are shown.
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

three_lists as (
    {{ all_ranked_lists() }}
),

all_numbers as (
    {{ whole_numbers(0, var('list_places'), 'own_products_on_the_list') }}
),

how_many_weeks as (
    select count(*) as weeks
    from list_weeks
),

weekly as (
    select
        week_start,
        list_order,
        buying_customers,
        customers_with_a_hit,
        bought_products,
        bought_products_on_the_list
    from {{ ref('judged_lists_weekly') }}
),

-- The weeks of each list added up. A sum is used only where no week of it is left empty.
from_the_weeks as (
    select
        list_order,
        sum(buying_customers) as customer_weeks,
        sum(bought_products) as bought_products,
        sum(case when buying_customers is null then 1 else 0 end) as buyers_not_shown,
        sum(customers_with_a_hit) as customer_weeks_with_a_hit,
        sum(bought_products_on_the_list) as bought_products_on_the_list,
        sum(case when customers_with_a_hit is null then 1 else 0 end) as hits_not_shown
    from weekly
    group by list_order
),

named_by_step_4_1 as (
    select list_order
    from {{ ref('simple_lists') }}
    where is_the_list_to_beat
),

-- In how many weeks a list had more buyers with a hit than the list to beat.
ahead as (
    select
        this_list.list_order,
        sum(
            case
                when this_list.customers_with_a_hit > to_beat.customers_with_a_hit then 1
                else 0
            end
        ) as weeks_ahead,
        sum(
            case
                when
                    this_list.customers_with_a_hit is null
                    or to_beat.customers_with_a_hit is null
                    then 1
                else 0
            end
        ) as not_shown
    from weekly as this_list
    cross join named_by_step_4_1
    inner join weekly as to_beat
        on this_list.week_start = to_beat.week_start
        and named_by_step_4_1.list_order = to_beat.list_order
    group by this_list.list_order
),

totals as (
    select
        list_order,
        list_name,
        weeks,
        customer_weeks,
        customer_weeks_with_a_hit,
        share_of_customer_weeks_with_a_hit,
        bought_products,
        bought_products_on_the_list,
        share_of_bought_products_on_the_list,
        map_at_12,
        is_the_list_to_beat,
        weeks_ahead_of_the_list_to_beat
    from {{ ref('judged_lists') }}
),

by_number as (
    select
        list_order,
        list_name,
        own_products_on_the_list,
        customer_weeks,
        share_of_customer_weeks,
        customer_weeks_with_a_hit,
        share_of_customer_weeks_with_a_hit,
        bought_products,
        bought_products_on_the_list,
        share_of_bought_products_on_the_list,
        map_at_12
    from {{ ref('judged_lists_by_own_products') }}
),

-- What the replay of step 2.3 counted for the same weeks: the buyers with a score and
-- without one. A customer has a score for a week if they bought in the 52 weeks before it.
from_the_replay as (
    select
        sum(replay_weekly.scored_customers_who_bought) as buyers_with_a_score,
        sum(replay_weekly.buying_customers_not_scored) as buyers_without_a_score
    from {{ ref('replay_weekly') }} as replay_weekly
    inner join list_weeks
        on replay_weekly.week_start = list_weeks.week_start
),

-- The rows of judged_lists_by_own_products added up for each list. A sum is used only
-- where no row of it is left empty.
added_up as (
    select
        list_order,
        sum(customer_weeks) as customer_weeks,
        sum(case when customer_weeks is null then 1 else 0 end) as buyers_not_shown,
        sum(case when own_products_on_the_list > 0 then customer_weeks else 0 end)
            as customer_weeks_with_own_products,
        sum(customer_weeks_with_a_hit) as customer_weeks_with_a_hit,
        sum(bought_products) as bought_products,
        sum(bought_products_on_the_list) as bought_products_on_the_list,
        sum(case when customer_weeks_with_a_hit is null then 1 else 0 end) as hits_not_shown
    from by_number
    group by list_order
)

select 'judged_lists does not have exactly one row for each list' as what_is_wrong
from (
    select count(*) as found_rows
    from totals
    inner join three_lists
        on totals.list_order = three_lists.list_order
) as matched
cross join (
    select count(*) as all_rows
    from totals
) as everything
where matched.found_rows != 3
    or everything.all_rows != 3

union all

select 'the weeks or the name of a list in judged_lists are wrong' as what_is_wrong
from totals
cross join how_many_weeks
where totals.weeks != how_many_weeks.weeks
    or totals.list_name != {{ ranked_list_name('totals.list_order') }}

union all

select 'a count of judged_lists is not the sum of the weeks' as what_is_wrong
from totals
inner join from_the_weeks
    on totals.list_order = from_the_weeks.list_order
where (
    from_the_weeks.buyers_not_shown = 0
    and (
        coalesce(totals.customer_weeks, -1) != from_the_weeks.customer_weeks
        or coalesce(totals.bought_products, -1) != from_the_weeks.bought_products
    )
)
or (
    from_the_weeks.buyers_not_shown = 0
    and from_the_weeks.hits_not_shown = 0
    and (
        coalesce(totals.customer_weeks_with_a_hit, -1)
        != from_the_weeks.customer_weeks_with_a_hit
        or coalesce(totals.bought_products_on_the_list, -1)
        != from_the_weeks.bought_products_on_the_list
    )
)

union all

select 'a count of 1 to 9 customer-weeks is shown in judged_lists, or a figure without its count'
    as what_is_wrong
from totals
where customer_weeks between 1 and {{ var('smallest_group') }} - 1
    or customer_weeks_with_a_hit between 1 and {{ var('smallest_group') }} - 1
    or (customer_weeks is null) != (bought_products is null)
    or (customer_weeks_with_a_hit is null) != (bought_products_on_the_list is null)
    or (customer_weeks is null and customer_weeks_with_a_hit is not null)
    or customer_weeks_with_a_hit > customer_weeks
    or bought_products_on_the_list > bought_products

union all

select 'the list to beat is not the one that step 4.1 named' as what_is_wrong
from totals
left join named_by_step_4_1
    on totals.list_order = named_by_step_4_1.list_order
where totals.is_the_list_to_beat != (named_by_step_4_1.list_order is not null)
    or (totals.list_order = 3 and totals.is_the_list_to_beat)

union all

select 'the weeks ahead of the list to beat are not those of the weekly table'
    as what_is_wrong
from totals
left join ahead
    on totals.list_order = ahead.list_order
where (totals.is_the_list_to_beat and totals.weeks_ahead_of_the_list_to_beat is not null)
    or (not totals.is_the_list_to_beat and totals.weeks_ahead_of_the_list_to_beat is null)
    or (
        not totals.is_the_list_to_beat
        and coalesce(ahead.not_shown, 0) = 0
        and totals.weeks_ahead_of_the_list_to_beat != coalesce(ahead.weeks_ahead, 0)
    )
    or totals.weeks_ahead_of_the_list_to_beat > totals.weeks

union all

select 'judged_lists_by_own_products does not have one row for each list and number'
    as what_is_wrong
from (
    select count(*) as found_rows
    from by_number
    inner join three_lists
        on by_number.list_order = three_lists.list_order
    inner join all_numbers
        on by_number.own_products_on_the_list = all_numbers.own_products_on_the_list
) as matched
cross join (
    select count(*) as all_rows
    from by_number
) as everything
where matched.found_rows != 3 * ({{ var('list_places') }} + 1)
    or everything.all_rows != 3 * ({{ var('list_places') }} + 1)

union all

select 'the buyers of a number of own products differ between the lists' as what_is_wrong
from by_number as this_list
inner join by_number as best_sellers
    on this_list.own_products_on_the_list = best_sellers.own_products_on_the_list
where best_sellers.list_order = 1
    and (
        coalesce(this_list.customer_weeks, -1) != coalesce(best_sellers.customer_weeks, -1)
        or coalesce(this_list.bought_products, -1) != coalesce(best_sellers.bought_products, -1)
        or this_list.list_name != {{ ranked_list_name('this_list.list_order') }}
    )

union all

select 'a count of 1 to 9 customer-weeks is shown in judged_lists_by_own_products, or a figure without its count'
    as what_is_wrong
from by_number
where customer_weeks between 1 and {{ var('smallest_group') }} - 1
    or customer_weeks_with_a_hit between 1 and {{ var('smallest_group') }} - 1
    or (customer_weeks is null) != (bought_products is null)
    or (customer_weeks_with_a_hit is null) != (bought_products_on_the_list is null)
    or (
        customer_weeks is null
        and (customer_weeks_with_a_hit is not null or share_of_customer_weeks is not null)
    )
    or customer_weeks_with_a_hit > customer_weeks
    or bought_products_on_the_list > bought_products

union all

select 'the buyers with and without an own product are not those that the replay counted'
    as what_is_wrong
from added_up
cross join from_the_replay
inner join by_number
    on added_up.list_order = by_number.list_order
    and by_number.own_products_on_the_list = 0
where added_up.buyers_not_shown = 0
    and (
        by_number.customer_weeks != from_the_replay.buyers_without_a_score
        or added_up.customer_weeks_with_own_products != from_the_replay.buyers_with_a_score
    )

union all

select 'the rows of a list do not add up to its row in judged_lists' as what_is_wrong
from added_up
inner join totals
    on added_up.list_order = totals.list_order
where (
    added_up.buyers_not_shown = 0
    and (
        added_up.customer_weeks != totals.customer_weeks
        or added_up.bought_products != totals.bought_products
    )
)
or (
    added_up.buyers_not_shown = 0
    and added_up.hits_not_shown = 0
    and (
        added_up.customer_weeks_with_a_hit != totals.customer_weeks_with_a_hit
        or added_up.bought_products_on_the_list != totals.bought_products_on_the_list
    )
)

union all

select 'a list has other hits than the best-seller list for buyers without an own product'
    as what_is_wrong
from by_number as best_sellers
inner join by_number as other_list
    on best_sellers.own_products_on_the_list = other_list.own_products_on_the_list
where best_sellers.list_order = 1
    and other_list.list_order != 1
    and best_sellers.own_products_on_the_list = 0
    and (
        coalesce(best_sellers.customer_weeks_with_a_hit, -1)
        != coalesce(other_list.customer_weeks_with_a_hit, -1)
        or coalesce(best_sellers.bought_products_on_the_list, -1)
        != coalesce(other_list.bought_products_on_the_list, -1)
        -- "Buy again" is the best-seller list itself there, in the same order.
        or (
            other_list.list_order = 2
            and abs(coalesce(best_sellers.map_at_12, -1) - coalesce(other_list.map_at_12, -1))
            > 0.000000000001
        )
    )

union all

select 'a share of judged_lists is not one figure divided by the other' as what_is_wrong
from totals
where abs(
    share_of_customer_weeks_with_a_hit
    - customer_weeks_with_a_hit / nullif(customer_weeks, 0)
) > 0.000000000001
or abs(
    share_of_bought_products_on_the_list
    - bought_products_on_the_list / nullif(bought_products, 0)
) > 0.000000000001
or (
    customer_weeks > 0
    and (customer_weeks_with_a_hit is null) != (share_of_customer_weeks_with_a_hit is null)
)
or (customer_weeks > 0 and (customer_weeks_with_a_hit is null) != (map_at_12 is null))
or (customer_weeks_with_a_hit = 0 and map_at_12 != 0)
or map_at_12
< customer_weeks_with_a_hit / nullif(customer_weeks, 0)
/ ({{ var('list_places') }} * {{ var('list_places') }})
- 0.000000000001
or map_at_12 > customer_weeks_with_a_hit / nullif(customer_weeks, 0) + 0.000000000001

union all

select 'a share of judged_lists_by_own_products is not one figure divided by the other'
    as what_is_wrong
from by_number
inner join totals
    on by_number.list_order = totals.list_order
where abs(
    by_number.share_of_customer_weeks
    - by_number.customer_weeks / nullif(totals.customer_weeks, 0)
) > 0.000000000001
or abs(
    by_number.share_of_customer_weeks_with_a_hit
    - by_number.customer_weeks_with_a_hit / nullif(by_number.customer_weeks, 0)
) > 0.000000000001
or abs(
    by_number.share_of_bought_products_on_the_list
    - by_number.bought_products_on_the_list / nullif(by_number.bought_products, 0)
) > 0.000000000001
or (by_number.customer_weeks_with_a_hit = 0 and by_number.map_at_12 != 0)
or by_number.map_at_12
< by_number.customer_weeks_with_a_hit / nullif(by_number.customer_weeks, 0)
/ ({{ var('list_places') }} * {{ var('list_places') }})
- 0.000000000001
or by_number.map_at_12
> by_number.customer_weeks_with_a_hit / nullif(by_number.customer_weeks, 0)
+ 0.000000000001
