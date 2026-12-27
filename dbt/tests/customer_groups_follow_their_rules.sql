-- dim_customer_groups sorts every customer of the customer file into one group, by rules
-- that are counted in whole weeks before the day of the groups (macros/day_of_the_groups.sql).
-- It takes its counts from the features of stage 2.
--
-- This check works every group out a second time, straight from the customer-weeks and not
-- from the features, and it asks one rule in another way: "not in the last 26 weeks" is
-- counted here as no week with a purchase among them, where the table looks at the days
-- since the last purchase. Only purchases from before the day of the groups are read, so a
-- group that had used a later purchase would not come out the same.
--
-- It returns every customer for whom the two do not agree:
--
--   the customer has no row in dim_customer_groups, or a row there belongs to no customer
--   the group is not the one that the rules give, or its name is not the name of its number
--   the cut-off date is not the day of the groups
--   one of the counts of the last 52 weeks is not what the customer-weeks add up to
with before as (
    select
        customer_key,
        -- 1 for the week that ends on the day before the day of the groups, 52 for the week
        -- that began a year before it, 53 and more for the weeks before that.
        cast(
            {{ dbt.datediff('week_start', day_of_the_groups(), 'day') }} / 7 as int64
        ) as weeks_before,
        last_purchase_date,
        shopping_days,
        pieces,
        pieces_channel_2,
        spend_in_billionths
    from {{ ref('fct_customer_week') }}
    where week_start < {{ day_of_the_groups() }}
),

by_customer as (
    select
        customer_key,
        max(case when weeks_before > 52 then 1 else 0 end) as bought_before_the_last_52_weeks,
        sum(case when weeks_before <= 52 then 1 else 0 end) as weeks_with_purchase_last_52,
        sum(case when weeks_before <= {{ var('recent_weeks') }} then 1 else 0 end)
            as weeks_with_purchase_lately,
        max(case when weeks_before <= 52 then weeks_before end) as weeks_since_first_purchase,
        max(case when weeks_before <= 52 then last_purchase_date end) as last_purchase_date,
        sum(case when weeks_before <= 52 then shopping_days else 0 end)
            as shopping_days_last_52,
        sum(case when weeks_before <= 52 then pieces else 0 end) as pieces_last_52,
        sum(case when weeks_before <= 52 then pieces_channel_2 else 0 end)
            as pieces_channel_2_last_52,
        sum(case when weeks_before <= 52 then spend_in_billionths else 0 end)
            as spend_in_billionths_last_52
    from before
    group by customer_key
),

expected as (
    select
        customers.customer_key,
        case
            when by_customer.customer_key is null then 8
            when by_customer.weeks_with_purchase_last_52 = 0 then 7
            when by_customer.weeks_with_purchase_lately = 0 then 6
            when
                by_customer.weeks_since_first_purchase <= {{ var('new_within_weeks') }}
                and by_customer.bought_before_the_last_52_weeks = 0
                then 4
            when by_customer.weeks_since_first_purchase <= {{ var('new_within_weeks') }} then 5
            when by_customer.weeks_with_purchase_last_52 >= {{ var('frequent_from_weeks') }}
                then 1
            when by_customer.weeks_with_purchase_last_52 >= {{ var('regular_from_weeks') }}
                then 2
            else 3
        end as group_order,
        coalesce(by_customer.bought_before_the_last_52_weeks, 0) = 1
            as bought_before_the_last_52_weeks,
        coalesce(by_customer.weeks_with_purchase_last_52, 0) as weeks_with_purchase_last_52,
        coalesce(by_customer.shopping_days_last_52, 0) as shopping_days_last_52,
        coalesce(by_customer.pieces_last_52, 0) as pieces_last_52,
        coalesce(by_customer.pieces_channel_2_last_52, 0) as pieces_channel_2_last_52,
        coalesce(by_customer.spend_in_billionths_last_52, 0) as spend_in_billionths_last_52,
        {{ dbt.datediff('by_customer.last_purchase_date', day_of_the_groups(), 'day') }}
            as days_since_last_purchase,
        by_customer.weeks_since_first_purchase
    from {{ ref('dim_customers') }} as customers
    left join by_customer
        on customers.customer_key = by_customer.customer_key
)

select coalesce(expected.customer_key, found.customer_key) as customer_key
from expected
full outer join {{ ref('dim_customer_groups') }} as found
    on expected.customer_key = found.customer_key
where expected.customer_key is null
    or found.customer_key is null
    or found.group_order is null
    or found.group_order != expected.group_order
    or found.customer_group is null
    or found.customer_group != {{ customer_group_name('expected.group_order') }}
    or found.cut_off_date is null
    or found.cut_off_date != {{ day_of_the_groups() }}
    or found.bought_before_the_last_52_weeks is null
    or found.bought_before_the_last_52_weeks != expected.bought_before_the_last_52_weeks
    or found.weeks_with_purchase_last_52 is null
    or found.weeks_with_purchase_last_52 != expected.weeks_with_purchase_last_52
    or found.shopping_days_last_52 is null
    or found.shopping_days_last_52 != expected.shopping_days_last_52
    or found.pieces_last_52 is null
    or found.pieces_last_52 != expected.pieces_last_52
    or found.pieces_channel_2_last_52 is null
    or found.pieces_channel_2_last_52 != expected.pieces_channel_2_last_52
    or found.spend_in_billionths_last_52 is null
    or found.spend_in_billionths_last_52 != expected.spend_in_billionths_last_52
    -- These two are empty for a customer without a purchase in the last 52 weeks. -1 stands
    -- for "empty" here, so that two empty values count as equal.
    or coalesce(found.days_since_last_purchase, -1)
    != coalesce(expected.days_since_last_purchase, -1)
    or coalesce(found.weeks_since_first_purchase, -1)
    != coalesce(expected.weeks_since_first_purchase, -1)
