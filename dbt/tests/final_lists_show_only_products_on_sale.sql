-- Every product on a list of the final list (step 5.1) was still sold in the four weeks
-- before the week of the list: the filter of step 4.2. This is the check
-- judged_lists_show_only_products_on_sale for the week of the final list. It returns every
-- product that stands on a list though not one piece of it was sold in those four weeks.
--
-- The days are counted here one by one, from the purchases themselves, and none of them
-- lies in the week of the list or after it.
with shown as (
    select distinct
        week_start,
        article_id
    from {{ ref('int_final_list_places') }}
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
