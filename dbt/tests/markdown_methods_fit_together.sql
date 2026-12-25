-- markdown_methods asks every piece three times whether it was reduced, once for each way
-- of finding the regular price. This check returns every row that cannot be right:
--
--   Reduced against the top tenth or against the early price, but not against the highest
--   price. The highest price of a product is at least as high as its two other regular
--   prices. So a piece that is reduced against one of those is reduced against the highest
--   price as well.
--   all_three_agree does not say what the three answers say.
--   A row without pieces. Only combinations that occur have a row.
select
    reduced_by_top_tenth,
    reduced_by_highest_price,
    reduced_by_early_price
from {{ ref('markdown_methods') }}
where (reduced_by_top_tenth and not reduced_by_highest_price)
    or (reduced_by_early_price and not reduced_by_highest_price)
    or all_three_agree != (
        reduced_by_top_tenth = reduced_by_highest_price
        and reduced_by_top_tenth = reduced_by_early_price
    )
    or pieces <= 0
