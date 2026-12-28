-- judged_lists_by_source says, for each of the three sources and each place from 1 to 12,
-- on how many ranked lists of the live weeks the place holds a product of that source, and
-- how often that product was bought (step 4.3). This check counts its figures a second
-- time, by the day, and returns a row for everything that cannot be right:
--
--   the table does not have exactly one row for each source and place
--   the lists of a row are not the rows of ml.replay_recommendations
--   the lists with a product of a source at a place are not those counted here: "Bought
--   before" if the customer bought the product in the 364 days before the week, else
--   "Best-sellers" if it is a best-seller of the week, else "Bought together"
--   the products that were bought are not those of the purchases of the seven days of the
--   week
--   the three sources of a place do not add up to the lists that hold a product there, or
--   their bought products not to the buyers of that place in judged_lists_by_place
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customer-weeks, or a share is not one figure divided by the other
--
-- A line is asked only where the counts that it compares are shown.
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

three_sources as (
    {{ all_sources() }}
),

all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

by_source as (
    select
        source_order,
        source_name,
        place,
        customer_weeks,
        customer_weeks_with_the_source,
        share_of_customer_weeks,
        customer_weeks_that_bought_it,
        share_that_bought_it
    from {{ ref('judged_lists_by_source') }}
),

all_lists as (
    select count(*) as customer_weeks
    from {{ source('ml', 'replay_recommendations') }}
),

places as (
    select
        week_start,
        customer_key,
        place,
        article_id
    from {{ ref('int_judged_ranked_lists') }}
),

-- The places whose product the customer bought in the 364 days before the week.
bought_before as (
    select
        places.week_start,
        places.customer_key,
        places.place
    from places
    inner join {{ ref('fct_purchases') }} as earlier
        on places.customer_key = earlier.customer_key
        and places.article_id = earlier.article_id
        and earlier.purchase_date < places.week_start
        and earlier.purchase_date >= places.week_start - {{ 7 * var('buy_again_weeks') }}
    group by places.week_start, places.customer_key, places.place
),

days_of_the_week as (
    {{ whole_numbers(0, 6, 'days_after') }}
),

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

with_the_source as (
    select
        places.place,
        case
            when bought_before.place is not null then 1
            when best_sellers.article_id is not null then 3
            else 2
        end as source_order,
        bought_in_the_week.article_id is not null as was_bought
    from places
    left join bought_before
        on places.week_start = bought_before.week_start
        and places.customer_key = bought_before.customer_key
        and places.place = bought_before.place
    left join {{ ref('fct_judged_best_sellers') }} as best_sellers
        on places.week_start = best_sellers.week_start
        and places.article_id = best_sellers.article_id
    left join bought_in_the_week
        on places.week_start = bought_in_the_week.week_start
        and places.customer_key = bought_in_the_week.customer_key
        and places.article_id = bought_in_the_week.article_id
),

counted as (
    select
        source_order,
        place,
        count(*) as with_the_source,
        sum(case when was_bought then 1 else 0 end) as bought_it
    from with_the_source
    group by source_order, place
),

lists_with_a_product as (
    select
        place,
        count(*) as lists
    from places
    group by place
),

of_the_ranked_list as (
    select
        place,
        customer_weeks_that_bought_it
    from {{ ref('judged_lists_by_place') }}
    where list_order = 3
),

-- The three sources of each place added up. A sum is used only where no row of it is
-- left empty.
added_up as (
    select
        place,
        sum(customer_weeks_with_the_source) as with_the_source,
        sum(case when customer_weeks_with_the_source is null then 1 else 0 end)
            as sources_not_shown,
        sum(customer_weeks_that_bought_it) as bought_it,
        sum(case when customer_weeks_that_bought_it is null then 1 else 0 end)
            as hits_not_shown
    from by_source
    group by place
),

side_by_side as (
    select
        by_source.*,
        all_lists.customer_weeks as lists_counted,
        coalesce(counted.with_the_source, 0) as with_the_source_counted,
        coalesce(counted.bought_it, 0) as bought_it_counted
    from by_source
    cross join all_lists
    left join counted
        on by_source.source_order = counted.source_order
        and by_source.place = counted.place
),

judged as (
    select
        source_order,
        place,
        case
            when source_name != {{ source_name('source_order') }}
                then 'the name of the source is wrong'
            when
                (lists_counted = 0 or lists_counted >= {{ var('smallest_group') }})
                != (customer_weeks is not null)
                then 'the lists are left empty though they may be shown, or the other way'
            when customer_weeks != lists_counted
                then 'the lists are not the rows of ml.replay_recommendations'
            when
                (
                    customer_weeks is not null
                    and (
                        with_the_source_counted = 0
                        or with_the_source_counted >= {{ var('smallest_group') }}
                    )
                )
                != (customer_weeks_with_the_source is not null)
                then 'the lists with the source are left empty though they may be shown, or the other way'
            when customer_weeks_with_the_source != with_the_source_counted
                then 'the lists with the source at a place are not those counted by the day'
            when
                (
                    customer_weeks_with_the_source is not null
                    and (
                        bought_it_counted = 0
                        or bought_it_counted >= {{ var('smallest_group') }}
                    )
                )
                != (customer_weeks_that_bought_it is not null)
                then 'the bought products are left empty though they may be shown, or the other way'
            when customer_weeks_that_bought_it != bought_it_counted
                then 'the bought products of a source at a place are not those of the purchases'
            when
                customer_weeks_with_the_source > customer_weeks
                or customer_weeks_that_bought_it > customer_weeks_with_the_source
                then 'a part is larger than the whole'
            when
                lists_counted > 0
                and (customer_weeks_with_the_source is null) != (share_of_customer_weeks is null)
                then 'a share is given without its count, or the other way'
            when
                abs(
                    share_of_customer_weeks
                    - customer_weeks_with_the_source / nullif(customer_weeks, 0)
                ) > 0.000000000001
                or abs(
                    share_that_bought_it
                    - customer_weeks_that_bought_it
                    / nullif(customer_weeks_with_the_source, 0)
                ) > 0.000000000001
                then 'a share is not one figure divided by the other'
            when
                customer_weeks_with_the_source > 0
                and (customer_weeks_that_bought_it is null) != (share_that_bought_it is null)
                then 'the share that was bought is given without its count, or the other way'
        end as what_is_wrong
    from side_by_side
)

select
    source_order,
    place,
    what_is_wrong
from judged
where what_is_wrong is not null

union all

select
    0 as source_order,
    0 as place,
    'the table does not have exactly one row for each source and place' as what_is_wrong
from (
    select count(*) as found_rows
    from by_source
    inner join three_sources
        on by_source.source_order = three_sources.source_order
    inner join all_places
        on by_source.place = all_places.place
) as matched
cross join (
    select count(*) as all_rows
    from by_source
) as everything
where matched.found_rows != 3 * {{ var('list_places') }}
    or everything.all_rows != 3 * {{ var('list_places') }}

union all

select
    0 as source_order,
    added_up.place,
    'the three sources of a place do not add up to the lists that hold a product there'
        as what_is_wrong
from added_up
left join lists_with_a_product
    on added_up.place = lists_with_a_product.place
where added_up.sources_not_shown = 0
    and added_up.with_the_source != coalesce(lists_with_a_product.lists, 0)

union all

select
    0 as source_order,
    added_up.place,
    'the bought products of the three sources do not add up to the buyers of the place'
        as what_is_wrong
from added_up
inner join of_the_ranked_list
    on added_up.place = of_the_ranked_list.place
where added_up.sources_not_shown = 0
    and added_up.hits_not_shown = 0
    and of_the_ranked_list.customer_weeks_that_bought_it is not null
    and added_up.bought_it != of_the_ranked_list.customer_weeks_that_bought_it
