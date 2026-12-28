-- fct_judged_best_sellers holds the best-seller list of every live week, by the rule of
-- step 4.1: the twelve products that sold the most pieces in the seven days before the
-- week, the product with the most pieces first, and among products with equally many the
-- lower product number first. This check counts those pieces a second time, day by day and
-- straight from the purchases, where the table counts in weeks. It is the check of
-- fct_best_sellers (best_sellers_follow_their_rule), for the live weeks. It returns a row
-- for everything that cannot be right:
--
--   a list is made for a week that is not a live week
--   the pieces of a product on a list are not its pieces of the seven days before the week.
--   That also catches a list that looks ahead: a purchase from the first day of the week on
--   is not among those seven days
--   a list is not as long as it should be: twelve places, or as many as there were products
--   sold in the seven days if those were fewer. Or its places are not 1, 2, 3 and so on
--   without a gap, or a product stands on it twice
--   two neighbours on a list stand in the wrong order
--   a product that is not on the list sold more than the last product on it, or as much
--   with a lower product number
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

days_before as (
    {{ whole_numbers(1, 7 * var('best_seller_weeks'), 'days_before') }}
),

-- The pieces of every product in the days before each live week.
sold_before as (
    select
        list_weeks.week_start,
        bought.article_id,
        count(*) as pieces
    from list_weeks
    cross join days_before
    inner join {{ ref('fct_purchases') }} as bought
        on bought.purchase_date = list_weeks.week_start - days_before.days_before
    group by list_weeks.week_start, bought.article_id
),

how_many_sold as (
    select
        week_start,
        count(*) as products
    from sold_before
    group by week_start
),

on_the_list as (
    select
        week_start,
        place,
        article_id,
        pieces_in_the_week_before
    from {{ ref('fct_judged_best_sellers') }}
),

how_long as (
    select
        week_start,
        count(*) as places,
        count(distinct place) as different_places,
        count(distinct article_id) as different_products,
        min(place) as first_place,
        max(place) as last_place
    from on_the_list
    group by week_start
),

last_on_the_list as (
    select
        on_the_list.week_start,
        on_the_list.article_id,
        on_the_list.pieces_in_the_week_before
    from on_the_list
    inner join how_long
        on on_the_list.week_start = how_long.week_start
        and on_the_list.place = how_long.last_place
)

select
    on_the_list.week_start,
    'a list is made for a week that is not a live week' as what_is_wrong
from on_the_list
left join list_weeks
    on on_the_list.week_start = list_weeks.week_start
where list_weeks.week_start is null

union all

select
    on_the_list.week_start,
    'the pieces of a product on the list are not those of the seven days before'
        as what_is_wrong
from on_the_list
left join sold_before
    on on_the_list.week_start = sold_before.week_start
    and on_the_list.article_id = sold_before.article_id
where sold_before.pieces is null
    or sold_before.pieces != on_the_list.pieces_in_the_week_before

union all

select
    how_many_sold.week_start,
    'a list is not as long as it should be, has a gap, or shows a product twice'
        as what_is_wrong
from how_many_sold
left join how_long
    on how_many_sold.week_start = how_long.week_start
where how_long.places is null
    or how_long.places != least(how_many_sold.products, {{ var('list_places') }})
    or how_long.different_places != how_long.places
    or how_long.different_products != how_long.places
    or how_long.first_place != 1
    or how_long.last_place != how_long.places

union all

select
    ahead.week_start,
    'two neighbours on a list stand in the wrong order' as what_is_wrong
from on_the_list as ahead
inner join on_the_list as behind
    on ahead.week_start = behind.week_start
    and ahead.place + 1 = behind.place
where ahead.pieces_in_the_week_before < behind.pieces_in_the_week_before
    or (
        ahead.pieces_in_the_week_before = behind.pieces_in_the_week_before
        and ahead.article_id >= behind.article_id
    )

union all

select
    sold_before.week_start,
    'a product that is not on the list sold more than the last product on it'
        as what_is_wrong
from sold_before
inner join last_on_the_list
    on sold_before.week_start = last_on_the_list.week_start
left join on_the_list
    on sold_before.week_start = on_the_list.week_start
    and sold_before.article_id = on_the_list.article_id
where on_the_list.article_id is null
    and (
        sold_before.pieces > last_on_the_list.pieces_in_the_week_before
        or (
            sold_before.pieces = last_on_the_list.pieces_in_the_week_before
            and sold_before.article_id < last_on_the_list.article_id
        )
    )
