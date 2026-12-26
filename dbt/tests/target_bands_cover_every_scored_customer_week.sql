-- target_by_feature_band cuts three features into groups. Whichever feature is used, every
-- scored customer of every week to learn from is in exactly one group. So for each feature,
-- the groups together must hold the same customer-weeks, and the same customer-weeks that
-- bought, as the weeks to learn from in target_weekly.
--
-- This check returns every feature for which that is not so, and every feature with a group
-- that cannot be right: no customer-week at all, more that bought than there are, the same
-- group twice, or a group that the feature does not have.
--
-- It also returns a row if the table does not hold exactly its three features.
with to_learn_from as (
    select
        sum(scored_customers) as customer_weeks,
        sum(scored_customers_who_bought) as customer_weeks_that_bought
    from {{ ref('target_weekly') }}
    where not is_live_week
),

by_feature as (
    select
        feature_order,
        count(*) as bands,
        count(distinct band_order) as different_bands,
        min(band_order) as first_band,
        max(band_order) as last_band,
        sum(customer_weeks) as customer_weeks,
        sum(customer_weeks_that_bought) as customer_weeks_that_bought,
        sum(
            case
                when customer_weeks < 1
                    or customer_weeks_that_bought < 0
                    or customer_weeks_that_bought > customer_weeks
                    or share_that_bought is null
                    or feature_name is null
                    or band_name is null
                    then 1
                else 0
            end
        ) as bands_that_cannot_be
    from {{ ref('target_by_feature_band') }}
    group by feature_order
)

select by_feature.feature_order
from by_feature
cross join to_learn_from
where by_feature.customer_weeks != to_learn_from.customer_weeks
    or by_feature.customer_weeks_that_bought != to_learn_from.customer_weeks_that_bought
    or by_feature.bands_that_cannot_be != 0
    or by_feature.bands != by_feature.different_bands
    or by_feature.first_band < 1
    -- The first two features have seven groups, the third has five.
    or by_feature.last_band > case when by_feature.feature_order = 3 then 5 else 7 end
    or by_feature.feature_order not in (1, 2, 3)

union all

select -1 as feature_order
from (
    select count(distinct feature_order) as found
    from {{ ref('target_by_feature_band') }}
) as counted
where found != 3
