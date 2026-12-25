-- markdown_by_weeks_on_sale follows the products that were first sold in year 2 through the
-- weeks of their life. This check returns every row that cannot be right:
--
--   A number of weeks below 0 or above 51. Year 2 has 52 weeks, so a product first sold in
--   its first week is in week 51 of its life when the data ends.
--   More products than in week 0. Every product has a week 0, the week of its first sale,
--   so no later week can count more products.
--   Week 0 does not count as many products as range_newness_weekly found to be sold for the
--   first time in the weeks of year 2. Both tables count the same products.
--   Fewer pieces than products, more reduced pieces than pieces, or fewer than none.
--
-- The comparison of week 0 with range_newness_weekly stands apart from the rows, so that a
-- table without any row fails as well.
with week_0 as (
    -- One row in any case. Its figure is empty if the table has no row for week 0.
    select max(case when weeks_on_sale = 0 then products end) as products
    from {{ ref('markdown_by_weeks_on_sale') }}
),

first_sold_in_year_2 as (
    select sum(products_first_sold) as products
    from {{ ref('range_newness_weekly') }}
)

select by_weeks.weeks_on_sale
from {{ ref('markdown_by_weeks_on_sale') }} as by_weeks
cross join week_0
where by_weeks.weeks_on_sale not between 0 and 51
    or by_weeks.products > week_0.products
    or by_weeks.products <= 0
    or by_weeks.pieces < by_weeks.products
    or by_weeks.reduced_pieces < 0
    or by_weeks.reduced_pieces > by_weeks.pieces

union all

-- The table as a whole. It is shown as week -1, which no product can be in.
select -1 as weeks_on_sale
from week_0
cross join first_sold_in_year_2
where week_0.products is null
    or first_sold_in_year_2.products is null
    or week_0.products != first_sold_in_year_2.products
