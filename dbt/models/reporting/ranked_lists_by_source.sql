-- Stage 4, step 4.2: what the ranked list is made of, place by place.
--
-- The ranked list picks its twelve products from three sources. This table says, for each
-- source and each place of the list, on how many lists the place holds a product of that
-- source, and how often that product was bought in the week. One row per source and place:
-- 3 times 12. Every figure adds up the 12 judging weeks: a customer who bought in three of
-- the weeks has three lists and counts three times, a customer-week.
--
--   source_order, source_name           where the product comes from, as the purchases
--                                       before the week say it:
--                                       1 Bought before: the customer bought it in the
--                                         52 weeks before the week
--                                       2 Bought together: the customer did not, and it is
--                                         no best-seller of the week. Other customers
--                                         bought it on the same day as a product of this
--                                         customer.
--                                       3 Best-sellers: the customer did not buy it before,
--                                         and it is one of the twelve best-sellers of the
--                                         week
--   place                               the place on the list, 1 to 12
--   customer_weeks                      all lists: the buyers of all weeks added up
--   customer_weeks_with_the_source      on how many of the lists this place holds a
--                                       product of this source
--   share_of_customer_weeks             the second divided by the first
--   customer_weeks_that_bought_it       on how many of those lists the customer bought the
--                                       product at this place in the week
--   share_that_bought_it                that divided by customer_weeks_with_the_source: of
--                                       the products of this source at this place, the
--                                       share that was bought
--
-- "Bought together" holds exactly the products that neither simple list of step 4.1 could
-- have shown. The job does not write down which source brought a product. The split is
-- counted here from the purchases before the week (int_ranked_list_places).
--
-- A count of 1 to 9 customer-weeks is left empty, and so is every figure that rests on it.
with counted as (
    select
        source_order,
        place,
        count(*) as customer_weeks_with_the_source,
        sum(case when was_bought then 1 else 0 end) as customer_weeks_that_bought_it
    from {{ ref('int_ranked_list_places') }}
    group by source_order, place
),

how_many_lists as (
    select count(*) as customer_weeks
    from {{ source('ml', 'recommendations') }}
),

three_sources as (
    {{ all_sources() }}
),

all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

-- Every source and place has a row, also a place where the source has no product.
complete as (
    select
        three_sources.source_order,
        all_places.place,
        how_many_lists.customer_weeks,
        coalesce(counted.customer_weeks_with_the_source, 0)
            as customer_weeks_with_the_source,
        coalesce(counted.customer_weeks_that_bought_it, 0) as customer_weeks_that_bought_it
    from three_sources
    cross join all_places
    cross join how_many_lists
    left join counted
        on three_sources.source_order = counted.source_order
        and all_places.place = counted.place
),

with_the_rule as (
    select
        complete.*,
        customer_weeks = 0 or customer_weeks >= {{ var('smallest_group') }}
            as lists_are_shown,
        customer_weeks_with_the_source = 0
        or customer_weeks_with_the_source >= {{ var('smallest_group') }}
            as the_source_is_shown,
        customer_weeks_that_bought_it = 0
        or customer_weeks_that_bought_it >= {{ var('smallest_group') }} as hits_are_shown
    from complete
)

select
    source_order,
    {{ source_name('source_order') }} as source_name,
    place,
    case when lists_are_shown then customer_weeks end as customer_weeks,
    case when lists_are_shown and the_source_is_shown then customer_weeks_with_the_source end
        as customer_weeks_with_the_source,
    case
        when lists_are_shown and the_source_is_shown
            then customer_weeks_with_the_source / nullif(customer_weeks, 0)
    end as share_of_customer_weeks,
    case
        when lists_are_shown and the_source_is_shown and hits_are_shown
            then customer_weeks_that_bought_it
    end as customer_weeks_that_bought_it,
    case
        when lists_are_shown and the_source_is_shown and hits_are_shown
            then customer_weeks_that_bought_it / nullif(customer_weeks_with_the_source, 0)
    end as share_that_bought_it
from with_the_rule
