-- judged_lists_weekly says, for each live week and each of the three lists, how many
-- customers bought and how many of them had a hit (step 4.3). This check counts those
-- figures a second time, from the tables that the result table does not read in that way,
-- and returns every week and list in which the table cannot be right:
--
--   a live week or a list is missing, or the table has a row that is none of them
--   the last day is not six days after the first, or the name of the list is wrong
--   the buyers are not the customers of fct_customer_week for the week, or not those that
--   the replay of step 2.3 counted for it (replay_weekly)
--   the bought products are not the different products of each customer in the purchases
--   of the week
--   the customers with a hit, or the bought products on the list, are not those counted in
--   another way and by the day (int_judged_list_hits_by_the_day). That holds for all three
--   lists: no list was tried on a live week before this step, so no older table can be
--   set next to these rows.
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customers
--   a share is not one figure divided by the other, or the measure of the competition is
--   out of its bounds
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

three_lists as (
    {{ all_ranked_lists() }}
),

expected_rows as (
    select
        list_weeks.week_start,
        three_lists.list_order
    from list_weeks
    cross join three_lists
),

buyers as (
    select
        week_start,
        count(*) as buying_customers
    from {{ ref('fct_customer_week') }}
    group by week_start
),

days_of_the_week as (
    {{ whole_numbers(0, 6, 'days_after') }}
),

-- The different products that each customer bought in each live week, by the day.
bought_in_the_week as (
    select distinct
        list_weeks.week_start,
        bought.customer_key,
        bought.article_id
    from list_weeks
    cross join days_of_the_week
    inner join {{ ref('fct_purchases') }} as bought
        on bought.purchase_date = list_weeks.week_start + days_of_the_week.days_after
),

products as (
    select
        week_start,
        count(*) as bought_products
    from bought_in_the_week
    group by week_start
),

-- The hits of the three lists, counted in another way (int_judged_list_hits_by_the_day).
hits as (
    select
        week_start,
        list_order,
        count(distinct customer_key) as customers_with_a_hit,
        count(*) as bought_products_on_the_list
    from {{ ref('int_judged_list_hits_by_the_day') }}
    group by week_start, list_order
),

-- What the replay of step 2.3 counted for the same weeks: the buyers of each live week.
from_the_replay as (
    select
        week_start,
        buying_customers
    from {{ ref('replay_weekly') }}
),

side_by_side as (
    select
        coalesce(found.week_start, expected_rows.week_start) as week_start,
        coalesce(found.list_order, expected_rows.list_order) as list_order,
        found.week_start is not null as is_in_the_table,
        expected_rows.week_start is not null as is_expected,
        found.last_day,
        found.list_name,
        found.buying_customers,
        found.customers_with_a_hit,
        found.share_of_customers_with_a_hit,
        found.bought_products,
        found.bought_products_on_the_list,
        found.share_of_bought_products_on_the_list,
        found.map_at_12
    from {{ ref('judged_lists_weekly') }} as found
    full outer join expected_rows
        on found.week_start = expected_rows.week_start
        and found.list_order = expected_rows.list_order
),

counted as (
    select
        side_by_side.*,
        coalesce(buyers.buying_customers, 0) as buyers_counted,
        coalesce(products.bought_products, 0) as products_counted,
        coalesce(hits.customers_with_a_hit, 0) as hits_counted,
        coalesce(hits.bought_products_on_the_list, 0) as on_the_list_counted,
        from_the_replay.week_start is not null as is_a_week_of_the_replay,
        from_the_replay.buying_customers as buyers_of_the_replay
    from side_by_side
    left join buyers
        on side_by_side.week_start = buyers.week_start
    left join products
        on side_by_side.week_start = products.week_start
    left join hits
        on side_by_side.week_start = hits.week_start
        and side_by_side.list_order = hits.list_order
    left join from_the_replay
        on side_by_side.week_start = from_the_replay.week_start
),

judged as (
    select
        week_start,
        list_order,
        case
            when not is_in_the_table then 'a live week or a list is missing'
            when not is_expected then 'the table has a row that is no live week and list'
            when last_day != week_start + 6 then 'the last day is not six days after the first'
            when list_name != {{ ranked_list_name('list_order') }}
                then 'the name of the list is wrong'
            when
                (buyers_counted = 0 or buyers_counted >= {{ var('smallest_group') }})
                != (buying_customers is not null)
                then 'the buyers are left empty though they may be shown, or the other way'
            when buying_customers != buyers_counted
                then 'the buyers are not the customers of fct_customer_week'
            when (buying_customers is null) != (bought_products is null)
                then 'the bought products are shown without the buyers, or the other way'
            when bought_products != products_counted
                then 'the bought products are not those of the purchases'
            when not is_a_week_of_the_replay
                then 'the week is no week of the replay of step 2.3'
            when buying_customers != buyers_of_the_replay
                then 'the buyers are not those that the replay of step 2.3 counted'
            when
                (
                    buying_customers is not null
                    and (hits_counted = 0 or hits_counted >= {{ var('smallest_group') }})
                )
                != (customers_with_a_hit is not null)
                then 'the hits are left empty though they may be shown, or the other way'
            when customers_with_a_hit != hits_counted
                then 'the customers with a hit are not those counted by the day'
            when bought_products_on_the_list != on_the_list_counted
                then 'the bought products on the list are not those counted by the day'
            when customers_with_a_hit between 1 and {{ var('smallest_group') }} - 1
                then 'a count of 1 to 9 customers with a hit is shown'
            when
                (customers_with_a_hit is null) != (bought_products_on_the_list is null)
                or (
                    customers_with_a_hit is null
                    and (
                        share_of_customers_with_a_hit is not null
                        or share_of_bought_products_on_the_list is not null
                        or map_at_12 is not null
                    )
                )
                then 'a figure about the hits is shown though the customers with a hit are not'
            when customers_with_a_hit > buying_customers
                then 'more customers have a hit than bought'
            when
                bought_products_on_the_list < customers_with_a_hit
                or bought_products_on_the_list
                > {{ var('list_places') }} * customers_with_a_hit
                or bought_products_on_the_list > bought_products
                then 'the bought products on the list do not fit the customers with a hit'
            when
                customers_with_a_hit is not null
                and buyers_counted > 0
                and (
                    share_of_customers_with_a_hit is null
                    or abs(
                        share_of_customers_with_a_hit
                        - customers_with_a_hit / nullif(buying_customers, 0)
                    )
                    > 0.000000000001
                    or share_of_bought_products_on_the_list is null
                    or abs(
                        share_of_bought_products_on_the_list
                        - bought_products_on_the_list / nullif(bought_products, 0)
                    ) > 0.000000000001
                )
                then 'a share is not one figure divided by the other'
            when
                customers_with_a_hit is not null
                and buyers_counted > 0
                and (
                    map_at_12 is null
                    or (customers_with_a_hit = 0 and map_at_12 != 0)
                    or map_at_12
                    < customers_with_a_hit / nullif(buying_customers, 0)
                    / ({{ var('list_places') }} * {{ var('list_places') }})
                    - 0.000000000001
                    or map_at_12
                    > customers_with_a_hit / nullif(buying_customers, 0) + 0.000000000001
                )
                then 'the measure of the competition is out of its bounds'
            when
                buyers_counted = 0
                and (
                    share_of_customers_with_a_hit is not null
                    or share_of_bought_products_on_the_list is not null
                    or map_at_12 is not null
                )
                then 'a share is given for a week without a buyer'
        end as what_is_wrong
    from counted
)

select
    week_start,
    list_order,
    what_is_wrong
from judged
where what_is_wrong is not null
