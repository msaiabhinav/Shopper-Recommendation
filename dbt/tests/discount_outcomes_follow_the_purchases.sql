-- fct_discount_outcomes says what every buyer of a live week bought in it: the pieces, the
-- pieces of products with a regular price on the first day of the week, and how many of
-- those were reduced (step 3.3). This check counts all three a second time and returns
-- every customer and week for which the table cannot be right:
--
--   a customer who bought in a live week has no row, or a row belongs to nobody who bought
--   the pieces are not the pieces of the customer-week in fct_customer_week
--   one of the three counts is not what the single purchases say
--   a customer has more pieces with a regular price than pieces, or more reduced pieces
--   than pieces with a regular price
--
-- How this check counts. The table picks the purchases of a week by the column week_start.
-- This check takes them day by day: every purchase from the first day of the week to the
-- sixth day after it, and no other.
with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

-- One row for each day, customer, product and price, from the first live week on.
by_day as (
    select
        purchase_date,
        customer_key,
        article_id,
        price,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    where purchase_date >= {{ day_of_the_groups() }}
    group by purchase_date, customer_key, article_id, price
),

counted_again as (
    select
        live_weeks.week_start,
        by_day.customer_key,
        sum(by_day.pieces) as pieces,
        sum(case when regular.article_id is null then 0 else by_day.pieces end)
            as pieces_with_regular_price,
        sum(
            case
                when
                    cast(round(100 * by_day.price / regular.regular_price) as int64)
                    <= {{ var('reduced_at_most_percent') }}
                    then by_day.pieces
                else 0
            end
        ) as reduced_pieces
    from by_day
    inner join live_weeks
        on by_day.purchase_date >= live_weeks.week_start
        and by_day.purchase_date <= live_weeks.week_start + 6
    left join {{ ref('int_regular_prices_before') }} as regular
        on live_weeks.week_start = regular.week_start
        and by_day.article_id = regular.article_id
    group by live_weeks.week_start, by_day.customer_key
),

-- The customer-weeks of the live weeks, from the table that the whole project counts
-- buyers from.
customer_weeks as (
    select
        bought.week_start,
        bought.customer_key,
        bought.pieces
    from {{ ref('fct_customer_week') }} as bought
    inner join live_weeks
        on bought.week_start = live_weeks.week_start
),

expected as (
    select
        coalesce(counted_again.week_start, customer_weeks.week_start) as week_start,
        coalesce(counted_again.customer_key, customer_weeks.customer_key) as customer_key,
        counted_again.pieces,
        counted_again.pieces_with_regular_price,
        counted_again.reduced_pieces,
        customer_weeks.pieces as pieces_of_the_customer_week
    from counted_again
    full outer join customer_weeks
        on counted_again.week_start = customer_weeks.week_start
        and counted_again.customer_key = customer_weeks.customer_key
),

found as (
    select
        week_start,
        customer_key,
        count(*) as how_often,
        min(pieces) as pieces,
        min(pieces_with_regular_price) as pieces_with_regular_price,
        min(reduced_pieces) as reduced_pieces
    from {{ ref('fct_discount_outcomes') }}
    group by week_start, customer_key
)

select
    coalesce(expected.week_start, found.week_start) as week_start,
    coalesce(expected.customer_key, found.customer_key) as customer_key
from expected
full outer join found
    on expected.week_start = found.week_start
    and expected.customer_key = found.customer_key
where expected.customer_key is null
    or found.customer_key is null
    or found.how_often != 1
    or found.pieces is distinct from expected.pieces
    or found.pieces is distinct from expected.pieces_of_the_customer_week
    or found.pieces_with_regular_price is distinct from expected.pieces_with_regular_price
    or found.reduced_pieces is distinct from expected.reduced_pieces
    or found.pieces < 1
    or found.pieces_with_regular_price > found.pieces
    or found.reduced_pieces > found.pieces_with_regular_price
    or found.reduced_pieces < 0
