-- The best-sellers of the week of the final list (step 5.1): the twelve products that sold
-- the most pieces in the seven days before the week from 23 Sep 2020.
--
-- This is the table fct_judged_best_sellers of step 4.3 for one more week, by the rule of
-- step 4.1. A level place goes to the lower product number. The best-sellers are one of
-- the three sources of the ranked list, and they fill a list that would be shorter than
-- twelve products.
--
--   week_start                  the week of the list
--   place                       the place among the best-sellers, 1 for the first
--   article_id                  the product
--   pieces_in_the_week_before   how many pieces of it were sold in the seven days before

with sold_in_a_week as (
    select
        week_start,
        article_id,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by week_start, article_id
),

sold_before as (
    select
        list_weeks.week_start,
        sold_in_a_week.article_id,
        sum(sold_in_a_week.pieces) as pieces_in_the_week_before
    from {{ ref('int_final_list_weeks') }} as list_weeks
    inner join sold_in_a_week
        -- Only what was sold before the cut-off date ...
        on sold_in_a_week.week_start < list_weeks.week_start
        -- ... in the week before it.
        and sold_in_a_week.week_start
        >= list_weeks.week_start - {{ 7 * var('best_seller_weeks') }}
    group by list_weeks.week_start, sold_in_a_week.article_id
),

in_order as (
    select
        week_start,
        article_id,
        pieces_in_the_week_before,
        row_number() over (
            partition by week_start
            order by pieces_in_the_week_before desc, article_id
        ) as place
    from sold_before
)

select
    week_start,
    place,
    article_id,
    pieces_in_the_week_before
from in_order
where place <= {{ var('list_places') }}
