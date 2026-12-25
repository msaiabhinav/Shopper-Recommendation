-- kpi_weekly is built from the customer-weeks. This check counts the same weeks a second
-- time, straight from the purchases, and returns every week where the two differ:
--
--   the pieces, the buying customers or the spend of the week
--   the pieces or the spend of the two sales channels, which must add up to the week
--   a week that is in one of the two tables only
--
-- It also returns a row if the calendar is wrong: the data must have 104 full weeks, 52 in
-- each year.
--
-- Spend is a sum of numbers with many decimals, so it may differ by one part in a billion.
with from_purchases as (
    select
        week_start,
        count(*) as pieces,
        count(distinct customer_key) as buying_customers,
        sum(price) as spend
    from {{ ref('fct_purchases') }}
    group by week_start
),

calendar as (
    select
        sum(case when is_full_week then 1 else 0 end) as full_weeks,
        sum(case when data_year = 1 then 1 else 0 end) as weeks_in_year_1,
        sum(case when data_year = 2 then 1 else 0 end) as weeks_in_year_2
    from {{ ref('kpi_weekly') }}
)

select
    from_purchases.week_start as week_in_the_purchases,
    weekly.week_start as week_in_kpi_weekly
from from_purchases
full outer join {{ ref('kpi_weekly') }} as weekly
    on from_purchases.week_start = weekly.week_start
where from_purchases.week_start is null
    or weekly.week_start is null
    or from_purchases.pieces != weekly.pieces
    or from_purchases.buying_customers != weekly.buying_customers
    or abs(from_purchases.spend - weekly.spend) > 0.000000001 * from_purchases.spend
    or weekly.pieces_channel_1 + weekly.pieces_channel_2 != weekly.pieces
    or abs(weekly.spend_channel_1 + weekly.spend_channel_2 - weekly.spend)
    > 0.000000001 * weekly.spend

union all

select
    cast(null as date) as week_in_the_purchases,
    cast(null as date) as week_in_kpi_weekly
from calendar
where full_weeks != 104
    or weeks_in_year_1 != 52
    or weeks_in_year_2 != 52
