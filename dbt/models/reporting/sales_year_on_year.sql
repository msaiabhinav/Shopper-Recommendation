-- Question 2: did the second year sell more than the first?
--
-- One row per quarter of the year, and one row for the whole year. Each row puts the two
-- years of the data side by side and says how much the second year differs from the first.
-- A change of 0.05 means 5% more, and -0.05 means 5% less.
--
-- A quarter is thirteen weeks. The years start in the last days of September, so:
--
--   quarter 1   late September to late December
--   quarter 2   late December to late March
--   quarter 3   late March to late June
--   quarter 4   late June to late September
--
-- kpi_weekly explains how the years are counted. Buying customers are counted once per
-- period, however often they bought in it. That is why this table reads the customer-weeks
-- and does not simply add up the weekly figures.
with customer_weeks as (
    select
        weeks.data_year,
        weeks.quarter_of_year,
        weeks.week_start,
        customer_weeks.customer_key,
        customer_weeks.shopping_days,
        customer_weeks.pieces,
        customer_weeks.spend
    from {{ ref('fct_customer_week') }} as customer_weeks
    inner join {{ ref('kpi_weekly') }} as weeks
        on customer_weeks.week_start = weeks.week_start
    where weeks.data_year is not null
),

quarters as (
    select
        quarter_of_year as period_order,
        data_year,
        min(week_start) as first_day,
        count(distinct customer_key) as buying_customers,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from customer_weeks
    group by quarter_of_year, data_year
),

whole_years as (
    select
        5 as period_order,
        data_year,
        min(week_start) as first_day,
        count(distinct customer_key) as buying_customers,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from customer_weeks
    group by data_year
),

periods as (
    select * from quarters
    union all
    select * from whole_years
),

side_by_side as (
    select
        period_order,
        min(case when data_year = 1 then first_day end) as first_day_year_1,
        min(case when data_year = 2 then first_day end) as first_day_year_2,
        sum(case when data_year = 1 then buying_customers else 0 end) as buying_customers_year_1,
        sum(case when data_year = 2 then buying_customers else 0 end) as buying_customers_year_2,
        sum(case when data_year = 1 then shopping_days else 0 end) as shopping_days_year_1,
        sum(case when data_year = 2 then shopping_days else 0 end) as shopping_days_year_2,
        sum(case when data_year = 1 then pieces else 0 end) as pieces_year_1,
        sum(case when data_year = 2 then pieces else 0 end) as pieces_year_2,
        sum(case when data_year = 1 then spend else 0 end) as spend_year_1,
        sum(case when data_year = 2 then spend else 0 end) as spend_year_2
    from periods
    group by period_order
)

select
    period_order,
    case period_order
        when 1 then 'Quarter 1'
        when 2 then 'Quarter 2'
        when 3 then 'Quarter 3'
        when 4 then 'Quarter 4'
        else 'Whole year'
    end as period_name,
    first_day_year_1,
    first_day_year_2,
    buying_customers_year_1,
    buying_customers_year_2,
    buying_customers_year_2 / nullif(buying_customers_year_1, 0) - 1 as change_in_buying_customers,
    shopping_days_year_1,
    shopping_days_year_2,
    shopping_days_year_2 / nullif(shopping_days_year_1, 0) - 1 as change_in_shopping_days,
    pieces_year_1,
    pieces_year_2,
    pieces_year_2 / nullif(pieces_year_1, 0) - 1 as change_in_pieces,
    spend_year_1,
    spend_year_2,
    spend_year_2 / nullif(spend_year_1, 0) - 1 as change_in_spend
from side_by_side
