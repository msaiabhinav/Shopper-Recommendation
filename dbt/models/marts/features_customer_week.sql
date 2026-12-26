-- What is known about a customer on the cut-off date of a week: the features of stage 2.
--
-- One row per customer and week that is predicted. week_start is the first day of that week
-- and its cut-off date. Every figure in the row is counted from the customer's purchases in
-- the 52 weeks before that day. Nothing from the cut-off date on is used. A model that is
-- given these rows knows what the retailer would have known on that morning, and no more.
--
-- Who has a row. A customer who bought at least one piece in the 52 weeks before the cut-off
-- date. Somebody who never bought before, or not for a year, has no row for that week:
-- purchases are all that is known about a customer, and there are none to describe them.
--
-- Which weeks. The 52 weeks of year 2 (intermediate/int_target_weeks.sql).
--
--   days_since_last_purchase         from the last day with a purchase to the cut-off date.
--                                    1 means: bought on the day before. 364 at most.
--   weeks_since_first_purchase       how many weeks before the cut-off date the first
--                                    purchase of the 52 weeks was. 1 to 52.
--
--   For each of the last 4, 13 and 52 weeks before the cut-off date:
--   weeks_with_purchase_last_N       in how many of these weeks the customer bought
--   shopping_days_last_N             on how many different days
--   pieces_last_N                    how many pieces
--   spend_in_billionths_last_N       what they spent, as a whole number of billionths of a
--                                    price unit. It is not an amount in a currency.
--
--   pieces_channel_2_last_52         how many of the pieces of the 52 weeks came through
--                                    sales channel 2. The others came through channel 1.
--   weeks_with_purchase_a_year_ago   in how many of the four weeks that began a year before
--                                    this week the customer bought: the same week a year
--                                    earlier and the three after it. 0 to 4.
--
-- Every figure is a whole number, so the table comes out the same on every build. A ratio,
-- such as the average price of a piece, can be worked out from two of them.
--
-- Why this is a view. A view is a saved query: BigQuery stores nothing for it and works the
-- rows out from fct_customer_week whenever somebody reads it. Stored as a table, these rows
-- would take more room than BigQuery keeps for free.
--
-- How the cut-off date is kept. The join below pairs a week of purchases only with the weeks
-- that come after it. Every figure is added up from those pairs, so none of them can hold a
-- purchase from the cut-off date on. Three tests make sure that this stays true: see
-- dbt/tests/features_use_only_purchases_from_before_the_cut_off.sql.
{{ config(materialized='view') }}

with purchases_before as (
    select
        weeks.week_start,
        bought.customer_key,
        -- 1 for the week that ends on the day before the cut-off date, 52 for the week that
        -- began a year before it.
        cast(
            {{ dbt.datediff('bought.week_start', 'weeks.week_start', 'day') }} / 7 as int64
        ) as weeks_before,
        bought.last_purchase_date,
        bought.shopping_days,
        bought.pieces,
        bought.pieces_channel_2,
        bought.spend_in_billionths
    from {{ ref('int_target_weeks') }} as weeks
    inner join {{ ref('fct_customer_week') }} as bought
        -- Only weeks of purchases that ended before the cut-off date, ...
        on bought.week_start < weeks.week_start
        -- ... and that began at most 52 weeks before it.
        and bought.week_start >= weeks.week_start - {{ 7 * 52 }}
)

select
    customer_key,
    week_start,
    {{ dbt.datediff('max(last_purchase_date)', 'week_start', 'day') }}
        as days_since_last_purchase,
    max(weeks_before) as weeks_since_first_purchase,
    {%- for weeks in [4, 13, 52] %}
    sum(case when weeks_before <= {{ weeks }} then 1 else 0 end)
        as weeks_with_purchase_last_{{ weeks }},
    sum(case when weeks_before <= {{ weeks }} then shopping_days else 0 end)
        as shopping_days_last_{{ weeks }},
    sum(case when weeks_before <= {{ weeks }} then pieces else 0 end)
        as pieces_last_{{ weeks }},
    sum(case when weeks_before <= {{ weeks }} then spend_in_billionths else 0 end)
        as spend_in_billionths_last_{{ weeks }},
    {%- endfor %}
    sum(pieces_channel_2) as pieces_channel_2_last_52,
    -- Weeks 49 to 52 before the cut-off date are the four weeks that began a year before
    -- the week that is predicted.
    sum(case when weeks_before >= 49 then 1 else 0 end) as weeks_with_purchase_a_year_ago
from purchases_before
group by customer_key, week_start
