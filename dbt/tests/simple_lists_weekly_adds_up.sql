-- simple_lists_weekly says, for each week of the lists and each of the two lists, how many
-- customers bought and how many of them had a hit. This check counts those figures a second
-- time, from the tables that the result table does not read in that way, and returns every
-- week and list in which the table cannot be right:
--
--   a week of the lists is missing, or the table has a week that is none
--   the last day is not six days after the first, or the name of the list is wrong
--   the buyers are not the customers of fct_customer_week for the week, or not the buyers
--   that question 1 of step 1.2 counted for it (kpi_weekly)
--   the bought products are not the different products of each customer in the purchases
--   of the week
--   the customers with a hit, or the bought products on the list, are not those of
--   fct_list_hits
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customers
--   a share is not one figure divided by the other
--   the measure of the competition is out of its bounds: it is 0 when nobody has a hit. A
--   buyer with a hit adds at least 1 part in 144 and at most 1, so the measure lies between
--   the share of buyers with a hit divided by 144 and that share itself
with list_weeks as (
    select week_start
    from {{ ref('int_list_weeks') }}
),

both_lists as (
    {{ all_lists() }}
),

expected_rows as (
    select
        list_weeks.week_start,
        both_lists.list_order
    from list_weeks
    cross join both_lists
),

buyers as (
    select
        week_start,
        count(*) as buying_customers
    from {{ ref('fct_customer_week') }}
    group by week_start
),

products as (
    select
        week_start,
        count(*) as bought_products
    from (
        select distinct
            week_start,
            customer_key,
            article_id
        from {{ ref('fct_purchases') }}
    ) as different_products
    group by week_start
),

hits as (
    select
        week_start,
        list_order,
        count(distinct customer_key) as customers_with_a_hit,
        count(*) as bought_products_on_the_list
    from {{ ref('fct_list_hits') }}
    group by week_start, list_order
),

question_1 as (
    select
        week_start,
        buying_customers
    from {{ ref('kpi_weekly') }}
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
    from {{ ref('simple_lists_weekly') }} as found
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
        question_1.buying_customers as buyers_of_question_1
    from side_by_side
    left join buyers
        on side_by_side.week_start = buyers.week_start
    left join products
        on side_by_side.week_start = products.week_start
    left join hits
        on side_by_side.week_start = hits.week_start
        and side_by_side.list_order = hits.list_order
    left join question_1
        on side_by_side.week_start = question_1.week_start
),

with_the_rule as (
    select
        counted.*,
        buyers_counted = 0 or buyers_counted >= {{ var('smallest_group') }}
            as buyers_may_be_shown,
        (buyers_counted = 0 or buyers_counted >= {{ var('smallest_group') }})
        and (hits_counted = 0 or hits_counted >= {{ var('smallest_group') }})
            as hits_may_be_shown
    from counted
),

judged as (
    select
        week_start,
        list_order,
        case
            when not is_in_the_table then 'a week of the lists is missing'
            when not is_expected then 'the table has a week that is not a week of the lists'
            when last_day != week_start + 6 then 'the last day is not six days after the first'
            when list_name != {{ list_name('list_order') }} then 'the name of the list is wrong'
            when buyers_may_be_shown and buying_customers is null
                then 'the buyers are left empty though they may be shown'
            when not buyers_may_be_shown and buying_customers is not null
                then 'the buyers are shown though they are 1 to 9 customers'
            when buying_customers != buyers_counted
                then 'the buyers are not the customers of fct_customer_week'
            when buying_customers != buyers_of_question_1
                then 'the buyers are not the buyers that question 1 counted'
            when buyers_may_be_shown and bought_products is null
                then 'the bought products are left empty though they may be shown'
            when not buyers_may_be_shown and bought_products is not null
                then 'the bought products are shown though the buyers are not'
            when bought_products != products_counted
                then 'the bought products are not those of the purchases'
            when
                hits_may_be_shown
                and (customers_with_a_hit is null or bought_products_on_the_list is null)
                then 'the hits are left empty though they may be shown'
            when
                not hits_may_be_shown
                and (
                    customers_with_a_hit is not null
                    or bought_products_on_the_list is not null
                    or share_of_customers_with_a_hit is not null
                    or share_of_bought_products_on_the_list is not null
                    or map_at_12 is not null
                )
                then 'a figure about the hits is shown though it rests on 1 to 9 customers'
            when customers_with_a_hit != hits_counted
                then 'the customers with a hit are not those of fct_list_hits'
            when bought_products_on_the_list != on_the_list_counted
                then 'the bought products on the list are not those of fct_list_hits'
            when customers_with_a_hit > buying_customers
                then 'more customers have a hit than bought'
            when
                bought_products_on_the_list < customers_with_a_hit
                or bought_products_on_the_list
                > {{ var('list_places') }} * customers_with_a_hit
                or bought_products_on_the_list > bought_products
                then 'the bought products on the list do not fit the customers with a hit'
            when
                hits_may_be_shown
                and buyers_counted > 0
                and (
                    share_of_customers_with_a_hit is null
                    or abs(
                        share_of_customers_with_a_hit
                        - hits_counted / nullif(buyers_counted, 0)
                    )
                    > 0.000000000001
                    or share_of_bought_products_on_the_list is null
                    or abs(
                        share_of_bought_products_on_the_list
                        - on_the_list_counted / nullif(products_counted, 0)
                    ) > 0.000000000001
                )
                then 'a share is not one figure divided by the other'
            when
                hits_may_be_shown
                and buyers_counted > 0
                and (
                    map_at_12 is null
                    or (hits_counted = 0 and map_at_12 != 0)
                    or map_at_12
                    < hits_counted / nullif(buyers_counted, 0)
                    / ({{ var('list_places') }} * {{ var('list_places') }})
                    - 0.000000000001
                    or map_at_12 > hits_counted / nullif(buyers_counted, 0) + 0.000000000001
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
    from with_the_rule
)

select
    week_start,
    list_order,
    what_is_wrong
from judged
where what_is_wrong is not null
