-- Stage 4, step 4.3: what each of the three lists did for each buyer of a live week.
--
-- One row per customer who bought in a live week, and per list (three rows for every buyer
-- of a week): 1 Best-sellers, 2 Buy again, 3 Ranked list.
--
--   bought_products          how many different products the customer bought in the week
--   products_found           how many of them stood on the list: the hits
--   average_precision_parts  the measure of the competition for this customer and list, as
--                            a whole number (int_list_results explains it)
--
-- All three lists are counted here in the same way, from the hits of int_judged_list_hits.
-- So they are compared on the same buyers, by the same read-outs as in steps 4.1 and 4.2.
with hits_in_order as (
    select
        customer_key,
        week_start,
        list_order,
        place,
        -- 1 for the first hit down the list, 2 for the second, and so on.
        row_number() over (
            partition by customer_key, week_start, list_order
            order by place
        ) as hit_number
    from {{ ref('int_judged_list_hits') }}
),

found as (
    select
        customer_key,
        week_start,
        list_order,
        count(*) as products_found,
        -- The share of hits among the places up to each hit, times 27,720. A place is a
        -- number from 1 to 12, so the division leaves nothing over.
        sum(cast({{ var('precision_scale') }} * hit_number / place as int64))
            as precision_parts
    from hits_in_order
    group by customer_key, week_start, list_order
),

three_lists as (
    {{ all_ranked_lists() }}
)

select
    buyers.customer_key,
    buyers.week_start,
    three_lists.list_order,
    buyers.bought_products,
    coalesce(found.products_found, 0) as products_found,
    coalesce(
        cast(
            {{ var('precision_scale') }} * found.precision_parts
            / least(buyers.bought_products, {{ var('list_places') }}) as int64
        ),
        0
    ) as average_precision_parts
from {{ ref('int_judged_list_buyers') }} as buyers
cross join three_lists
left join found
    on buyers.customer_key = found.customer_key
    and buyers.week_start = found.week_start
    and three_lists.list_order = found.list_order
