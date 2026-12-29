-- Step 5.1, what the lists of the final list are made of: for each place of a list, how
-- many customers have a product of each source there.
--
-- A product of a ranked list comes from one of three sources, by the rule of step 4.2
-- (dbt/macros/names_of_the_ranked_lists.sql):
--
--   1   Bought before     the customer bought the product in the 52 weeks before the week
--   2   Bought together   other customers bought it on the same day as a product of this
--                         customer, and the customer did not buy it before
--   3   Best-sellers      one of the twelve best-sellers of the week before, which the
--                         customer did not buy before
--
-- One row for each source and each of the twelve places.
--
--   source_order, source_name   the source
--   place                       the place on the list, 1 for the product the model put first
--   customers                   how many customers have a list
--   customers_with_the_source   how many of them have a product of this source at this place
--   share_of_customers          that number as a share of the customers with a list
--
-- Nobody was shown one of these lists, and nobody can ever check them against what was
-- bought: the week of the list lies after the data. How well a list of this kind finds
-- what a buyer buys was judged on the 12 live weeks (docs/judged_lists.md).
--
-- A count of 1 to 9 customers is not shown, and neither is a share that is built on one.

with counted as (
    select
        source_order,
        place,
        count(*) as customers_with_the_source
    from {{ ref('final_list_products') }}
    group by source_order, place
),

how_many_lists as (
    select count(*) as customers
    from {{ source('ml', 'final_recommendations') }}
),

three_sources as (
    {{ all_sources() }}
),

all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

complete as (
    select
        three_sources.source_order,
        all_places.place,
        how_many_lists.customers,
        coalesce(counted.customers_with_the_source, 0) as customers_with_the_source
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
        {{ count_may_be_shown('customers') }} as lists_are_shown,
        {{ count_may_be_shown('customers_with_the_source') }} as the_source_is_shown
    from complete
)

select
    source_order,
    {{ source_name('source_order') }} as source_name,
    place,
    case when lists_are_shown then customers end as customers,
    case when lists_are_shown and the_source_is_shown then customers_with_the_source end
        as customers_with_the_source,
    case
        when lists_are_shown and the_source_is_shown
            then customers_with_the_source / nullif(customers, 0)
    end as share_of_customers
from with_the_rule
