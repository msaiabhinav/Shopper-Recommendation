-- ranked_lists_by_place says, for each of the three lists and each place from 1 to 12, how
-- many buyers of the judging weeks bought the product that stood there. This check counts
-- its figures a second time and returns a row for everything that cannot be right:
--
--   the table does not have exactly one row for each list and place
--   the buyers of a row are not the buyers of all judging weeks
--   for the two simple lists: the buyers who bought the product at a place are not the
--   hits of fct_list_hits at that place in the judging weeks
--   for the ranked list: they are not those counted here by the day, from the purchases of
--   the seven days of each week and the lists that the job wrote
--   the places of a list do not add up to the bought products on the list of ranked_lists
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customers, or a share is not one figure divided by the other
--
-- A line is asked only where the counts that it compares are shown.
with list_weeks as (
    select week_start
    from {{ ref('int_ranked_list_weeks') }}
),

three_lists as (
    {{ all_ranked_lists() }}
),

all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

by_place as (
    select
        list_order,
        list_name,
        place,
        customer_weeks,
        customer_weeks_that_bought_it,
        share_that_bought_it
    from {{ ref('ranked_lists_by_place') }}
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

hits as (
    select
        simple.list_order,
        simple.place,
        count(*) as bought_it
    from {{ ref('fct_list_hits') }} as simple
    inner join list_weeks
        on simple.week_start = list_weeks.week_start
    group by simple.list_order, simple.place

    union all

    select
        3 as list_order,
        lists.place,
        count(*) as bought_it
    from {{ ref('int_ranked_lists') }} as lists
    inner join bought_in_the_week
        on lists.week_start = bought_in_the_week.week_start
        and lists.customer_key = bought_in_the_week.customer_key
        and lists.article_id = bought_in_the_week.article_id
    group by lists.place
),

totals as (
    select
        list_order,
        bought_products_on_the_list
    from {{ ref('ranked_lists') }}
),

added_up as (
    select
        list_order,
        sum(customer_weeks_that_bought_it) as bought_it,
        sum(case when customer_weeks_that_bought_it is null then 1 else 0 end) as not_shown
    from by_place
    group by list_order
),

side_by_side as (
    select
        by_place.*,
        all_buyers.customer_weeks as buyers_counted,
        coalesce(hits.bought_it, 0) as bought_it_counted
    from by_place
    cross join all_buyers
    left join hits
        on by_place.list_order = hits.list_order
        and by_place.place = hits.place
),

judged as (
    select
        list_order,
        place,
        case
            when list_name != {{ ranked_list_name('list_order') }}
                then 'the name of the list is wrong'
            when
                (buyers_counted = 0 or buyers_counted >= {{ var('smallest_group') }})
                != (customer_weeks is not null)
                then 'the buyers are left empty though they may be shown, or the other way'
            when customer_weeks != buyers_counted
                then 'the buyers are not the buyers of all judging weeks'
            when
                (
                    customer_weeks is not null
                    and (
                        bought_it_counted = 0
                        or bought_it_counted >= {{ var('smallest_group') }}
                    )
                )
                != (customer_weeks_that_bought_it is not null)
                then 'the buyers of a place are left empty though they may be shown, or the other way'
            when customer_weeks_that_bought_it != bought_it_counted
                then 'the buyers of a place are not the hits counted a second time'
            when customer_weeks_that_bought_it > customer_weeks
                then 'more buyers bought the product at a place than there are buyers'
            when
                (customer_weeks_that_bought_it is null) != (share_that_bought_it is null)
                and buyers_counted > 0
                then 'a share is given without its count, or the other way'
            when
                abs(
                    share_that_bought_it
                    - customer_weeks_that_bought_it / nullif(customer_weeks, 0)
                ) > 0.000000000001
                then 'a share is not one figure divided by the other'
        end as what_is_wrong
    from side_by_side
)

select
    list_order,
    place,
    what_is_wrong
from judged
where what_is_wrong is not null

union all

select
    0 as list_order,
    0 as place,
    'the table does not have exactly one row for each list and place' as what_is_wrong
from (
    select count(*) as found_rows
    from by_place
    inner join three_lists
        on by_place.list_order = three_lists.list_order
    inner join all_places
        on by_place.place = all_places.place
) as matched
cross join (
    select count(*) as all_rows
    from by_place
) as everything
where matched.found_rows != 3 * {{ var('list_places') }}
    or everything.all_rows != 3 * {{ var('list_places') }}

union all

select
    added_up.list_order,
    0 as place,
    'the places of a list do not add up to the bought products on the list' as what_is_wrong
from added_up
inner join totals
    on added_up.list_order = totals.list_order
where added_up.not_shown = 0
    and added_up.bought_it != totals.bought_products_on_the_list
