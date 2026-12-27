-- dim_customer_moves sorts every customer of the customer file into a group on two days
-- that lie a year apart (macros/days_of_the_moves.sql), by the rules of step 2B.1. It counts
-- in whole weeks, from the customer-weeks.
--
-- This check works both groups of every customer out a second time, in another way: straight
-- from the purchases, and in days where the table counts in weeks. "Not in the last 26
-- weeks" is asked here as "the last purchase is more than 182 days back", and "every
-- purchase in the last 13 weeks" as "the first purchase is at most 91 days back". The group
-- of the earlier day is worked out only from purchases that lie before that day, so a group
-- that had used a later purchase would not come out the same.
--
-- It returns a row for every customer for whom the two do not agree:
--
--   the customer has no row in dim_customer_moves, or a row there belongs to no customer
--   one of the two groups is not the one that the rules give, or its name is not the name
--   of its number
--   one of the two days is not the day that the macros give
--   a count of year 1 or of year 2 is not what the purchases add up to
--
-- And it compares the counts of year 1 with a third calculation: the features of stage 2
-- for the week that starts on the earlier day (features_customer_week). They look back at
-- the same 52 weeks. A customer has a row of features for that week exactly if they bought
-- in year 1.
with shopping_days as (
    select
        customer_key,
        purchase_date,
        count(*) as pieces,
        sum(cast(round(price * 1000000000) as int64)) as spend_in_billionths
    from {{ ref('fct_purchases') }}
    where purchase_date < {{ later_day_of_the_moves() }}
    group by customer_key, purchase_date
),

-- 1 for the last day of the data, which is the day before the later day. 364 for the first
-- day of year 2, which is the earlier day itself. 365 for the day before the earlier day,
-- and 728 for the first day of year 1.
counted_back as (
    select
        customer_key,
        {{ dbt.datediff('purchase_date', later_day_of_the_moves(), 'day') }}
            as days_before_the_later_day,
        pieces,
        spend_in_billionths
    from shopping_days
),

by_customer as (
    select
        customer_key,
        -- Seen from the later day: the 52 weeks before it are the last 364 days.
        count(
            distinct case
                when days_before_the_later_day <= 364
                    then cast(ceil(days_before_the_later_day / 7.0) as int64)
            end
        ) as weeks_with_purchase_year_2,
        min(days_before_the_later_day) as days_since_last_purchase_later,
        max(case when days_before_the_later_day <= 364 then days_before_the_later_day end)
            as days_since_first_purchase_year_2,
        max(case when days_before_the_later_day > 364 then 1 else 0 end)
            as bought_before_year_2,
        sum(case when days_before_the_later_day <= 364 then pieces else 0 end)
            as pieces_year_2,
        sum(case when days_before_the_later_day <= 364 then spend_in_billionths else 0 end)
            as spend_in_billionths_year_2,
        -- Seen from the earlier day, which lies 364 days before the later one. Only a day
        -- that is more than 364 days back lies before it.
        count(
            distinct case
                when days_before_the_later_day between 365 and 728
                    then cast(ceil((days_before_the_later_day - 364) / 7.0) as int64)
            end
        ) as weeks_with_purchase_year_1,
        min(case when days_before_the_later_day > 364 then days_before_the_later_day - 364 end)
            as days_since_last_purchase_earlier,
        max(
            case
                when days_before_the_later_day between 365 and 728
                    then days_before_the_later_day - 364
            end
        ) as days_since_first_purchase_year_1,
        sum(case when days_before_the_later_day between 365 and 728 then pieces else 0 end)
            as pieces_year_1,
        sum(
            case
                when days_before_the_later_day between 365 and 728 then spend_in_billionths
                else 0
            end
        ) as spend_in_billionths_year_1
    from counted_back
    group by customer_key
),

expected as (
    select
        customers.customer_key,
        -- The earlier day has six groups: "New or Back" is 4, "Gone or No purchase yet" is 7.
        case
            when by_customer.customer_key is null then 7
            when by_customer.weeks_with_purchase_year_1 = 0 then 7
            when by_customer.days_since_last_purchase_earlier > {{ 7 * var('recent_weeks') }}
                then 6
            when
                by_customer.days_since_first_purchase_year_1
                <= {{ 7 * var('new_within_weeks') }}
                then 4
            when by_customer.weeks_with_purchase_year_1 >= {{ var('frequent_from_weeks') }}
                then 1
            when by_customer.weeks_with_purchase_year_1 >= {{ var('regular_from_weeks') }}
                then 2
            else 3
        end as earlier_group_order,
        -- The later day has all eight groups.
        case
            when by_customer.customer_key is null then 8
            when by_customer.weeks_with_purchase_year_2 = 0 then 7
            when by_customer.days_since_last_purchase_later > {{ 7 * var('recent_weeks') }}
                then 6
            when
                by_customer.days_since_first_purchase_year_2
                <= {{ 7 * var('new_within_weeks') }}
                and by_customer.bought_before_year_2 = 0
                then 4
            when
                by_customer.days_since_first_purchase_year_2
                <= {{ 7 * var('new_within_weeks') }}
                then 5
            when by_customer.weeks_with_purchase_year_2 >= {{ var('frequent_from_weeks') }}
                then 1
            when by_customer.weeks_with_purchase_year_2 >= {{ var('regular_from_weeks') }}
                then 2
            else 3
        end as later_group_order,
        coalesce(by_customer.weeks_with_purchase_year_1, 0) as weeks_with_purchase_year_1,
        coalesce(by_customer.weeks_with_purchase_year_2, 0) as weeks_with_purchase_year_2,
        coalesce(by_customer.pieces_year_1, 0) as pieces_year_1,
        coalesce(by_customer.pieces_year_2, 0) as pieces_year_2,
        coalesce(by_customer.spend_in_billionths_year_1, 0) as spend_in_billionths_year_1,
        coalesce(by_customer.spend_in_billionths_year_2, 0) as spend_in_billionths_year_2
    from {{ ref('dim_customers') }} as customers
    left join by_customer
        on customers.customer_key = by_customer.customer_key
),

-- The features of stage 2 for the week that starts on the earlier day.
known_on_the_earlier_day as (
    select
        customer_key,
        weeks_with_purchase_last_52,
        pieces_last_52,
        spend_in_billionths_last_52
    from {{ ref('features_customer_week') }}
    where week_start = {{ earlier_day_of_the_moves() }}
)

select
    coalesce(expected.customer_key, found.customer_key) as customer_key,
    'the groups or the counts are not what the purchases give' as what_is_wrong
from expected
full outer join {{ ref('dim_customer_moves') }} as found
    on expected.customer_key = found.customer_key
where expected.customer_key is null
    or found.customer_key is null
    or found.earlier_group_order is null
    or found.earlier_group_order != expected.earlier_group_order
    or found.earlier_group is null
    or found.earlier_group != {{ earlier_group_name('expected.earlier_group_order') }}
    or found.later_group_order is null
    or found.later_group_order != expected.later_group_order
    or found.later_group is null
    or found.later_group != {{ customer_group_name('expected.later_group_order') }}
    or found.earlier_day is null
    or found.earlier_day != {{ earlier_day_of_the_moves() }}
    or found.later_day is null
    or found.later_day != {{ later_day_of_the_moves() }}
    or found.weeks_with_purchase_year_1 is null
    or found.weeks_with_purchase_year_1 != expected.weeks_with_purchase_year_1
    or found.weeks_with_purchase_year_2 is null
    or found.weeks_with_purchase_year_2 != expected.weeks_with_purchase_year_2
    or found.pieces_year_1 is null
    or found.pieces_year_1 != expected.pieces_year_1
    or found.pieces_year_2 is null
    or found.pieces_year_2 != expected.pieces_year_2
    or found.spend_in_billionths_year_1 is null
    or found.spend_in_billionths_year_1 != expected.spend_in_billionths_year_1
    or found.spend_in_billionths_year_2 is null
    or found.spend_in_billionths_year_2 != expected.spend_in_billionths_year_2

union all

select
    coalesce(found.customer_key, known.customer_key) as customer_key,
    'the counts of year 1 are not the features of the week that starts on the earlier day'
        as what_is_wrong
from {{ ref('dim_customer_moves') }} as found
full outer join known_on_the_earlier_day as known
    on found.customer_key = known.customer_key
where found.customer_key is null
    -- A customer has features for that week exactly if they bought in year 1.
    or (known.customer_key is null and found.weeks_with_purchase_year_1 != 0)
    or (
        known.customer_key is not null
        and (
            found.weeks_with_purchase_year_1 != known.weeks_with_purchase_last_52
            or found.pieces_year_1 != known.pieces_last_52
            or found.spend_in_billionths_year_1 != known.spend_in_billionths_last_52
        )
    )
