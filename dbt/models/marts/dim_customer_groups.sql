-- Stage 2B: who the customers are. Every customer of the customer file in exactly one group,
-- as the retailer would have seen them on the morning of the day of the groups.
--
-- A marketing team cannot speak to more than a million customers one by one. It speaks to
-- groups: the customers who buy all the time, the ones who have just arrived, the ones who
-- are slipping away. This table says for every customer which group they are in, and holds
-- the few counts that decide it.
--
-- The day of the groups is the first day of the first live week, 1 Jul 2020
-- (macros/day_of_the_groups.sql). It is a cut-off date: a group is worked out from purchases
-- before that day and from nothing after. "The last 52 weeks" below are the 52 weeks before
-- that day. A week runs from Wednesday to Tuesday.
--
-- The rules. The first one that fits gives the group:
--
--   No purchase yet   no purchase before the day of the groups
--   Gone              bought before, but not in the last 52 weeks
--   Slipping away     bought in the last 52 weeks, but not in the last 26
--   New               every purchase of the last 52 weeks was in the last 13 weeks, and
--                     there is none before the 52 weeks
--   Back              every purchase of the last 52 weeks was in the last 13 weeks, and the
--                     customer had bought before the 52 weeks
--   Frequent          bought in 12 or more of the last 52 weeks
--   Regular           bought in 4 to 11 of the last 52 weeks
--   Occasional        bought in 1 to 3 of the last 52 weeks
--
-- The four limits (12 weeks, 4 weeks, 26 weeks, 13 weeks) are settings in dbt_project.yml.
-- They were fixed before any group was counted, and docs/decisions.md gives the reasons.
--
-- What the data can and cannot say. The purchases start on 20 Sep 2018. A New customer did
-- not buy from that day until their first purchase, and may have bought before it. A Gone
-- customer bought in the first months of the data and not in the last 52 weeks.
--
-- One row per customer of dim_customers:
--
--   cut_off_date                      the day of the groups, the same in every row
--   group_order                       the place of the group on a page, 1 to 8: Frequent,
--                                     Regular, Occasional, New, Back, Slipping away, Gone,
--                                     No purchase yet
--   customer_group                    the name of the group
--   bought_before_the_last_52_weeks   true if the customer bought more than 52 weeks before
--                                     the day of the groups
--
--   The counts of the last 52 weeks. They are the features of stage 2 for the week that
--   starts on the day of the groups (features_customer_week), and 0 for a customer who did
--   not buy in those weeks:
--   weeks_with_purchase_last_52       in how many of the weeks the customer bought
--   shopping_days_last_52             on how many different days
--   pieces_last_52                    how many pieces
--   spend_in_billionths_last_52       what they spent, as a whole number of billionths of a
--                                     price unit. It is not an amount in a currency.
--   pieces_channel_2_last_52          how many of the pieces came through sales channel 2
--
--   days_since_last_purchase          from the last day with a purchase to the day of the
--                                     groups. Empty without a purchase in the last 52 weeks.
--   weeks_since_first_purchase        how many weeks before the day of the groups the first
--                                     purchase of the 52 weeks was. Empty without one.
--
-- Every figure is a whole number, so a customer gets the same group on every build.
--
-- A customer is a number in this table, never a name or an id. The table is still about
-- single customers, so nothing public reads it. The result tables that are built from it
-- hold totals only (models/reporting, the tables whose names start with "customer_groups").
with known as (
    select
        customer_key,
        days_since_last_purchase,
        weeks_since_first_purchase,
        weeks_with_purchase_last_52,
        shopping_days_last_52,
        pieces_last_52,
        spend_in_billionths_last_52,
        pieces_channel_2_last_52
    from {{ ref('features_customer_week') }}
    where week_start = {{ day_of_the_groups() }}
),

-- Every customer who bought before the day of the groups, and whether one of those purchases
-- lies before the last 52 weeks.
earlier as (
    select
        customer_key,
        max(
            case
                when week_start < {{ day_of_the_groups() }} - {{ 7 * 52 }} then 1
                else 0
            end
        ) as bought_before_the_last_52_weeks
    from {{ ref('fct_customer_week') }}
    where week_start < {{ day_of_the_groups() }}
    group by customer_key
),

sorted as (
    select
        customers.customer_key,
        cast(case
            when earlier.customer_key is null then 8
            when known.customer_key is null then 7
            -- The last week of "the last 26 weeks" ends 182 days before the day of the
            -- groups. A last purchase further back than that is in none of them.
            when known.days_since_last_purchase > {{ 7 * var('recent_weeks') }} then 6
            when
                known.weeks_since_first_purchase <= {{ var('new_within_weeks') }}
                and earlier.bought_before_the_last_52_weeks = 0
                then 4
            when known.weeks_since_first_purchase <= {{ var('new_within_weeks') }} then 5
            when known.weeks_with_purchase_last_52 >= {{ var('frequent_from_weeks') }} then 1
            when known.weeks_with_purchase_last_52 >= {{ var('regular_from_weeks') }} then 2
            else 3
        end as int64) as group_order,
        coalesce(earlier.bought_before_the_last_52_weeks, 0) = 1
            as bought_before_the_last_52_weeks,
        coalesce(known.weeks_with_purchase_last_52, 0) as weeks_with_purchase_last_52,
        coalesce(known.shopping_days_last_52, 0) as shopping_days_last_52,
        coalesce(known.pieces_last_52, 0) as pieces_last_52,
        coalesce(known.spend_in_billionths_last_52, 0) as spend_in_billionths_last_52,
        coalesce(known.pieces_channel_2_last_52, 0) as pieces_channel_2_last_52,
        known.days_since_last_purchase,
        known.weeks_since_first_purchase
    from {{ ref('dim_customers') }} as customers
    left join earlier
        on customers.customer_key = earlier.customer_key
    left join known
        on customers.customer_key = known.customer_key
)

select
    customer_key,
    {{ day_of_the_groups() }} as cut_off_date,
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    bought_before_the_last_52_weeks,
    weeks_with_purchase_last_52,
    shopping_days_last_52,
    pieces_last_52,
    spend_in_billionths_last_52,
    pieces_channel_2_last_52,
    days_since_last_purchase,
    weeks_since_first_purchase
from sorted
