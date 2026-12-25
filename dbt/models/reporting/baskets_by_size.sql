-- Question 8: how much does a customer buy on one shopping day?
--
-- One row per basket size: how many shopping days had that many pieces, and which share of
-- all shopping days, of all pieces and of all spend they stand for. A shopping day is
-- everything one customer bought on one day.
with by_size as (
    select
        basket_size_order,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('baskets_by_channel_and_size') }}
    group by basket_size_order
)

select
    basket_size_order,
    case basket_size_order
        when 1 then '1 piece'
        when 2 then '2 pieces'
        when 3 then '3 pieces'
        when 4 then '4 pieces'
        when 5 then '5 pieces'
        when 6 then '6 to 9 pieces'
        else '10 pieces or more'
    end as basket_size,
    shopping_days,
    shopping_days / sum(shopping_days) over () as share_of_shopping_days,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces,
    spend,
    spend / sum(spend) over () as share_of_spend
from by_size
