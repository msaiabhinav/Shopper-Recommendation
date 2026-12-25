-- Markdown check: how far below the regular price were the pieces sold?
--
-- One row per whole percentage of the regular price, with the pieces sold at that
-- percentage. 100 is the regular price itself and 50 is half of it. A piece at 95 percent
-- or less counts as reduced. All prices from 105 percent on are added up in the row 105.
--
-- int_regular_prices says how the regular price of a product is found, and
-- int_labelled_prices how a price is turned into a percentage.
with capped as (
    select
        least(percent_of_regular, {{ var('above_at_least_percent') }}) as percent_of_regular_price,
        pieces
    from {{ ref('int_labelled_prices') }}
),

by_percent as (
    select
        percent_of_regular_price,
        sum(pieces) as pieces
    from capped
    group by percent_of_regular_price
)

select
    percent_of_regular_price,
    percent_of_regular_price <= {{ var('reduced_at_most_percent') }} as is_reduced,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces
from by_percent
