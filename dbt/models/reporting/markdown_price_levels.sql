-- Markdown check: at how many different prices was a product sold?
--
-- One row per group of products: those that were only ever sold at one price, those sold at
-- two prices, and so on. For each group: how many products it has, how many pieces they
-- sold, and the share of each in the total.
--
-- A product that was sold at one price only can show no markdown. Products that were never
-- sold have no price at all and are not counted here.
with products as (
    select
        pieces,
        case
            when different_prices <= 5 then different_prices
            when different_prices <= 10 then 6
            when different_prices <= 20 then 7
            else 8
        end as price_levels_order
    from {{ ref('int_regular_prices') }}
),

by_group as (
    select
        price_levels_order,
        count(*) as products,
        sum(pieces) as pieces
    from products
    group by price_levels_order
)

select
    price_levels_order,
    case price_levels_order
        when 1 then '1 price'
        when 2 then '2 prices'
        when 3 then '3 prices'
        when 4 then '4 prices'
        when 5 then '5 prices'
        when 6 then '6 to 10 prices'
        when 7 then '11 to 20 prices'
        else 'More than 20 prices'
    end as price_levels,
    products,
    products / sum(products) over () as share_of_products,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces
from by_group
