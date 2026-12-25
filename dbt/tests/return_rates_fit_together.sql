-- return_rates says which share of a week's buyers comes back within 1, 2, 4, 8, 13, 26 and
-- 52 weeks. This check returns every row that cannot be right:
--
--   the number of customer-weeks is not the number of customer-weeks of year 1
--   more customers came back than there were, or fewer than none
--   fewer customers came back within a longer time than within a shorter one
--
-- It also returns a row if the table does not have exactly its seven rows.
with year_1 as (
    select count(*) as customer_weeks
    from {{ ref('fct_customer_week') }} as customer_weeks
    inner join {{ ref('kpi_weekly') }} as weeks
        on customer_weeks.week_start = weeks.week_start
    where weeks.data_year = 1
),

in_a_row as (
    select
        within_weeks,
        customer_weeks,
        came_back,
        lag(came_back) over (order by within_weeks) as came_back_in_a_shorter_time
    from {{ ref('return_rates') }}
)

select in_a_row.within_weeks
from in_a_row
cross join year_1
where in_a_row.customer_weeks != year_1.customer_weeks
    or in_a_row.came_back < 0
    or in_a_row.came_back > in_a_row.customer_weeks
    or in_a_row.came_back < in_a_row.came_back_in_a_shorter_time

union all

select -1 as within_weeks
from (select count(*) as found from in_a_row) as counted
where found != 7
