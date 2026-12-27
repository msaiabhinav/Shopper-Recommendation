-- Stage 4, step 4.1: the best-seller list of every week of the lists.
--
-- The simplest answer to "what should we show a customer?" is: what sells best right now.
-- This table holds that list for each of the 40 weeks of step 4.1 (int_list_weeks): the
-- twelve products that sold the most pieces in the week before. It is the same list for
-- every customer.
--
-- The rule, as it was written down before any list was tried on the real data:
--
--   1. Count the pieces of every product that were sold in the week before the week of the
--      list: the seven days that end on the day before its first day.
--   2. The product with the most pieces comes first.
--   3. Among products with equally many pieces, the one with the lower product number
--      comes first. The number says nothing about buying. It makes the list come out the
--      same on every build.
--   4. The list holds the first twelve (the setting "list_places" in dbt_project.yml).
--
-- The first day of the week of a list is its cut-off date: the list uses purchases before
-- that day and nothing after. A "product" is one row of dim_articles: one design in one
-- colour or pattern.
--
-- One row per week and place of the list:
--
--   week_start                  the Wednesday that starts the week the list is made for
--   place                       1 for the product that sold most, up to 12
--   article_id                  the product at that place
--   pieces_in_the_week_before   how many pieces of it were sold in the week before
--
-- Why the week before and not a longer time. In fashion the range changes fast: almost half
-- of the pieces of year 2 came from products that were first sold under 13 weeks before
-- (docs/findings.md, question 10). So the most recent full week says best what is selling
-- now. The owner can change it: "best_seller_weeks" in dbt_project.yml.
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

-- For each week of the lists: what was sold in the week before it, product by product.
sold_before as (
    select
        list_weeks.week_start,
        sold_in_a_week.article_id,
        sum(sold_in_a_week.pieces) as pieces_in_the_week_before
    from {{ ref('int_list_weeks') }} as list_weeks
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
