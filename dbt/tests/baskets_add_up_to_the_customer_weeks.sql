-- baskets_by_channel_and_size counts every shopping day once, by the sales channels used and
-- by the number of pieces. This check returns a row for everything that cannot be right:
--
--   its shopping days, pieces and spend are not those of the customer-weeks
--   a pair of channel use and basket size appears twice
--   the pieces of a row do not fit its basket size: for example a row for "2 pieces" must
--   hold exactly twice as many pieces as shopping days
with from_customer_weeks as (
    select
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
),

from_the_baskets as (
    select
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend,
        count(*) - count(distinct channel_use_order * 10 + basket_size_order) as pairs_that_repeat,
        sum(
            case
                when basket_size_order <= 5 and pieces != basket_size_order * shopping_days then 1
                when basket_size_order = 6 and pieces not between 6 * shopping_days and 9 * shopping_days then 1
                when basket_size_order = 7 and pieces < 10 * shopping_days then 1
                else 0
            end
        ) as rows_where_pieces_do_not_fit_the_size
    from {{ ref('baskets_by_channel_and_size') }}
)

select 'the baskets are not exactly the shopping days' as what_is_wrong
from from_the_baskets
cross join from_customer_weeks
where from_the_baskets.shopping_days != from_customer_weeks.shopping_days
    or from_the_baskets.pieces != from_customer_weeks.pieces
    or abs(from_the_baskets.spend - from_customer_weeks.spend)
    > 0.000000001 * from_customer_weeks.spend
    or from_the_baskets.pairs_that_repeat != 0
    or from_the_baskets.rows_where_pieces_do_not_fit_the_size != 0
