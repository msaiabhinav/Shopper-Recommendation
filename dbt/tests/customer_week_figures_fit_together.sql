-- The figures of one customer-week must fit together. This check returns the rows where they
-- do not:
--   a row without a piece, or with a spend of zero or less
--   fewer than 1 or more than 7 shopping days, or more shopping days than pieces
--   no product, or more different products than pieces
--   the pieces of the two sales channels do not add up to all pieces
--   a last day with a purchase that is not one of the seven days of the week
--   a spend in whole numbers that is far from the plain spend: more than half a billionth
--   of a price unit for each piece, which is the most that rounding can do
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
    or last_purchase_date is null
    or last_purchase_date < week_start
    or last_purchase_date > week_start + 6
    or spend_in_billionths is null
    or spend_in_billionths < 1
    or abs(spend_in_billionths - spend * 1000000000) > 0.5 * pieces + 0.001
