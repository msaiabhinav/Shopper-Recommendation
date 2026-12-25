-- Question 1: how do sales move from week to week?
--
-- One row per week: how many customers bought, on how many shopping days, how many pieces,
-- and what they spent, in total and for each of the two sales channels.
--
-- This table is also the calendar of the project. Every other answer that needs to know
-- which year or quarter a week belongs to looks it up here:
--
--   is_full_week      false only for the first week, which holds six days of data
--   data_year         1 for the first 52 full weeks, 2 for the last 52
--   week_of_year      1 to 52: the place of the week inside its year
--   quarter_of_year   1 to 4: thirteen weeks each
--
-- The years are counted back from the end of the data, like the weeks. Year 2 is the last 52
-- weeks, from 25 Sep 2019 to 22 Sep 2020. Year 1 is the 52 weeks before, from 26 Sep 2018 to
-- 24 Sep 2019. Week 1 of both years starts in the last days of September, so the same week
-- number means the same time of the year. The six days before year 1 belong to no year.
--
-- pieces_index and spend_index compare a week with the average full week, which is 100.
-- Spend is the prices added up, in the data's own price units. It is not a currency.
--
-- The split by sales channel is left empty in a week in which one channel had only a handful
-- of customers: at least one, but fewer than ten. A figure about so few people is not shown,
-- and the other channel's figures are left empty too, so that nobody can work the small ones
-- out from the week's totals. A week in which a channel had no customer at all keeps its
-- split: "nobody" says nothing about anybody.
{%- set day_after_the_data -%}
    (cast('{{ var("last_day_of_data") }}' as date) + 1)
{%- endset %}

with customer_weeks as (
    select
        week_start,
        count(*) as buying_customers,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend,
        sum(pieces_channel_1) as pieces_channel_1,
        sum(pieces_channel_2) as pieces_channel_2,
        sum(case when pieces_channel_1 > 0 then 1 else 0 end) as customers_channel_1,
        sum(case when pieces_channel_2 > 0 then 1 else 0 end) as customers_channel_2
    from {{ ref('fct_customer_week') }}
    group by week_start
),

-- The customer-weeks do not say what was spent in each channel, so that comes from the
-- purchases themselves.
spend_by_channel as (
    select
        week_start,
        sum(case when sales_channel_id = 1 then price else 0 end) as spend_channel_1,
        sum(case when sales_channel_id = 2 then price else 0 end) as spend_channel_2
    from {{ ref('fct_purchases') }}
    group by week_start
),

-- 1 for the last week of the data, 2 for the week before it, and so on up to 105.
counted_back as (
    select
        customer_weeks.week_start,
        customer_weeks.buying_customers,
        customer_weeks.shopping_days,
        customer_weeks.pieces,
        customer_weeks.spend,
        customer_weeks.pieces_channel_1,
        customer_weeks.pieces_channel_2,
        customer_weeks.customers_channel_1,
        customer_weeks.customers_channel_2,
        spend_by_channel.spend_channel_1,
        spend_by_channel.spend_channel_2,
        cast(
            {{ dbt.datediff('customer_weeks.week_start', day_after_the_data, 'day') }} / 7 as int
        ) as weeks_before_the_end
    from customer_weeks
    inner join spend_by_channel
        on customer_weeks.week_start = spend_by_channel.week_start
),

in_years as (
    select
        counted_back.*,
        weeks_before_the_end <= 104 as is_full_week,
        case
            when weeks_before_the_end <= 52 then 2
            when weeks_before_the_end <= 104 then 1
        end as data_year,
        case
            when weeks_before_the_end <= 52 then 53 - weeks_before_the_end
            when weeks_before_the_end <= 104 then 105 - weeks_before_the_end
        end as week_of_year
    from counted_back
),

-- The split by channel may be shown if each channel had no customer at all in the week, or
-- at least as many as the smallest group that a result may speak of.
with_the_rule as (
    select
        in_years.*,
        (customers_channel_1 = 0 or customers_channel_1 >= {{ var('smallest_group') }})
        and (customers_channel_2 = 0 or customers_channel_2 >= {{ var('smallest_group') }})
            as split_is_shown
    from in_years
)

select
    week_start,
    week_start + 6 as last_day,
    is_full_week,
    data_year,
    week_of_year,
    cast(floor((week_of_year - 1) / 13) as int) + 1 as quarter_of_year,
    buying_customers,
    shopping_days,
    pieces,
    spend,
    100 * pieces / avg(case when is_full_week then pieces end) over () as pieces_index,
    100 * spend / avg(case when is_full_week then spend end) over () as spend_index,
    case when split_is_shown then pieces_channel_1 end as pieces_channel_1,
    case when split_is_shown then pieces_channel_2 end as pieces_channel_2,
    case when split_is_shown then spend_channel_1 end as spend_channel_1,
    case when split_is_shown then spend_channel_2 end as spend_channel_2,
    case when split_is_shown then customers_channel_1 end as customers_channel_1,
    case when split_is_shown then customers_channel_2 end as customers_channel_2,
    case when split_is_shown then pieces_channel_2 / pieces end as share_of_pieces_channel_2,
    case when split_is_shown then spend_channel_2 / spend end as share_of_spend_channel_2
from with_the_rule
