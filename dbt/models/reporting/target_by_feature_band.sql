-- Stage 2: do the features say anything about who buys in the following week?
--
-- A first look, before any model. Three features are cut into a few groups each, and for
-- every group the table says how many of its customers bought in the week that followed.
-- If a feature says something about buying, the share differs from group to group.
--
-- What is counted. Every scored customer in every one of the 40 weeks to learn from: one
-- "customer-week" each. A customer who is scored in all 40 weeks is counted 40 times, and
-- can be in another group each time. The live weeks are left out. Nothing about what
-- happened in them is looked at before the replay of step 2.3.
--
--   feature 1   the days since the last purchase. The steps are the ones of "comes back
--               within" in return_rates: 1, 2, 4, 8, 13, 26 and 52 weeks.
--   feature 2   in how many of the last 52 weeks the customer bought
--   feature 3   in how many of the four weeks that began a year before the week that is
--               predicted the customer bought
--
-- The groups were fixed before any of these figures was looked at (docs/decisions.md).
with learning as (
    select
        features.days_since_last_purchase,
        features.weeks_with_purchase_last_52,
        features.weeks_with_purchase_a_year_ago,
        labels.bought
    from {{ ref('features_customer_week') }} as features
    inner join {{ ref('labels_customer_week') }} as labels
        on features.customer_key = labels.customer_key
        and features.week_start = labels.week_start
    inner join {{ ref('int_target_weeks') }} as weeks
        on features.week_start = weeks.week_start
    where not weeks.is_live_week
),

sorted as (
    select
        1 as feature_order,
        case
            when days_since_last_purchase <= 7 then 1
            when days_since_last_purchase <= 14 then 2
            when days_since_last_purchase <= 28 then 3
            when days_since_last_purchase <= 56 then 4
            when days_since_last_purchase <= 91 then 5
            when days_since_last_purchase <= 182 then 6
            else 7
        end as band_order,
        bought
    from learning

    union all

    select
        2 as feature_order,
        case
            when weeks_with_purchase_last_52 <= 1 then 1
            when weeks_with_purchase_last_52 <= 2 then 2
            when weeks_with_purchase_last_52 <= 4 then 3
            when weeks_with_purchase_last_52 <= 8 then 4
            when weeks_with_purchase_last_52 <= 13 then 5
            when weeks_with_purchase_last_52 <= 26 then 6
            else 7
        end as band_order,
        bought
    from learning

    union all

    select
        3 as feature_order,
        weeks_with_purchase_a_year_ago + 1 as band_order,
        bought
    from learning
),

counted as (
    select
        feature_order,
        band_order,
        count(*) as customer_weeks,
        sum(case when bought then 1 else 0 end) as customer_weeks_that_bought
    from sorted
    group by feature_order, band_order
)

select
    feature_order,
    case feature_order
        when 1 then 'Days since the last purchase'
        when 2 then 'Weeks with a purchase in the last 52 weeks'
        else 'Weeks with a purchase a year ago'
    end as feature_name,
    band_order,
    case feature_order * 10 + band_order
        when 11 then '1 to 7 days'
        when 12 then '8 to 14 days'
        when 13 then '15 to 28 days'
        when 14 then '29 to 56 days'
        when 15 then '57 to 91 days'
        when 16 then '92 to 182 days'
        when 17 then '183 to 364 days'
        when 21 then '1 week'
        when 22 then '2 weeks'
        when 23 then '3 to 4 weeks'
        when 24 then '5 to 8 weeks'
        when 25 then '9 to 13 weeks'
        when 26 then '14 to 26 weeks'
        when 27 then '27 to 52 weeks'
        when 31 then 'None of the 4 weeks'
        when 32 then '1 of the 4 weeks'
        when 33 then '2 of the 4 weeks'
        when 34 then '3 of the 4 weeks'
        else 'All 4 weeks'
    end as band_name,
    customer_weeks,
    customer_weeks_that_bought,
    customer_weeks_that_bought / customer_weeks as share_that_bought
from counted
