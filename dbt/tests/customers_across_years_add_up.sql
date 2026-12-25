-- customers_across_years sorts the customers of the two years into kept, lost and new. This
-- check counts the buyers of each year a second time and returns a row if the groups do not
-- add up:
--
--   kept and lost together must be the customers who bought in year 1
--   kept and new together must be the customers who bought in year 2
--   the pieces and the spend of each year must equal that year in kpi_weekly
--   lost customers bought nothing in year 2, and new customers nothing in year 1
with buyers as (
    select
        count(distinct case when weeks.data_year = 1 then customer_weeks.customer_key end)
            as customers_year_1,
        count(distinct case when weeks.data_year = 2 then customer_weeks.customer_key end)
            as customers_year_2
    from {{ ref('fct_customer_week') }} as customer_weeks
    inner join {{ ref('kpi_weekly') }} as weeks
        on customer_weeks.week_start = weeks.week_start
),

yearly_totals as (
    select
        sum(case when data_year = 1 then pieces else 0 end) as pieces_year_1,
        sum(case when data_year = 2 then pieces else 0 end) as pieces_year_2,
        sum(case when data_year = 1 then spend else 0 end) as spend_year_1,
        sum(case when data_year = 2 then spend else 0 end) as spend_year_2
    from {{ ref('kpi_weekly') }}
),

from_the_groups as (
    select
        sum(case when group_order in (1, 2) then customers else 0 end) as customers_year_1,
        sum(case when group_order in (1, 3) then customers else 0 end) as customers_year_2,
        sum(pieces_year_1) as pieces_year_1,
        sum(pieces_year_2) as pieces_year_2,
        sum(spend_year_1) as spend_year_1,
        sum(spend_year_2) as spend_year_2,
        sum(case when group_order = 2 then pieces_year_2 else 0 end) as pieces_of_lost_in_year_2,
        sum(case when group_order = 3 then pieces_year_1 else 0 end) as pieces_of_new_in_year_1
    from {{ ref('customers_across_years') }}
)

select 'the groups do not add up to the two years' as what_is_wrong
from from_the_groups
cross join buyers
cross join yearly_totals
where from_the_groups.customers_year_1 != buyers.customers_year_1
    or from_the_groups.customers_year_2 != buyers.customers_year_2
    or from_the_groups.pieces_year_1 != yearly_totals.pieces_year_1
    or from_the_groups.pieces_year_2 != yearly_totals.pieces_year_2
    or abs(from_the_groups.spend_year_1 - yearly_totals.spend_year_1)
    > 0.000000001 * yearly_totals.spend_year_1
    or abs(from_the_groups.spend_year_2 - yearly_totals.spend_year_2)
    > 0.000000001 * yearly_totals.spend_year_2
    or from_the_groups.pieces_of_lost_in_year_2 != 0
    or from_the_groups.pieces_of_new_in_year_1 != 0
