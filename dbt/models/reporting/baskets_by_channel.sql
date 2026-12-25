-- Question 8: how much does a customer buy on one shopping day?
--
-- One row for the shopping days on which a customer used only channel 1, one for only
-- channel 2, one for the days with both, and one for all shopping days together. For each:
-- the average number of pieces and the average spend of a shopping day.
--
-- price_index compares the average price of a piece with the average price of all pieces,
-- which is 100.
with by_channel as (
    select
        channel_use_order,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('baskets_by_channel_and_size') }}
    group by channel_use_order
),

everything as (
    select
        4 as channel_use_order,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from by_channel
),

both_kinds as (
    select * from by_channel
    union all
    select * from everything
)

select
    both_kinds.channel_use_order,
    case both_kinds.channel_use_order
        when 1 then 'Only channel 1'
        when 2 then 'Only channel 2'
        when 3 then 'Both channels'
        else 'All shopping days'
    end as channel_use,
    both_kinds.shopping_days,
    both_kinds.shopping_days / everything.shopping_days as share_of_shopping_days,
    both_kinds.pieces,
    both_kinds.spend,
    both_kinds.pieces / both_kinds.shopping_days as pieces_per_shopping_day,
    both_kinds.spend / both_kinds.shopping_days as spend_per_shopping_day,
    100 * (both_kinds.spend / both_kinds.pieces) / (everything.spend / everything.pieces)
        as price_index
from both_kinds
cross join everything
