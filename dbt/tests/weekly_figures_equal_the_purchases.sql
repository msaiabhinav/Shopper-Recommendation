-- kpi_weekly is built from the customer-weeks. This check counts the same weeks a second
-- time, straight from the purchases, and returns every week where the two differ:
--
--   the pieces, the buying customers or the spend of the week
--   the pieces, the customers or the spend of one of the two sales channels
--   the two shares of channel 2
--   a week that is in one of the two tables only
--
-- The split by channel has to be empty in a week in which one channel had at least one
-- customer but fewer than ten (the number is "smallest_group" in dbt_project.yml). In every
-- other week it has to be there. The check returns a week that has it the wrong way round.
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
        sum(price) as spend,
        sum(case when sales_channel_id = 1 then 1 else 0 end) as pieces_channel_1,
        sum(case when sales_channel_id = 2 then 1 else 0 end) as pieces_channel_2,
        sum(case when sales_channel_id = 1 then price else 0 end) as spend_channel_1,
        sum(case when sales_channel_id = 2 then price else 0 end) as spend_channel_2,
        count(distinct case when sales_channel_id = 1 then customer_key end)
            as customers_channel_1,
        count(distinct case when sales_channel_id = 2 then customer_key end)
            as customers_channel_2
    from {{ ref('fct_purchases') }}
    group by week_start
),

with_the_rule as (
    select
        from_purchases.*,
        (customers_channel_1 = 0 or customers_channel_1 >= {{ var('smallest_group') }})
        and (customers_channel_2 = 0 or customers_channel_2 >= {{ var('smallest_group') }})
            as split_is_shown
    from from_purchases
),

calendar as (
    select
        sum(case when is_full_week then 1 else 0 end) as full_weeks,
        sum(case when data_year = 1 then 1 else 0 end) as weeks_in_year_1,
        sum(case when data_year = 2 then 1 else 0 end) as weeks_in_year_2
    from {{ ref('kpi_weekly') }}
)

select
    expected.week_start as week_in_the_purchases,
    weekly.week_start as week_in_kpi_weekly
from with_the_rule as expected
full outer join {{ ref('kpi_weekly') }} as weekly
    on expected.week_start = weekly.week_start
where expected.week_start is null
    or weekly.week_start is null
    or expected.pieces != weekly.pieces
    or expected.buying_customers != weekly.buying_customers
    or abs(expected.spend - weekly.spend) > 0.000000001 * expected.spend
    -- A week whose split is shown: every figure of both channels is there and is right.
    or (
        expected.split_is_shown
        and (
            weekly.pieces_channel_1 is null
            or weekly.pieces_channel_2 is null
            or weekly.spend_channel_1 is null
            or weekly.spend_channel_2 is null
            or weekly.customers_channel_1 is null
            or weekly.customers_channel_2 is null
            or weekly.share_of_pieces_channel_2 is null
            or weekly.share_of_spend_channel_2 is null
            or weekly.pieces_channel_1 != expected.pieces_channel_1
            or weekly.pieces_channel_2 != expected.pieces_channel_2
            or weekly.customers_channel_1 != expected.customers_channel_1
            or weekly.customers_channel_2 != expected.customers_channel_2
            or abs(weekly.spend_channel_1 - expected.spend_channel_1)
            > 0.000000001 * expected.spend
            or abs(weekly.spend_channel_2 - expected.spend_channel_2)
            > 0.000000001 * expected.spend
            or abs(weekly.share_of_pieces_channel_2 - expected.pieces_channel_2 / expected.pieces)
            > 0.000000001
            or abs(weekly.share_of_spend_channel_2 - expected.spend_channel_2 / expected.spend)
            > 0.000000001
        )
    )
    -- A week whose split is not shown: none of the eight figures is there.
    or (
        not expected.split_is_shown
        and (
            weekly.pieces_channel_1 is not null
            or weekly.pieces_channel_2 is not null
            or weekly.spend_channel_1 is not null
            or weekly.spend_channel_2 is not null
            or weekly.customers_channel_1 is not null
            or weekly.customers_channel_2 is not null
            or weekly.share_of_pieces_channel_2 is not null
            or weekly.share_of_spend_channel_2 is not null
        )
    )

union all

select
    cast(null as date) as week_in_the_purchases,
    cast(null as date) as week_in_kpi_weekly
from calendar
where full_weeks != 104
    or weeks_in_year_1 != 52
    or weeks_in_year_2 != 52
