-- baskets_by_size and baskets_by_channel are two ways to add up the same shopping days.
-- This check returns a row if they do not agree with the table they are built from:
--
--   the rows of baskets_by_size must add up to all shopping days, pieces and spend
--   the three channel rows of baskets_by_channel must add up to the same
--   and so must its fourth row, "All shopping days"
with detail as (
    select
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('baskets_by_channel_and_size') }}
),

added_up as (
    select
        'baskets_by_size' as result_table,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('baskets_by_size') }}

    union all

    select
        'baskets_by_channel, the three channel rows' as result_table,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('baskets_by_channel') }}
    where channel_use_order in (1, 2, 3)

    union all

    select
        'baskets_by_channel, the row for all shopping days' as result_table,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('baskets_by_channel') }}
    where channel_use_order = 4
)

select added_up.result_table
from added_up
cross join detail
where added_up.shopping_days is null
    or added_up.shopping_days != detail.shopping_days
    or added_up.pieces != detail.pieces
    or abs(added_up.spend - detail.spend) > 0.000000001 * detail.spend
