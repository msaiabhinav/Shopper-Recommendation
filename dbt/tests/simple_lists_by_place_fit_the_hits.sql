-- simple_lists_by_place says, for each list and each place from 1 to 12, how many buyers
-- bought the product that stood there. This check counts its figures a second time and
-- returns a row for everything that cannot be right:
--
--   the table does not have exactly one row for each list and place
--   the buyers of a row are not the buyers of all weeks of the lists
--   the buyers who bought the product at a place are not the hits of fct_list_hits at that
--   place. For the best-seller list they are counted once more, straight from the
--   purchases: the customers who bought the product that stood at that place in their week
--   the places of a list do not add up to the bought products on the list of simple_lists
--   for "Buy again": the lists with an own product at a place are not the buyers with at
--   least that many own products (simple_lists_by_own_products), or more own products were
--   bought at a place than stood there, or than were bought there at all
--   the three columns about own products are filled for the best-seller list
--   a figure is left empty though it may be shown, or shown though it rests on 1 to 9
--   customers, or a share is not one figure divided by the other
--
-- A line is asked only where the counts that it compares are shown.
with list_weeks as (
    select week_start
    from {{ ref('int_list_weeks') }}
),

both_lists as (
    {{ all_lists() }}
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
        share_that_bought_it,
        customer_weeks_with_an_own_product,
        customer_weeks_that_bought_an_own_product,
        share_of_own_products_bought
    from {{ ref('simple_lists_by_place') }}
),

all_buyers as (
    select count(*) as customer_weeks
    from {{ ref('fct_customer_week') }} as bought
    inner join list_weeks
        on bought.week_start = list_weeks.week_start
),

hits as (
    select
        list_order,
        place,
        count(*) as bought_it,
        sum(case when from_own_purchases then 1 else 0 end) as bought_an_own_product
    from {{ ref('fct_list_hits') }}
    group by list_order, place
),

-- The best-seller list once more, straight from the purchases: who bought the product that
-- stood at each place in the week of the list.
best_sellers_bought as (
    select
        best_sellers.place,
        count(*) as bought_it
    from (
        select distinct
            bought.week_start,
            bought.customer_key,
            bought.article_id
        from {{ ref('fct_purchases') }} as bought
        inner join list_weeks
            on bought.week_start = list_weeks.week_start
    ) as bought_in_the_week
    inner join {{ ref('fct_best_sellers') }} as best_sellers
        on bought_in_the_week.week_start = best_sellers.week_start
        and bought_in_the_week.article_id = best_sellers.article_id
    group by best_sellers.place
),

-- The buyers with at least so many own products on their list, from the table that sorts
-- them by that number. A sum is used only where no row of it is left empty.
own_at_the_place as (
    select
        all_places.place,
        sum(by_number.customer_weeks) as customer_weeks_with_an_own_product,
        sum(case when by_number.customer_weeks is null then 1 else 0 end) as not_shown
    from all_places
    inner join {{ ref('simple_lists_by_own_products') }} as by_number
        on by_number.own_products_on_the_list >= all_places.place
    where by_number.list_order = 2
    group by all_places.place
),

totals as (
    select
        list_order,
        bought_products_on_the_list
    from {{ ref('simple_lists') }}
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
        coalesce(hits.bought_it, 0) as bought_it_counted,
        coalesce(hits.bought_an_own_product, 0) as bought_an_own_product_counted,
        coalesce(best_sellers_bought.bought_it, 0) as best_seller_bought_from_the_purchases,
        own_at_the_place.customer_weeks_with_an_own_product as own_counted,
        own_at_the_place.not_shown as own_not_shown
    from by_place
    cross join all_buyers
    left join hits
        on by_place.list_order = hits.list_order
        and by_place.place = hits.place
    left join best_sellers_bought
        on by_place.place = best_sellers_bought.place
    left join own_at_the_place
        on by_place.place = own_at_the_place.place
),

judged as (
    select
        list_order,
        place,
        case
            when list_name != {{ list_name('list_order') }} then 'the name of the list is wrong'
            when
                (buyers_counted = 0 or buyers_counted >= {{ var('smallest_group') }})
                != (customer_weeks is not null)
                then 'the buyers are left empty though they may be shown, or the other way'
            when customer_weeks != buyers_counted
                then 'the buyers are not the buyers of all weeks of the lists'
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
                then 'the buyers of a place are not the hits of fct_list_hits'
            when
                list_order = 1
                and customer_weeks_that_bought_it != best_seller_bought_from_the_purchases
                then 'the buyers of a best-seller place are not those of the purchases'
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
            when
                list_order = 1
                and (
                    customer_weeks_with_an_own_product is not null
                    or customer_weeks_that_bought_an_own_product is not null
                    or share_of_own_products_bought is not null
                )
                then 'a column about own products is filled for the best-seller list'
            when
                list_order = 2
                and own_not_shown = 0
                and customer_weeks_with_an_own_product != own_counted
                then 'the lists with an own product at a place are not the buyers with that many'
            when
                list_order = 2
                and customer_weeks_with_an_own_product between 1
                and {{ var('smallest_group') }} - 1
                then 'the lists with an own product at a place are shown though they are 1 to 9'
            when
                list_order = 2
                and (
                    customer_weeks_with_an_own_product is not null
                    and (
                        bought_an_own_product_counted = 0
                        or bought_an_own_product_counted >= {{ var('smallest_group') }}
                    )
                )
                != (customer_weeks_that_bought_an_own_product is not null)
                then 'the own products bought at a place are left empty though they may be shown, or the other way'
            when
                list_order = 2
                and customer_weeks_that_bought_an_own_product != bought_an_own_product_counted
                then 'the own products bought at a place are not the hits of fct_list_hits'
            when
                list_order = 2
                and (
                    bought_an_own_product_counted > bought_it_counted
                    or customer_weeks_that_bought_an_own_product
                    > customer_weeks_with_an_own_product
                )
                then 'more own products were bought at a place than stood there'
            when
                list_order = 2
                and abs(
                    share_of_own_products_bought
                    - customer_weeks_that_bought_an_own_product
                    / nullif(customer_weeks_with_an_own_product, 0)
                ) > 0.000000000001
                then 'the share of own products bought is not one figure divided by the other'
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
    inner join both_lists
        on by_place.list_order = both_lists.list_order
    inner join all_places
        on by_place.place = all_places.place
) as matched
cross join (
    select count(*) as all_rows
    from by_place
) as everything
where matched.found_rows != 2 * {{ var('list_places') }}
    or everything.all_rows != 2 * {{ var('list_places') }}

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
