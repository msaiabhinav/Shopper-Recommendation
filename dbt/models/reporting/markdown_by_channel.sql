-- Markdown check: are reduced prices as common in one sales channel as in the other?
--
-- One row per sales channel, over the whole time of the data: the pieces sold and how many
-- of them were reduced. The channels keep their numbers 1 and 2. Which one is the shop is
-- not confirmed.
with by_channel as (
    select
        sales_channel_id as sales_channel,
        sum(pieces) as pieces,
        sum(case when is_reduced then pieces else 0 end) as reduced_pieces
    from {{ ref('int_labelled_prices') }}
    group by sales_channel_id
)

select
    sales_channel,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces,
    reduced_pieces,
    reduced_pieces / pieces as share_reduced
from by_channel
