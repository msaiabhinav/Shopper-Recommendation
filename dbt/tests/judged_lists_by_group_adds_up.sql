-- judged_lists_by_group sorts the buyers of the live weeks by the customer group they had
-- on the day before the live weeks began (step 2B.1), and says what each of the three
-- lists found for each group (step 4.3). This check counts its figures a second time and
-- returns a row for everything that cannot be right:
--
--   the table does not have exactly one row for each list and group
--   the name of the list or of the group is wrong
--   the day of the groups is not the first day of the first live week. A group that was
--   worked out later would know what the customer did in a live week.
--   the buyers of a group are not those counted here, from fct_customer_week and the group
--   of each customer, or they are not the same for the three lists
--   the bought products of a group are not those of the purchases of the seven days of
--   each week
--   the buyers with a hit, or the bought products on the list, are not those counted in
--   another way and by the day (int_judged_list_hits_by_the_day)
--   the groups of a list do not add up to its row in judged_lists
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customer-weeks, or a share is not one figure divided by the other
--
-- A line is asked only where the counts that it compares are shown.
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

three_lists as (
    {{ all_ranked_lists() }}
),

all_groups as (
    {{ all_customer_groups() }}
),

by_group as (
    select
        list_order,
        list_name,
        group_order,
        customer_group,
        customer_weeks,
        share_of_customer_weeks,
        customer_weeks_with_a_hit,
        share_of_customer_weeks_with_a_hit,
        bought_products,
        bought_products_on_the_list,
        share_of_bought_products_on_the_list,
        map_at_12
    from {{ ref('judged_lists_by_group') }}
),

customer_groups as (
    select
        customer_key,
        cut_off_date,
        group_order
    from {{ ref('dim_customer_groups') }}
),

-- The buyers of each group, from the table of customers and weeks.
buyers as (
    select
        customer_groups.group_order,
        count(*) as customer_weeks
    from {{ ref('fct_customer_week') }} as bought
    inner join list_weeks
        on bought.week_start = list_weeks.week_start
    inner join customer_groups
        on bought.customer_key = customer_groups.customer_key
    group by customer_groups.group_order
),

all_buyers as (
    select count(*) as customer_weeks
    from {{ ref('fct_customer_week') }} as bought
    inner join list_weeks
        on bought.week_start = list_weeks.week_start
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
        customer_groups.group_order,
        count(*) as bought_products
    from bought_in_the_week
    inner join customer_groups
        on bought_in_the_week.customer_key = customer_groups.customer_key
    group by customer_groups.group_order
),

-- The hits of the three lists, counted in another way: one row for each buyer with a hit.
buyers_with_a_hit as (
    select
        week_start,
        customer_key,
        list_order,
        count(*) as products_found
    from {{ ref('int_judged_list_hits_by_the_day') }}
    group by week_start, customer_key, list_order
),

hits as (
    select
        buyers_with_a_hit.list_order,
        customer_groups.group_order,
        count(*) as customer_weeks_with_a_hit,
        sum(buyers_with_a_hit.products_found) as bought_products_on_the_list
    from buyers_with_a_hit
    inner join customer_groups
        on buyers_with_a_hit.customer_key = customer_groups.customer_key
    group by buyers_with_a_hit.list_order, customer_groups.group_order
),

side_by_side as (
    select
        by_group.*,
        coalesce(buyers.customer_weeks, 0) as buyers_counted,
        all_buyers.customer_weeks as all_buyers_counted,
        coalesce(products.bought_products, 0) as products_counted,
        coalesce(hits.customer_weeks_with_a_hit, 0) as hits_counted,
        coalesce(hits.bought_products_on_the_list, 0) as on_the_list_counted
    from by_group
    cross join all_buyers
    left join buyers
        on by_group.group_order = buyers.group_order
    left join products
        on by_group.group_order = products.group_order
    left join hits
        on by_group.list_order = hits.list_order
        and by_group.group_order = hits.group_order
),

judged as (
    select
        list_order,
        group_order,
        case
            when list_name != {{ ranked_list_name('list_order') }}
                then 'the name of the list is wrong'
            when customer_group != {{ customer_group_name('group_order') }}
                then 'the name of the group is wrong'
            when
                (buyers_counted = 0 or buyers_counted >= {{ var('smallest_group') }})
                != (customer_weeks is not null)
                then 'the buyers are left empty though they may be shown, or the other way'
            when customer_weeks != buyers_counted
                then 'the buyers of the group are not those of fct_customer_week'
            when (customer_weeks is null) != (bought_products is null)
                then 'the bought products are shown without the buyers, or the other way'
            when bought_products != products_counted
                then 'the bought products are not those of the purchases'
            when
                (
                    customer_weeks is not null
                    and (hits_counted = 0 or hits_counted >= {{ var('smallest_group') }})
                )
                != (customer_weeks_with_a_hit is not null)
                then 'the hits are left empty though they may be shown, or the other way'
            when customer_weeks_with_a_hit != hits_counted
                then 'the buyers with a hit are not those counted by the day'
            when bought_products_on_the_list != on_the_list_counted
                then 'the bought products on the list are not those counted by the day'
            when
                (customer_weeks_with_a_hit is null) != (bought_products_on_the_list is null)
                or (
                    customer_weeks_with_a_hit is null
                    and (
                        share_of_customer_weeks_with_a_hit is not null
                        or share_of_bought_products_on_the_list is not null
                        or map_at_12 is not null
                    )
                )
                then 'a figure about the hits is shown though the buyers with a hit are not'
            when
                customer_weeks is not null
                and all_buyers_counted > 0
                and (
                    share_of_customer_weeks is null
                    or abs(share_of_customer_weeks - customer_weeks / all_buyers_counted)
                    > 0.000000000001
                )
                then 'the share of the buyers is not the buyers divided by all buyers'
            when customer_weeks is null and share_of_customer_weeks is not null
                then 'the share of the buyers is shown though the buyers are not'
            when
                customer_weeks_with_a_hit is not null
                and buyers_counted > 0
                and (
                    share_of_customer_weeks_with_a_hit is null
                    or abs(
                        share_of_customer_weeks_with_a_hit
                        - customer_weeks_with_a_hit / nullif(customer_weeks, 0)
                    ) > 0.000000000001
                    or share_of_bought_products_on_the_list is null
                    or abs(
                        share_of_bought_products_on_the_list
                        - bought_products_on_the_list / nullif(bought_products, 0)
                    ) > 0.000000000001
                )
                then 'a share is not one figure divided by the other'
            when
                customer_weeks_with_a_hit is not null
                and buyers_counted > 0
                and (
                    map_at_12 is null
                    or (customer_weeks_with_a_hit = 0 and map_at_12 != 0)
                    or map_at_12
                    < customer_weeks_with_a_hit / nullif(customer_weeks, 0)
                    / ({{ var('list_places') }} * {{ var('list_places') }})
                    - 0.000000000001
                    or map_at_12
                    > customer_weeks_with_a_hit / nullif(customer_weeks, 0) + 0.000000000001
                )
                then 'the measure of the competition is out of its bounds'
            when
                buyers_counted = 0
                and (
                    share_of_customer_weeks_with_a_hit is not null
                    or share_of_bought_products_on_the_list is not null
                    or map_at_12 is not null
                )
                then 'a share is given for a group without a buyer'
        end as what_is_wrong
    from side_by_side
),

-- The rows of a list added up. A sum is used only where no row of it is left empty.
added_up as (
    select
        list_order,
        sum(customer_weeks) as customer_weeks,
        sum(case when customer_weeks is null then 1 else 0 end) as buyers_not_shown,
        sum(customer_weeks_with_a_hit) as customer_weeks_with_a_hit,
        sum(bought_products) as bought_products,
        sum(bought_products_on_the_list) as bought_products_on_the_list,
        sum(case when customer_weeks_with_a_hit is null then 1 else 0 end) as hits_not_shown
    from by_group
    group by list_order
),

totals as (
    select
        list_order,
        customer_weeks,
        customer_weeks_with_a_hit,
        bought_products,
        bought_products_on_the_list
    from {{ ref('judged_lists') }}
)

select
    list_order,
    group_order,
    what_is_wrong
from judged
where what_is_wrong is not null

union all

select
    0 as list_order,
    0 as group_order,
    'the table does not have exactly one row for each list and group' as what_is_wrong
from (
    select count(*) as found_rows
    from by_group
    inner join three_lists
        on by_group.list_order = three_lists.list_order
    inner join all_groups
        on by_group.group_order = all_groups.group_order
) as matched
cross join (
    select count(*) as all_rows
    from by_group
) as everything
cross join (
    select count(*) as all_groups
    from all_groups
) as how_many
where matched.found_rows != 3 * how_many.all_groups
    or everything.all_rows != 3 * how_many.all_groups

union all

select
    0 as list_order,
    0 as group_order,
    'the day of the groups is not the first day of the first live week' as what_is_wrong
from (
    select
        min(cut_off_date) as first_day,
        max(cut_off_date) as last_day
    from customer_groups
) as days_of_the_groups
cross join (
    select min(week_start) as first_live_week
    from list_weeks
) as first_week
where days_of_the_groups.first_day != first_week.first_live_week
    or days_of_the_groups.last_day != first_week.first_live_week

union all

select
    added_up.list_order,
    0 as group_order,
    'the groups of a list do not add up to its row in judged_lists' as what_is_wrong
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
