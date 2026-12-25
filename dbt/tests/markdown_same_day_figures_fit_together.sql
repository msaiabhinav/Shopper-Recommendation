-- markdown_same_day counts product days by their number of pieces. A product day is one
-- product in one sales channel on one day. This check returns every row whose figures
-- cannot be right:
--
--   The pieces do not fit the size: a row for "2 to 4 pieces" must hold at least 2 and at
--   most 4 pieces for each of its product days.
--   A product day with one piece has one price, and that piece is the price of the day.
--   More product days with one price than product days.
--   Fewer pieces at the price of the day than product days: on every product day at least
--   one piece was sold at the price of the day, because that is how the price is found.
--   More pieces at the price of the day than pieces, more reduced pieces than pieces, or
--   more reduced pieces on reduced days than reduced pieces.
--   is_busy_day is not true exactly for 10 pieces or more.
with limits as (
    select
        same_day.*,
        case day_size_order
            when 1 then 1
            when 2 then 2
            when 3 then 5
            when 4 then 10
            when 5 then 20
            else 50
        end as fewest_pieces,
        case day_size_order
            when 1 then 1
            when 2 then 4
            when 3 then 9
            when 4 then 19
            when 5 then 49
        end as most_pieces
    from {{ ref('markdown_same_day') }} as same_day
)

select day_size_order
from limits
where day_size_order not between 1 and 6
    or product_days <= 0
    or pieces < fewest_pieces * product_days
    or pieces > most_pieces * product_days
    or (
        day_size_order = 1
        and (product_days_with_one_price != product_days or pieces_at_day_price != pieces)
    )
    or product_days_with_one_price > product_days
    or product_days_with_one_price < 0
    or pieces_at_day_price < product_days
    or pieces_at_day_price > pieces
    or reduced_pieces < 0
    or reduced_pieces > pieces
    or reduced_pieces_on_reduced_days < 0
    or reduced_pieces_on_reduced_days > reduced_pieces
    or is_busy_day != (day_size_order >= 4)
