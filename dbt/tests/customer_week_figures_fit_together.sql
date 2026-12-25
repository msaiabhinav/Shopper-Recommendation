-- The figures of one customer-week must fit together. This check returns the rows where they
-- do not:
--   a row without a piece, or with a spend of zero or less
--   fewer than 1 or more than 7 shopping days, or more shopping days than pieces
--   no product, or more different products than pieces
--   the pieces of the two sales channels do not add up to all pieces
select
    customer_key,
    week_start
from {{ ref('fct_customer_week') }}
where pieces < 1
    or spend <= 0
    or shopping_days < 1
    or shopping_days > 7
    or shopping_days > pieces
    or different_articles < 1
    or different_articles > pieces
    or pieces_channel_1 + pieces_channel_2 != pieces
