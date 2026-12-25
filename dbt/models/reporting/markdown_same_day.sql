-- Markdown check: does everybody pay the same price for a product on the same day?
--
-- A markdown is a price for everybody. On a day when a product is marked down, most of its
-- buyers pay the reduced price. A price that only one customer gets is something else, such
-- as a personal offer. This table looks at a "product day": one product in one sales channel
-- on one day. The price of the day is the price at which most of its pieces were sold.
--
-- One row per size of a product day, from a single piece to 50 pieces or more:
--
--   product_days                     how many product days had that size
--   product_days_with_one_price      on how many of them every piece cost exactly the same
--   pieces                           the pieces sold on them
--   pieces_at_day_price              how many of the pieces cost about the price of the day,
--                                    which means within 96 and 104 percent of it
--   reduced_pieces                   how many of the pieces were reduced
--   reduced_pieces_on_reduced_days   how many of the reduced pieces were bought on a day
--                                    whose price of the day was itself a reduced price
--
-- On a day with one piece, that piece is the price of the day, so such a day proves
-- nothing. The price of the day says something only where a product sold many pieces.
-- is_busy_day marks the rows for 10 pieces or more. The pass line on personal prices reads
-- only those rows.
with product_days as (
    select
        article_id,
        sales_channel_id,
        purchase_date,
        sum(pieces) as pieces,
        count(*) as different_prices,
        sum(case when is_at_day_price then pieces else 0 end) as pieces_at_day_price,
        sum(case when is_reduced then pieces else 0 end) as reduced_pieces,
        sum(case when is_reduced and day_is_reduced then pieces else 0 end)
            as reduced_pieces_on_reduced_days
    from {{ ref('int_labelled_prices') }}
    group by article_id, sales_channel_id, purchase_date
),

sized as (
    select
        pieces,
        different_prices,
        pieces_at_day_price,
        reduced_pieces,
        reduced_pieces_on_reduced_days,
        case
            when pieces = 1 then 1
            when pieces <= 4 then 2
            when pieces <= 9 then 3
            when pieces <= 19 then 4
            when pieces <= 49 then 5
            else 6
        end as day_size_order
    from product_days
),

by_size as (
    select
        day_size_order,
        count(*) as product_days,
        sum(case when different_prices = 1 then 1 else 0 end) as product_days_with_one_price,
        sum(pieces) as pieces,
        sum(pieces_at_day_price) as pieces_at_day_price,
        sum(reduced_pieces) as reduced_pieces,
        sum(reduced_pieces_on_reduced_days) as reduced_pieces_on_reduced_days
    from sized
    group by day_size_order
)

select
    day_size_order,
    case day_size_order
        when 1 then '1 piece'
        when 2 then '2 to 4 pieces'
        when 3 then '5 to 9 pieces'
        when 4 then '10 to 19 pieces'
        when 5 then '20 to 49 pieces'
        else '50 pieces or more'
    end as day_size,
    day_size_order >= 4 as is_busy_day,
    product_days,
    product_days_with_one_price,
    product_days_with_one_price / product_days as share_with_one_price,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces,
    pieces_at_day_price,
    pieces_at_day_price / pieces as share_at_day_price,
    reduced_pieces,
    reduced_pieces_on_reduced_days,
    reduced_pieces_on_reduced_days / nullif(reduced_pieces, 0) as share_on_reduced_days
from by_size
