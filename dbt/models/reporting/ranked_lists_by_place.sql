-- Stage 4, step 4.2: which places of the three lists are right, from 1 to 12.
--
-- A list has twelve places, and the first one is meant to be the best guess. This table
-- says, for each list and each place, how often the product that stood there was bought in
-- the week. One row per list and place: 3 times 12. Every figure adds up the 12 judging
-- weeks, so a customer who bought in three of the weeks counts three times: a customer-week.
--
--   list_order, list_name           1 Best-sellers, 2 Buy again, 3 Ranked list
--   place                           the place on the list, 1 to 12
--   customer_weeks                  the buyers of all weeks added up. Each of them has one
--                                   list of each kind.
--   customer_weeks_that_bought_it   how many of them bought the product that stood at this
--                                   place of their list
--   share_that_bought_it            the second divided by the first
--
-- ranked_lists_by_source says more about the places of the ranked list: from which source
-- the product at a place comes.
--
-- A count of 1 to 9 customer-weeks is left empty, and so is every figure that rests on it.
with list_weeks as (
    select week_start
    from {{ ref('int_ranked_list_weeks') }}
),

hits as (
    select
        simple.list_order,
        simple.place,
        count(*) as customer_weeks_that_bought_it
    from {{ ref('fct_list_hits') }} as simple
    inner join list_weeks
        on simple.week_start = list_weeks.week_start
    group by simple.list_order, simple.place

    union all

    select
        3 as list_order,
        place,
        count(*) as customer_weeks_that_bought_it
    from {{ ref('int_ranked_list_hits') }}
    group by place
),

how_many_buyers as (
    select count(*) as customer_weeks
    from {{ ref('int_list_buyers') }} as buyers
    inner join list_weeks
        on buyers.week_start = list_weeks.week_start
),

all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

three_lists as (
    {{ all_ranked_lists() }}
),

-- Every list and place has a row, also a place where nobody bought the product.
complete as (
    select
        three_lists.list_order,
        all_places.place,
        how_many_buyers.customer_weeks,
        coalesce(hits.customer_weeks_that_bought_it, 0) as customer_weeks_that_bought_it
    from three_lists
    cross join all_places
    cross join how_many_buyers
    left join hits
        on three_lists.list_order = hits.list_order
        and all_places.place = hits.place
),

with_the_rule as (
    select
        complete.*,
        customer_weeks = 0 or customer_weeks >= {{ var('smallest_group') }}
            as buyers_are_shown,
        customer_weeks_that_bought_it = 0
        or customer_weeks_that_bought_it >= {{ var('smallest_group') }} as hits_are_shown
    from complete
)

select
    list_order,
    {{ ranked_list_name('list_order') }} as list_name,
    place,
    case when buyers_are_shown then customer_weeks end as customer_weeks,
    case when buyers_are_shown and hits_are_shown then customer_weeks_that_bought_it end
        as customer_weeks_that_bought_it,
    case
        when buyers_are_shown and hits_are_shown
            then customer_weeks_that_bought_it / nullif(customer_weeks, 0)
    end as share_that_bought_it
from with_the_rule
