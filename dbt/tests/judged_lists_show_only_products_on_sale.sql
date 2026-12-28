-- The filter of the ranked list (step 4.2), for the lists of the live weeks (step 4.3): a
-- product that sold no piece in the four weeks before a week is not shown in that week. As
-- far as the data can tell, it is no longer on sale.
--
-- This check counts it by the day. It returns every product of a ranked list of a live
-- week that sold no piece in the 28 days before the first day of the week. A product that
-- was first sold in the week itself, or later, is caught as well: a list that holds it has
-- looked ahead.
with shown as (
    select distinct
        week_start,
        article_id
    from {{ ref('int_judged_ranked_lists') }}
),

sold_before as (
    select
        shown.week_start,
        shown.article_id,
        count(earlier.article_id) as pieces
    from shown
    left join {{ ref('fct_purchases') }} as earlier
        on shown.article_id = earlier.article_id
        and earlier.purchase_date < shown.week_start
        and earlier.purchase_date >= shown.week_start - {{ 7 * var('ranked_on_sale_weeks') }}
    group by shown.week_start, shown.article_id
)

select
    week_start,
    article_id,
    pieces
from sold_before
where pieces = 0
