-- sales_year_on_year puts the two years side by side, by quarter and for the whole year.
-- This check returns a row for every figure that does not add up:
--
--   the four quarters of a year must add up to the row of the whole year
--   the row of the whole year must equal the 52 weeks of that year in kpi_weekly
--
-- This holds for shopping days, pieces and spend. It does not hold for buying customers: a
-- customer who bought in two quarters counts once in each of them and once in the year. So
-- for customers the check only asks that the year has no more than its quarters together
-- and no fewer than its largest quarter.
with quarters as (
    select
        sum(shopping_days_year_1) as shopping_days_year_1,
        sum(shopping_days_year_2) as shopping_days_year_2,
        sum(pieces_year_1) as pieces_year_1,
        sum(pieces_year_2) as pieces_year_2,
        sum(spend_year_1) as spend_year_1,
        sum(spend_year_2) as spend_year_2,
        sum(buying_customers_year_1) as customers_added_up_year_1,
        sum(buying_customers_year_2) as customers_added_up_year_2,
        max(buying_customers_year_1) as customers_largest_quarter_year_1,
        max(buying_customers_year_2) as customers_largest_quarter_year_2,
        count(*) as quarters
    from {{ ref('sales_year_on_year') }}
    where period_order between 1 and 4
),

whole_year as (
    select *
    from {{ ref('sales_year_on_year') }}
    where period_order = 5
),

weeks as (
    select
        sum(case when data_year = 1 then shopping_days else 0 end) as shopping_days_year_1,
        sum(case when data_year = 2 then shopping_days else 0 end) as shopping_days_year_2,
        sum(case when data_year = 1 then pieces else 0 end) as pieces_year_1,
        sum(case when data_year = 2 then pieces else 0 end) as pieces_year_2,
        sum(case when data_year = 1 then spend else 0 end) as spend_year_1,
        sum(case when data_year = 2 then spend else 0 end) as spend_year_2
    from {{ ref('kpi_weekly') }}
)

select 'the quarters do not add up to the year' as what_is_wrong
from quarters
cross join whole_year
where quarters.quarters != 4
    or quarters.shopping_days_year_1 != whole_year.shopping_days_year_1
    or quarters.shopping_days_year_2 != whole_year.shopping_days_year_2
    or quarters.pieces_year_1 != whole_year.pieces_year_1
    or quarters.pieces_year_2 != whole_year.pieces_year_2
    or abs(quarters.spend_year_1 - whole_year.spend_year_1) > 0.000000001 * whole_year.spend_year_1
    or abs(quarters.spend_year_2 - whole_year.spend_year_2) > 0.000000001 * whole_year.spend_year_2
    or whole_year.buying_customers_year_1 > quarters.customers_added_up_year_1
    or whole_year.buying_customers_year_2 > quarters.customers_added_up_year_2
    or whole_year.buying_customers_year_1 < quarters.customers_largest_quarter_year_1
    or whole_year.buying_customers_year_2 < quarters.customers_largest_quarter_year_2

union all

select 'the year does not equal its weeks' as what_is_wrong
from weeks
cross join whole_year
where weeks.shopping_days_year_1 != whole_year.shopping_days_year_1
    or weeks.shopping_days_year_2 != whole_year.shopping_days_year_2
    or weeks.pieces_year_1 != whole_year.pieces_year_1
    or weeks.pieces_year_2 != whole_year.pieces_year_2
    or abs(weeks.spend_year_1 - whole_year.spend_year_1) > 0.000000001 * whole_year.spend_year_1
    or abs(weeks.spend_year_2 - whole_year.spend_year_2) > 0.000000001 * whole_year.spend_year_2

union all

-- Without the row of the whole year the two comparisons above would find nothing to compare.
select 'the row of the whole year is missing or is there twice' as what_is_wrong
from (select count(*) as found from whole_year) as counted
where found != 1
