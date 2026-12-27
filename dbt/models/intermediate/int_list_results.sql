-- Stage 4, step 4.1: what each of the two simple lists did for each buyer of a week.
--
-- One row per customer who bought in a week of the lists, and per list (two rows for every
-- buyer of a week):
--
--   bought_products          how many different products the customer bought in the week
--   products_found           how many of them stood on the list: the hits
--   own_products_found       how many of the hits were products the customer had bought
--                            before. Always 0 for the best-seller list.
--   average_precision_parts  the measure of the competition for this customer and list, as
--                            a whole number. See below.
--
-- The measure of the competition. H&M published the data for a competition on Kaggle, which
-- asked for twelve products for each customer and judged the lists by "mean average
-- precision at 12". For one customer it works like this. Go down the list. At every place
-- where the product was bought, write down which share of the places up to there were hits:
-- a hit at place 1 gives 1/1, a second hit at place 3 gives 2/3. Add those shares up and
-- divide by the number of different products the customer bought, or by 12 if they bought
-- more. A list with a hit at the top scores higher than one with the same hit at the
-- bottom. The mean over all buyers is the measure.
--
-- The shares are fractions with 1 to 12 below the line. So each is multiplied by 27,720,
-- the smallest number that 1 to 12 all divide (the setting "precision_scale"), which gives
-- a whole number. The division at the end is done in the same way. A customer's value is
-- stored as so many parts of 27,720 times 27,720. Whole numbers add up to the same total in
-- any order, so the measure comes out the same on every build.
with hits_in_order as (
    select
        customer_key,
        week_start,
        list_order,
        place,
        from_own_purchases,
        -- 1 for the first hit down the list, 2 for the second, and so on.
        row_number() over (
            partition by customer_key, week_start, list_order
            order by place
        ) as hit_number
    from {{ ref('fct_list_hits') }}
),

found as (
    select
        customer_key,
        week_start,
        list_order,
        count(*) as products_found,
        sum(case when from_own_purchases then 1 else 0 end) as own_products_found,
        -- The share of hits among the places up to each hit, times 27,720. A place is a
        -- number from 1 to 12, so the division leaves nothing over.
        sum(cast({{ var('precision_scale') }} * hit_number / place as int64))
            as precision_parts
    from hits_in_order
    group by customer_key, week_start, list_order
),

both_lists as (
    {{ all_lists() }}
)

select
    buyers.customer_key,
    buyers.week_start,
    both_lists.list_order,
    buyers.bought_products,
    coalesce(found.products_found, 0) as products_found,
    coalesce(found.own_products_found, 0) as own_products_found,
    coalesce(
        cast(
            {{ var('precision_scale') }} * found.precision_parts
            / least(buyers.bought_products, {{ var('list_places') }}) as int64
        ),
        0
    ) as average_precision_parts
from {{ ref('int_list_buyers') }} as buyers
cross join both_lists
left join found
    on buyers.customer_key = found.customer_key
    and buyers.week_start = found.week_start
    and both_lists.list_order = found.list_order
