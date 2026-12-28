-- This check fails the build if the discount score of a week uses a purchase or a price
-- from the first day of that week or later. It guards the same rule as
-- features_use_only_purchases_from_before_the_cut_off.sql does for the features of stage 2.
--
-- It has two parts, and returns a row for everything that cannot be right.
--
-- Part 1: the pieces behind part 2 of the score. For every customer and every live week the
-- pieces are counted a second time, and in another way than fct_discount_scores counts
-- them. That table picks the purchases by their week. This check takes them day by day:
-- every purchase from 364 days before the first day of the week up to the day before it,
-- and no other. It returns
--
--   every customer and week for which the table has other pieces or other reduced pieces,
--   every row that only one of the two counts has, and
--   every such piece of a product that has no regular price for the week.
--
-- Part 2: the regular prices themselves (intermediate/int_regular_prices_before.sql). They
-- are not stored, so this check cannot compare a table. It goes through what a regular
-- price is by its rule, and counts again from the single purchases before the week:
--
--   the regular price is a price that the product was sold at before the week,
--   at least a tenth of the pieces sold before the week reached it, and
--   fewer than a tenth of them were sold above it.
--
-- Exactly one price of a product has all three. So a regular price that was found from a
-- price of the week itself, or of a later week, is reported here: it is no price of an
-- earlier piece, or the tenth does not fit. The check also reports a product that was sold
-- before the week and has no regular price, or more than one, and a regular price for a
-- product that was not sold before the week.
--
-- A test on made-up rows guards the rule a third way: it changes every purchase from the
-- first day of a week on and makes sure that no score of that week or of an earlier one
-- changes (tests/test_discount_score.py).
{%- set tenth = var('regular_price_top_percent') %}

with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

regular as (
    select
        week_start,
        article_id,
        regular_price
    from {{ ref('int_regular_prices_before') }}
),

-- Part 1. One row for each day, customer, product and price.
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

counted_again as (
    select
        live_weeks.week_start,
        by_day_and_customer.customer_key,
        sum(by_day_and_customer.pieces) as pieces,
        sum(
            case
                when
                    cast(
                        round(100 * by_day_and_customer.price / regular.regular_price)
                        as int64
                    ) <= {{ var('reduced_at_most_percent') }}
                    then by_day_and_customer.pieces
                else 0
            end
        ) as reduced_pieces,
        sum(case when regular.article_id is null then by_day_and_customer.pieces else 0 end)
            as pieces_without_regular_price
    from by_day_and_customer
    inner join live_weeks
        on by_day_and_customer.purchase_date < live_weeks.week_start
        and by_day_and_customer.purchase_date >= live_weeks.week_start - 364
    left join regular
        on live_weeks.week_start = regular.week_start
        and by_day_and_customer.article_id = regular.article_id
    group by live_weeks.week_start, by_day_and_customer.customer_key
),

-- Part 2. One row for each day, product and price.
by_day_and_product as (
    select
        purchase_date,
        article_id,
        price,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by purchase_date, article_id, price
),

-- Everything of a product that was sold before a live week, set against the regular price
-- that the product has for that week.
sold_before as (
    select
        live_weeks.week_start,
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
    inner join live_weeks
        on by_day_and_product.purchase_date < live_weeks.week_start
    left join regular
        on live_weeks.week_start = regular.week_start
        and by_day_and_product.article_id = regular.article_id
    group by live_weeks.week_start, by_day_and_product.article_id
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
    coalesce(scores.week_start, counted_again.week_start) as week_start,
    coalesce(scores.customer_key, counted_again.customer_key) as customer_key,
    cast(null as int64) as article_id,
    'the pieces of the 52 weeks before the week are not what the purchases say'
        as what_is_wrong
from {{ ref('fct_discount_scores') }} as scores
full outer join counted_again
    on scores.week_start = counted_again.week_start
    and scores.customer_key = counted_again.customer_key
where scores.customer_key is null
    or counted_again.customer_key is null
    or scores.pieces_last_52 != counted_again.pieces
    or scores.reduced_pieces_last_52 != counted_again.reduced_pieces
    or counted_again.pieces_without_regular_price != 0

union all

select
    sold_before.week_start,
    cast(null as int64) as customer_key,
    sold_before.article_id,
    'the regular price of a week does not follow its rule' as what_is_wrong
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
    'a product has a regular price for a week before which it was not sold'
        as what_is_wrong
from regular_counted
left join sold_before
    on regular_counted.week_start = sold_before.week_start
    and regular_counted.article_id = sold_before.article_id
where sold_before.article_id is null
