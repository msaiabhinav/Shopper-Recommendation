-- Two tables sum up the two simple lists over all 40 weeks: simple_lists has one row for
-- each list, and simple_lists_by_own_products sorts the buyers by how many products of
-- their own stand on their "Buy again" list. This check counts their figures a second time
-- and returns a row for everything that cannot be right:
--
--   simple_lists does not have exactly one row for each list, or
--   simple_lists_by_own_products not one row for each list and each number from 0 to 12
--   the buyers, the buyers with a hit, the bought products or the bought products on the
--   list of simple_lists are not those of fct_customer_week and fct_list_hits
--   the number of weeks is not the number of weeks of the lists
--   "weeks ahead" is not the number of weeks in which the list had more buyers with a hit
--   than the other one, counted from fct_list_hits
--   the list to beat is not the one with more buyers with a hit, or the best-seller list
--   when the two are level
--   the buyers of a number of own products are not the buyers who bought that many
--   different products in the 364 days before their week, counted by the day from the
--   purchases
--   the buyers without an own product are not the buyers without a score that step 2.1
--   counted (target_weekly), or the buyers with one are not its buyers with a score: a
--   customer has a score for a week if they bought in the 52 weeks before it
--   the rows of a list do not add up to its row in simple_lists
--   for the buyers without an own product the two lists are the same list, and still their
--   figures differ
--   a share is not one figure divided by the other, or the measure of the competition is
--   out of its bounds
--
-- A line is asked only where the counts that it compares are shown.
with list_weeks as (
    select week_start
    from {{ ref('int_list_weeks') }}
),

both_lists as (
    {{ all_lists() }}
),

all_numbers as (
    {{ whole_numbers(0, var('list_places'), 'own_products_on_the_list') }}
),

-- The buyers of each week of the lists.
buyers as (
    select
        bought.week_start,
        bought.customer_key,
        bought.different_articles as bought_products
    from {{ ref('fct_customer_week') }} as bought
    inner join list_weeks
        on bought.week_start = list_weeks.week_start
),

hits_by_week as (
    select
        week_start,
        list_order,
        count(distinct customer_key) as customers_with_a_hit,
        count(*) as bought_products_on_the_list
    from {{ ref('fct_list_hits') }}
    group by week_start, list_order
),

-- Each week and list, also a week in which a list had no hit.
weeks_and_lists as (
    select
        list_weeks.week_start,
        both_lists.list_order,
        coalesce(hits_by_week.customers_with_a_hit, 0) as customers_with_a_hit,
        coalesce(hits_by_week.bought_products_on_the_list, 0) as bought_products_on_the_list
    from list_weeks
    cross join both_lists
    left join hits_by_week
        on list_weeks.week_start = hits_by_week.week_start
        and both_lists.list_order = hits_by_week.list_order
),

ahead as (
    select
        this_list.list_order,
        sum(
            case
                when this_list.customers_with_a_hit > other_list.customers_with_a_hit then 1
                else 0
            end
        ) as weeks_ahead
    from weeks_and_lists as this_list
    inner join weeks_and_lists as other_list
        on this_list.week_start = other_list.week_start
        and this_list.list_order != other_list.list_order
    group by this_list.list_order
),

counted as (
    select
        weeks_and_lists.list_order,
        sum(weeks_and_lists.customers_with_a_hit) as customer_weeks_with_a_hit,
        sum(weeks_and_lists.bought_products_on_the_list) as bought_products_on_the_list
    from weeks_and_lists
    group by weeks_and_lists.list_order
),

all_buyers as (
    select
        count(*) as customer_weeks,
        coalesce(sum(bought_products), 0) as bought_products
    from buyers
),

how_many_weeks as (
    select count(*) as weeks
    from list_weeks
),

-- The list with the most buyers with a hit, and the best-seller list if the two are level.
to_beat as (
    select
        case
            when
                max(case when list_order = 2 then customer_weeks_with_a_hit end)
                > max(case when list_order = 1 then customer_weeks_with_a_hit end)
                then 2
            else 1
        end as list_order
    from counted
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
        weeks_ahead,
        is_the_list_to_beat
    from {{ ref('simple_lists') }}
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
    from {{ ref('simple_lists_by_own_products') }}
),

-- How many different products each buyer bought in the 364 days before the week, counted
-- by the day. A buyer without an earlier purchase has no row here.
own_products as (
    select
        buyers.week_start,
        buyers.customer_key,
        count(distinct earlier.article_id) as own_products
    from buyers
    inner join {{ ref('fct_purchases') }} as earlier
        on buyers.customer_key = earlier.customer_key
        and earlier.purchase_date < buyers.week_start
        and earlier.purchase_date >= buyers.week_start - {{ 7 * var('buy_again_weeks') }}
    group by buyers.week_start, buyers.customer_key
),

-- Every buyer with the number of own products on their list: twelve if they have more.
buyers_with_the_number as (
    select
        least(coalesce(own_products.own_products, 0), {{ var('list_places') }})
            as own_products_on_the_list,
        buyers.bought_products
    from buyers
    left join own_products
        on buyers.week_start = own_products.week_start
        and buyers.customer_key = own_products.customer_key
),

buyers_by_number as (
    select
        own_products_on_the_list,
        count(*) as customer_weeks,
        sum(bought_products) as bought_products
    from buyers_with_the_number
    group by own_products_on_the_list
),

-- What step 2.1 counted for the same weeks: the buyers with a score and without one.
from_step_2_1 as (
    select
        sum(target_weekly.scored_customers_who_bought) as buyers_with_a_score,
        sum(target_weekly.buying_customers_not_scored) as buyers_without_a_score
    from {{ ref('target_weekly') }} as target_weekly
    inner join list_weeks
        on target_weekly.week_start = list_weeks.week_start
),

-- The rows of simple_lists_by_own_products added up for each list. A sum is used only
-- where no row of it is left empty.
added_up as (
    select
        list_order,
        count(*) as numbers,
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

-- simple_lists: one row for each list, with the figures counted above.
select 'simple_lists does not have exactly one row for each list' as what_is_wrong
from (
    select count(*) as found_rows
    from totals
    inner join both_lists
        on totals.list_order = both_lists.list_order
) as matched
cross join (
    select count(*) as all_rows
    from totals
) as everything
where matched.found_rows != 2
    or everything.all_rows != 2

union all

select 'a figure of simple_lists is not the one counted from the clean tables'
    as what_is_wrong
from totals
inner join counted
    on totals.list_order = counted.list_order
cross join all_buyers
cross join how_many_weeks
where totals.weeks != how_many_weeks.weeks
    or totals.list_name != {{ list_name('totals.list_order') }}
    or totals.customer_weeks != all_buyers.customer_weeks
    or totals.bought_products != all_buyers.bought_products
    or totals.customer_weeks_with_a_hit != counted.customer_weeks_with_a_hit
    or totals.bought_products_on_the_list != counted.bought_products_on_the_list
    or totals.customer_weeks_with_a_hit > totals.customer_weeks
    or totals.bought_products_on_the_list > totals.bought_products

union all

select 'a count of simple_lists is left empty though it may be shown, or the other way round'
    as what_is_wrong
from totals
inner join counted
    on totals.list_order = counted.list_order
cross join all_buyers
where (
    (
        all_buyers.customer_weeks = 0
        or all_buyers.customer_weeks >= {{ var('smallest_group') }}
    )
    != (totals.customer_weeks is not null)
)
or (
    (
        (
            all_buyers.customer_weeks = 0
            or all_buyers.customer_weeks >= {{ var('smallest_group') }}
        )
        and (
            counted.customer_weeks_with_a_hit = 0
            or counted.customer_weeks_with_a_hit >= {{ var('smallest_group') }}
        )
    )
    != (totals.customer_weeks_with_a_hit is not null)
)
or (totals.customer_weeks is null) != (totals.bought_products is null)
or (totals.customer_weeks_with_a_hit is null) != (totals.bought_products_on_the_list is null)

union all

select 'the weeks ahead of a list are not those counted from the hits' as what_is_wrong
from totals
left join ahead
    on totals.list_order = ahead.list_order
where totals.weeks_ahead != coalesce(ahead.weeks_ahead, 0)

union all

select 'the list to beat is not the one that the rule names' as what_is_wrong
from totals
cross join to_beat
where totals.is_the_list_to_beat != (totals.list_order = to_beat.list_order)

union all

-- simple_lists_by_own_products: one row for each list and number.
select 'simple_lists_by_own_products does not have one row for each list and number'
    as what_is_wrong
from (
    select count(*) as found_rows
    from by_number
    inner join both_lists
        on by_number.list_order = both_lists.list_order
    inner join all_numbers
        on by_number.own_products_on_the_list = all_numbers.own_products_on_the_list
) as matched
cross join (
    select count(*) as all_rows
    from by_number
) as everything
where matched.found_rows != 2 * ({{ var('list_places') }} + 1)
    or everything.all_rows != 2 * ({{ var('list_places') }} + 1)

union all

select 'the buyers of a number of own products are not those counted by the day'
    as what_is_wrong
from by_number
left join buyers_by_number
    on by_number.own_products_on_the_list = buyers_by_number.own_products_on_the_list
where by_number.customer_weeks != coalesce(buyers_by_number.customer_weeks, 0)
    or by_number.bought_products != coalesce(buyers_by_number.bought_products, 0)
    or by_number.list_name != {{ list_name('by_number.list_order') }}
    or (
        (
            coalesce(buyers_by_number.customer_weeks, 0) = 0
            or coalesce(buyers_by_number.customer_weeks, 0) >= {{ var('smallest_group') }}
        )
        != (by_number.customer_weeks is not null)
    )
    or (by_number.customer_weeks is null) != (by_number.bought_products is null)
    or (
        by_number.customer_weeks is null
        and (
            by_number.customer_weeks_with_a_hit is not null
            or by_number.bought_products_on_the_list is not null
            or by_number.share_of_customer_weeks is not null
        )
    )
    or (by_number.customer_weeks_with_a_hit is null)
    != (by_number.bought_products_on_the_list is null)
    or by_number.customer_weeks_with_a_hit between 1 and {{ var('smallest_group') }} - 1

union all

select 'the buyers with and without an own product are not those that step 2.1 counted'
    as what_is_wrong
from added_up
cross join from_step_2_1
inner join by_number
    on added_up.list_order = by_number.list_order
    and by_number.own_products_on_the_list = 0
where added_up.buyers_not_shown = 0
    and (
        by_number.customer_weeks != from_step_2_1.buyers_without_a_score
        or added_up.customer_weeks_with_own_products != from_step_2_1.buyers_with_a_score
    )

union all

select 'the rows of a list do not add up to its row in simple_lists' as what_is_wrong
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

select 'the two lists differ for buyers without an own product, where they are one list'
    as what_is_wrong
from by_number as best_sellers
inner join by_number as buy_again
    on best_sellers.own_products_on_the_list = buy_again.own_products_on_the_list
where best_sellers.list_order = 1
    and buy_again.list_order = 2
    and best_sellers.own_products_on_the_list = 0
    and (
        coalesce(best_sellers.customer_weeks_with_a_hit, -1)
        != coalesce(buy_again.customer_weeks_with_a_hit, -1)
        or coalesce(best_sellers.bought_products_on_the_list, -1)
        != coalesce(buy_again.bought_products_on_the_list, -1)
        or coalesce(best_sellers.map_at_12, -1) != coalesce(buy_again.map_at_12, -1)
    )

union all

select 'a share of simple_lists is not one figure divided by the other' as what_is_wrong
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

select 'a share of simple_lists_by_own_products is not one figure divided by the other'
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
or by_number.customer_weeks_with_a_hit > by_number.customer_weeks
or by_number.bought_products_on_the_list > by_number.bought_products
