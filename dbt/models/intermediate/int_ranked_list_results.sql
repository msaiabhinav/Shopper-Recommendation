-- Stage 4, step 4.2: what each of the three lists did for each buyer of a judging week.
--
-- One row per customer who bought in a judging week, and per list (three rows for every
-- buyer of a week): 1 Best-sellers, 2 Buy again, 3 Ranked list.
--
--   bought_products          how many different products the customer bought in the week
--   products_found           how many of them stood on the list: the hits
--   average_precision_parts  the measure of the competition for this customer and list, as
--                            a whole number (int_list_results explains it)
--
-- The rows of the two simple lists are those of step 4.1, for the judging weeks only. The
-- rows of the ranked list are counted here in the same way, from the lists that the job
-- wrote and the purchases of the week. So the three lists are compared on the same buyers,
-- by the same read-outs.
with list_weeks as (
    select week_start
    from {{ ref('int_ranked_list_weeks') }}
),

buyers as (
    select
        buyers.customer_key,
        buyers.week_start,
        buyers.bought_products
    from {{ ref('int_list_buyers') }} as buyers
    inner join list_weeks
        on buyers.week_start = list_weeks.week_start
),

hits_in_order as (
    select
        customer_key,
        week_start,
        place,
        -- 1 for the first hit down the list, 2 for the second, and so on.
        row_number() over (
            partition by customer_key, week_start
            order by place
        ) as hit_number
    from {{ ref('int_ranked_list_hits') }}
),

found as (
    select
        customer_key,
        week_start,
        count(*) as products_found,
        -- The share of hits among the places up to each hit, times 27,720. A place is a
        -- number from 1 to 12, so the division leaves nothing over.
        sum(cast({{ var('precision_scale') }} * hit_number / place as int64))
            as precision_parts
    from hits_in_order
    group by customer_key, week_start
)

select
    simple.customer_key,
    simple.week_start,
    simple.list_order,
    simple.bought_products,
    simple.products_found,
    simple.average_precision_parts
from {{ ref('int_list_results') }} as simple
inner join list_weeks
    on simple.week_start = list_weeks.week_start

union all

select
    buyers.customer_key,
    buyers.week_start,
    3 as list_order,
    buyers.bought_products,
    coalesce(found.products_found, 0) as products_found,
    coalesce(
        cast(
            {{ var('precision_scale') }} * found.precision_parts
            / least(buyers.bought_products, {{ var('list_places') }}) as int64
        ),
        0
    ) as average_precision_parts
from buyers
left join found
    on buyers.customer_key = found.customer_key
    and buyers.week_start = found.week_start
