-- Markdown check: do reduced prices come late in the life of a product?
--
-- A markdown clears what is left of a product, so it comes after the product has been on
-- sale for a while. One row per number of weeks on sale, from 0 for the week of the first
-- sale up to 51: how many products were sold in such a week of their life, how many pieces,
-- and how many of the pieces were reduced.
--
-- Only products that were first sold in year 2 are counted. The data starts in September
-- 2018. For a product seen earlier, nobody can tell whether it was new then or only looks
-- new because the data starts there. A product first sold in year 2 was not sold for at
-- least a year before, so its first week in the data is taken as its first week on sale.
-- kpi_weekly explains how the years are counted.
--
-- The later rows rest on fewer products: only a product first sold early in year 2 can
-- reach a high number of weeks before the data ends.
with pieces_of_new_products as (
    select
        labelled.article_id,
        labelled.weeks_on_sale,
        labelled.pieces,
        labelled.is_reduced
    from {{ ref('int_labelled_prices') }} as labelled
    inner join {{ ref('kpi_weekly') }} as first_weeks
        on labelled.first_week = first_weeks.week_start
    where first_weeks.data_year = 2
),

by_weeks_on_sale as (
    select
        weeks_on_sale,
        count(distinct article_id) as products,
        sum(pieces) as pieces,
        sum(case when is_reduced then pieces else 0 end) as reduced_pieces
    from pieces_of_new_products
    group by weeks_on_sale
)

select
    weeks_on_sale,
    products,
    pieces,
    reduced_pieces,
    reduced_pieces / pieces as share_reduced
from by_weeks_on_sale
