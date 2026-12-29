-- What the final list says a customer bought (fct_final_list, step 5.1) is counted here a
-- second time, day by day from the purchases themselves: the 364 days before the first day
-- of the week of the list, and no other day. The check is modelled on
-- discount_scores_count_only_earlier_purchases of step 3.3. It returns
--
--   a customer whose weeks with a purchase, pieces, different products or reduced pieces
--     differ from this count, a customer who bought in those days and is not on the list,
--     and a customer on the list who did not buy in them,
--   a customer for whom the view features_final_week counts other pieces, other weeks or
--     another last day of purchase than this count,
--   a product whose regular price for the week does not follow the rule "top tenth": put
--     all pieces of the product that were sold before the week in a line, the dearest
--     first, and take the price of the piece that ends the first tenth of the line, and
--   a product with a regular price for the week though it was not sold before it.
--
-- A piece is reduced if it cost 95 percent or less of the regular price of its product.
-- "Reduced" stays a guess: the check of step 1.3 said that a reduced price cannot be read
-- from the prices reliably.
{%- set tenth = var('regular_price_top_percent') %}

with final_week as (
    select week_start
    from {{ ref('int_final_list_weeks') }}
),

regular as (
    select
        week_start,
        article_id,
        regular_price
    from {{ ref('int_final_regular_prices') }}
),

by_day_and_customer as (
    select
        purchase_date,
        customer_key,
        article_id,
        price,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by purchase_date, customer_key, article_id, price
),

with_the_days as (
    select
        final_week.week_start,
        by_day_and_customer.customer_key,
        by_day_and_customer.article_id,
        by_day_and_customer.price,
        by_day_and_customer.pieces,
        {{ dbt.datediff('by_day_and_customer.purchase_date', 'final_week.week_start', 'day') }}
            as days_before
    from by_day_and_customer
    inner join final_week
        on by_day_and_customer.purchase_date < final_week.week_start
        and by_day_and_customer.purchase_date >= final_week.week_start - 364
),

counted_again as (
    select
        with_the_days.week_start,
        with_the_days.customer_key,
        sum(with_the_days.pieces) as pieces,
        count(distinct with_the_days.article_id) as different_products,
        -- Days 1 to 7 before the week are the week before it, days 8 to 14 the week before
        -- that one, and so on.
        count(distinct cast(floor((with_the_days.days_before - 1) / 7) as int64))
            as weeks_with_purchase,
        min(with_the_days.days_before) as days_since_last_purchase,
        sum(
            case
                when
                    cast(round(100 * with_the_days.price / regular.regular_price) as int64)
                    <= {{ var('reduced_at_most_percent') }}
                    then with_the_days.pieces
                else 0
            end
        ) as reduced_pieces,
        sum(case when regular.article_id is null then with_the_days.pieces else 0 end)
            as pieces_without_regular_price
    from with_the_days
    left join regular
        on with_the_days.week_start = regular.week_start
        and with_the_days.article_id = regular.article_id
    group by with_the_days.week_start, with_the_days.customer_key
),

by_day_and_product as (
    select
        purchase_date,
        article_id,
        price,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by purchase_date, article_id, price
),

sold_before as (
    select
        final_week.week_start,
        by_day_and_product.article_id,
        count(distinct regular.regular_price) as regular_prices,
        sum(by_day_and_product.pieces) as pieces,
        sum(
            case
                when by_day_and_product.price = regular.regular_price
                    then by_day_and_product.pieces
                else 0
            end
        ) as pieces_at_the_regular_price,
        sum(
            case
                when by_day_and_product.price >= regular.regular_price
                    then by_day_and_product.pieces
                else 0
            end
        ) as pieces_at_or_above,
        sum(
            case
                when by_day_and_product.price > regular.regular_price
                    then by_day_and_product.pieces
                else 0
            end
        ) as pieces_above
    from by_day_and_product
    inner join final_week
        on by_day_and_product.purchase_date < final_week.week_start
    left join regular
        on final_week.week_start = regular.week_start
        and by_day_and_product.article_id = regular.article_id
    group by final_week.week_start, by_day_and_product.article_id
),

regular_counted as (
    select
        week_start,
        article_id,
        count(*) as how_often
    from regular
    group by week_start, article_id
)

select
    coalesce(final_list.week_start, counted_again.week_start) as week_start,
    coalesce(final_list.customer_key, counted_again.customer_key) as customer_key,
    cast(null as int64) as article_id,
    'what a customer of the list bought in the 52 weeks before is not what the purchases say'
        as what_is_wrong
from {{ ref('fct_final_list') }} as final_list
full outer join counted_again
    on final_list.week_start = counted_again.week_start
    and final_list.customer_key = counted_again.customer_key
where final_list.customer_key is null
    or counted_again.customer_key is null
    or final_list.pieces_last_52 != counted_again.pieces
    or final_list.different_products_last_52 != counted_again.different_products
    or final_list.weeks_with_purchase_last_52 != counted_again.weeks_with_purchase
    or final_list.reduced_pieces_last_52 != counted_again.reduced_pieces
    or counted_again.pieces_without_regular_price != 0

union all

select
    coalesce(features.week_start, counted_again.week_start) as week_start,
    coalesce(features.customer_key, counted_again.customer_key) as customer_key,
    cast(null as int64) as article_id,
    'the features of the final week are not what the purchases before it say'
        as what_is_wrong
from {{ ref('features_final_week') }} as features
full outer join counted_again
    on features.week_start = counted_again.week_start
    and features.customer_key = counted_again.customer_key
where features.customer_key is null
    or counted_again.customer_key is null
    or features.pieces_last_52 != counted_again.pieces
    or features.weeks_with_purchase_last_52 != counted_again.weeks_with_purchase
    or features.days_since_last_purchase != counted_again.days_since_last_purchase

union all

select
    sold_before.week_start,
    cast(null as int64) as customer_key,
    sold_before.article_id,
    'the regular price of the final week does not follow its rule' as what_is_wrong
from sold_before
left join regular_counted
    on sold_before.week_start = regular_counted.week_start
    and sold_before.article_id = regular_counted.article_id
where regular_counted.how_often is null
    or regular_counted.how_often != 1
    or sold_before.regular_prices != 1
    or sold_before.pieces_at_the_regular_price < 1
    or 100 * sold_before.pieces_at_or_above < {{ tenth }} * sold_before.pieces
    or 100 * sold_before.pieces_above >= {{ tenth }} * sold_before.pieces

union all

select
    regular_counted.week_start,
    cast(null as int64) as customer_key,
    regular_counted.article_id,
    'a product has a regular price for the final week though it was not sold before it'
        as what_is_wrong
from regular_counted
left join sold_before
    on regular_counted.week_start = sold_before.week_start
    and regular_counted.article_id = sold_before.article_id
where sold_before.article_id is null
