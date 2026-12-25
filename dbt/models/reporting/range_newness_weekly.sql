-- Question 10: how quickly does the range change?
--
-- One row per week of year 2: how many different products were sold in the week, how many of
-- them were sold for the very first time, and how many of the week's pieces came from
-- products that were new. "New" is counted four ways: first sold less than 4, 13, 26 or 52
-- weeks before.
--
-- How the age of a product is counted. The week of a product's first sale in the data is its
-- week 0. A product that was first sold three weeks before this week has been on sale for 3
-- weeks, so it counts as "under 4 weeks".
--
-- Why only year 2. The data starts in September 2018. For a week in year 1 nobody can tell
-- whether a product was first sold a year before or only looks new because the data starts
-- there. Every week of year 2 has at least 52 weeks of data before it. kpi_weekly explains
-- how the years are counted.
with product_weeks as (
    select
        article_id,
        week_start,
        count(*) as pieces
    from {{ ref('fct_purchases') }}
    group by article_id, week_start
),

first_sales as (
    select
        article_id,
        min(week_start) as first_week
    from product_weeks
    group by article_id
),

with_age as (
    select
        product_weeks.week_start,
        product_weeks.article_id,
        product_weeks.pieces,
        {{ dbt.datediff('first_sales.first_week', 'product_weeks.week_start', 'day') }} / 7
            as weeks_on_sale
    from product_weeks
    inner join first_sales
        on product_weeks.article_id = first_sales.article_id
),

by_week as (
    select
        with_age.week_start,
        count(*) as products_sold,
        sum(case when with_age.weeks_on_sale = 0 then 1 else 0 end) as products_first_sold,
        sum(with_age.pieces) as pieces,
        sum(case when with_age.weeks_on_sale < 4 then with_age.pieces else 0 end)
            as pieces_under_4_weeks,
        sum(case when with_age.weeks_on_sale < 13 then with_age.pieces else 0 end)
            as pieces_under_13_weeks,
        sum(case when with_age.weeks_on_sale < 26 then with_age.pieces else 0 end)
            as pieces_under_26_weeks,
        sum(case when with_age.weeks_on_sale < 52 then with_age.pieces else 0 end)
            as pieces_under_52_weeks
    from with_age
    inner join {{ ref('kpi_weekly') }} as weeks
        on with_age.week_start = weeks.week_start
    where weeks.data_year = 2
    group by with_age.week_start
)

select
    week_start,
    products_sold,
    products_first_sold,
    pieces,
    pieces_under_4_weeks,
    pieces_under_13_weeks,
    pieces_under_26_weeks,
    pieces_under_52_weeks,
    pieces_under_4_weeks / pieces as share_under_4_weeks,
    pieces_under_13_weeks / pieces as share_under_13_weeks,
    pieces_under_26_weeks / pieces as share_under_26_weeks,
    pieces_under_52_weeks / pieces as share_under_52_weeks
from by_week
