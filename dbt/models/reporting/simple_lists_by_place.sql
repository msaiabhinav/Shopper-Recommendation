-- Stage 4, step 4.1: which places of the two simple lists are right, from 1 to 12.
--
-- A list has twelve places, and the first one is meant to be the best guess. This table
-- says, for each list and each place, how often the product that stood there was bought in
-- the week. One row per list and place: 2 times 12. Every figure adds up the 40 weeks, so
-- a customer who bought in three of the weeks counts three times: a customer-week.
--
--   list_order, list_name                       1 Best-sellers, 2 Buy again
--   place                                       the place on the list, 1 to 12
--   customer_weeks                              the buyers of all weeks added up. Each of
--                                               them has one list of each kind.
--   customer_weeks_that_bought_it               how many of them bought the product that
--                                               stood at this place of their list
--   share_that_bought_it                        the second divided by the first
--   customer_weeks_with_an_own_product          "Buy again" only: on how many of the lists
--                                               this place holds a product that the
--                                               customer had bought before. On the others
--                                               it holds a best-seller that fills the list.
--   customer_weeks_that_bought_an_own_product   "Buy again" only: how many of the buyers
--                                               bought the product at this place, where it
--                                               was one of their own
--   share_of_own_products_bought                "Buy again" only: the second divided by the
--                                               first. Of the own products that stood at
--                                               this place, the share that was bought again
--
-- The three columns about own products are empty for the best-seller list: that list does
-- not ask what a customer bought before.
--
-- A count of 1 to 9 customer-weeks is left empty, and so is every figure that rests on it.
with hits as (
    select
        list_order,
        place,
        count(*) as customer_weeks_that_bought_it,
        sum(case when from_own_purchases then 1 else 0 end)
            as customer_weeks_that_bought_an_own_product
    from {{ ref('fct_list_hits') }}
    group by list_order, place
),

how_many_buyers as (
    select count(*) as customer_weeks
    from {{ ref('int_list_buyers') }}
),

-- How many own products each buyer has on the list: all of them, or twelve if there are
-- more. int_own_products has one row for every product a buyer bought before.
own_products as (
    select
        customer_key,
        week_start,
        least(count(*), {{ var('list_places') }}) as own_products_on_the_list
    from {{ ref('int_own_products') }}
    group by customer_key, week_start
),

all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

-- A place holds an own product on every list with at least that many own products.
own_at_the_place as (
    select
        all_places.place,
        count(*) as customer_weeks_with_an_own_product
    from own_products
    inner join all_places
        on own_products.own_products_on_the_list >= all_places.place
    group by all_places.place
),

both_lists as (
    {{ all_lists() }}
),

-- Every list and place has a row, also a place where nobody bought the product.
complete as (
    select
        both_lists.list_order,
        all_places.place,
        how_many_buyers.customer_weeks,
        coalesce(hits.customer_weeks_that_bought_it, 0) as customer_weeks_that_bought_it,
        coalesce(own_at_the_place.customer_weeks_with_an_own_product, 0)
            as customer_weeks_with_an_own_product,
        coalesce(hits.customer_weeks_that_bought_an_own_product, 0)
            as customer_weeks_that_bought_an_own_product
    from both_lists
    cross join all_places
    cross join how_many_buyers
    left join hits
        on both_lists.list_order = hits.list_order
        and all_places.place = hits.place
    left join own_at_the_place
        on all_places.place = own_at_the_place.place
),

with_the_rule as (
    select
        complete.*,
        list_order = 2 as asks_for_own_products,
        customer_weeks = 0 or customer_weeks >= {{ var('smallest_group') }}
            as buyers_are_shown,
        customer_weeks_that_bought_it = 0
        or customer_weeks_that_bought_it >= {{ var('smallest_group') }} as hits_are_shown,
        customer_weeks_with_an_own_product = 0
        or customer_weeks_with_an_own_product >= {{ var('smallest_group') }}
            as own_products_are_shown,
        customer_weeks_that_bought_an_own_product = 0
        or customer_weeks_that_bought_an_own_product >= {{ var('smallest_group') }}
            as own_hits_are_shown
    from complete
)

select
    list_order,
    {{ list_name('list_order') }} as list_name,
    place,
    case when buyers_are_shown then customer_weeks end as customer_weeks,
    case when buyers_are_shown and hits_are_shown then customer_weeks_that_bought_it end
        as customer_weeks_that_bought_it,
    case
        when buyers_are_shown and hits_are_shown
            then customer_weeks_that_bought_it / nullif(customer_weeks, 0)
    end as share_that_bought_it,
    case
        when asks_for_own_products and own_products_are_shown
            then customer_weeks_with_an_own_product
    end as customer_weeks_with_an_own_product,
    case
        when asks_for_own_products and own_products_are_shown and own_hits_are_shown
            then customer_weeks_that_bought_an_own_product
    end as customer_weeks_that_bought_an_own_product,
    case
        when asks_for_own_products and own_products_are_shown and own_hits_are_shown
            then
                customer_weeks_that_bought_an_own_product
                / nullif(customer_weeks_with_an_own_product, 0)
    end as share_of_own_products_bought
from with_the_rule
