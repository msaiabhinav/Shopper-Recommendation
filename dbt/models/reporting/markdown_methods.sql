-- Markdown check: do three ways of finding the regular price tell the same story?
--
-- Every piece is asked three times whether it was reduced: against the regular price found
-- by the top tenth, against the highest price of the product, and against the most common
-- price of its first four weeks. int_regular_prices explains the three. One row per
-- combination of the three answers that occurs, with the pieces that got it.
--
-- Where all three agree, the answer does not depend on how the regular price was found.
--
-- A piece that is reduced against a lower regular price is also reduced against the highest
-- price. So five combinations can occur, not eight, and a check makes sure of it.
with by_answers as (
    select
        is_reduced as reduced_by_top_tenth,
        is_reduced_by_highest as reduced_by_highest_price,
        is_reduced_by_early as reduced_by_early_price,
        sum(pieces) as pieces
    from {{ ref('int_labelled_prices') }}
    group by is_reduced, is_reduced_by_highest, is_reduced_by_early
)

select
    reduced_by_top_tenth,
    reduced_by_highest_price,
    reduced_by_early_price,
    reduced_by_top_tenth = reduced_by_highest_price
    and reduced_by_top_tenth = reduced_by_early_price as all_three_agree,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces
from by_answers
