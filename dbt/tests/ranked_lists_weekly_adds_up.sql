-- ranked_lists_weekly says, for each judging week and each of the three lists, how many
-- customers bought and how many of them had a hit. This check counts those figures a second
-- time, from the tables that the result table does not read in that way, and returns every
-- week and list in which the table cannot be right:
--
--   a judging week or a list is missing, or the table has a row that is none of them
--   the last day is not six days after the first, or the name of the list is wrong
--   the buyers are not the customers of fct_customer_week for the week
--   the bought products are not the different products of each customer in the purchases
--   of the week
--   a row of one of the two simple lists is not the row of simple_lists_weekly for that
--   week and list, which step 4.1 built
--   the customers with a hit of the ranked list, or its bought products on the list, are
--   not those counted here by the day: the purchases of the seven days of the week, set
--   against the lists that the job wrote
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customers
--   a share is not one figure divided by the other, or the measure of the competition is
--   out of its bounds
with list_weeks as (
    select week_start
    from {{ ref('int_ranked_list_weeks') }}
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

-- The different products that each customer bought in each judging week, by the day.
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

-- The hits of the ranked list: a product of a list that its customer bought in the week.
ranked_hits as (
    select
        lists.week_start,
        count(distinct lists.customer_key) as customers_with_a_hit,
        count(*) as bought_products_on_the_list
    from {{ ref('int_ranked_lists') }} as lists
    inner join bought_in_the_week
        on lists.week_start = bought_in_the_week.week_start
        and lists.customer_key = bought_in_the_week.customer_key
        and lists.article_id = bought_in_the_week.article_id
    group by lists.week_start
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
    from {{ ref('ranked_lists_weekly') }} as found
    full outer join expected_rows
        on found.week_start = expected_rows.week_start
        and found.list_order = expected_rows.list_order
),

counted as (
    select
        side_by_side.*,
        coalesce(buyers.buying_customers, 0) as buyers_counted,
        coalesce(products.bought_products, 0) as products_counted,
        coalesce(ranked_hits.customers_with_a_hit, 0) as ranked_hits_counted,
        coalesce(ranked_hits.bought_products_on_the_list, 0) as ranked_on_the_list_counted,
        simple.week_start is not null as has_a_simple_row,
        simple.buying_customers as simple_buying_customers,
        simple.customers_with_a_hit as simple_customers_with_a_hit,
        simple.bought_products as simple_bought_products,
        simple.bought_products_on_the_list as simple_bought_products_on_the_list,
        simple.map_at_12 as simple_map_at_12
    from side_by_side
    left join buyers
        on side_by_side.week_start = buyers.week_start
    left join products
        on side_by_side.week_start = products.week_start
    left join ranked_hits
        on side_by_side.week_start = ranked_hits.week_start
    left join {{ ref('simple_lists_weekly') }} as simple
        on side_by_side.week_start = simple.week_start
        and side_by_side.list_order = simple.list_order
),

judged as (
    select
        week_start,
        list_order,
        case
            when not is_in_the_table then 'a judging week or a list is missing'
            when not is_expected then 'the table has a row that is no judging week and list'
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
            when list_order in (1, 2) and not has_a_simple_row
                then 'a simple list has no row in simple_lists_weekly for this week'
            when
                list_order in (1, 2)
                and (
                    coalesce(buying_customers, -1) != coalesce(simple_buying_customers, -1)
                    or coalesce(customers_with_a_hit, -1)
                    != coalesce(simple_customers_with_a_hit, -1)
                    or coalesce(bought_products, -1) != coalesce(simple_bought_products, -1)
                    or coalesce(bought_products_on_the_list, -1)
                    != coalesce(simple_bought_products_on_the_list, -1)
                    or abs(coalesce(map_at_12, -1) - coalesce(simple_map_at_12, -1))
                    > 0.000000000001
                )
                then 'a row of a simple list is not the row of simple_lists_weekly'
            when
                list_order = 3
                and (
                    (
                        buying_customers is not null
                        and (
                            ranked_hits_counted = 0
                            or ranked_hits_counted >= {{ var('smallest_group') }}
                        )
                    )
                    != (customers_with_a_hit is not null)
                )
                then 'the hits of the ranked list are left empty though they may be shown, or the other way'
            when list_order = 3 and customers_with_a_hit != ranked_hits_counted
                then 'the customers with a hit of the ranked list are not those counted by the day'
            when list_order = 3 and bought_products_on_the_list != ranked_on_the_list_counted
                then 'the bought products on the ranked list are not those counted by the day'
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
