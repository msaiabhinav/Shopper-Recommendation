-- Stage 4, step 4.3: the best-seller list of every live week.
--
-- Step 4.3 judges the three lists of stage 4 on the 12 live weeks (int_judged_list_weeks).
-- This table holds the best-seller list of each of those weeks, made by the rule of
-- step 4.1 (fct_best_sellers has it in full, with the reasons):
--
--   1. Count the pieces of every product that were sold in the week before the week of the
--      list: the seven days that end on the day before its first day.
--   2. The product with the most pieces comes first.
--   3. Among products with equally many pieces, the one with the lower product number
--      comes first.
--   4. The list holds the first twelve (the setting "list_places" in dbt_project.yml).
--
-- fct_best_sellers holds the lists of the 40 weeks before the live weeks, and it is left as
-- step 4.1 built it. So the lists of the live weeks have a table of their own.
--
-- One row per live week and place of the list:
--
--   week_start                  the Wednesday that starts the week the list is made for
--   place                       1 for the product that sold most, up to 12
--   article_id                  the product at that place
--   pieces_in_the_week_before   how many pieces of it were sold in the week before
--
-- The week before the first live week is the last week before the live weeks. The week
-- before any later live week is a live week itself: when its list is made, it is the past.
--
-- Everything that is counted and sorted here is a whole number.
with sold_in_a_week as (
    select
        week_start,
        article_id,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by week_start, article_id
),

-- For each live week: what was sold in the week before it, product by product.
sold_before as (
    select
        list_weeks.week_start,
        sold_in_a_week.article_id,
        sum(sold_in_a_week.pieces) as pieces_in_the_week_before
    from {{ ref('int_judged_list_weeks') }} as list_weeks
    inner join sold_in_a_week
        -- Only weeks of purchases that ended before the cut-off date, ...
        on sold_in_a_week.week_start < list_weeks.week_start
        -- ... and that began at most one week before it.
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
