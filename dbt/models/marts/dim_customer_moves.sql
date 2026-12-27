-- Stage 2B, step 2B.2: where every customer stood on two days that lie a year apart.
--
-- A group is a picture of one morning. A marketing team also wants to know how long the
-- picture lasts: are last year's Frequent customers still Frequent, what became of the
-- customers who had just arrived, and where did today's best customers come from? This
-- table sorts every customer of the customer file into a group on two days, 52 weeks apart,
-- and so says for every customer where they came from and where they went.
--
-- The two days (macros/days_of_the_moves.sql says why no other pair fits):
--
--   the earlier day   25 Sep 2019. The 52 weeks before it are year 1 of the data.
--   the later day     23 Sep 2020, the morning after the last day of the data. The 52 weeks
--                     before it are year 2.
--
-- Each day is a cut-off date: its group is worked out from purchases before that day and
-- from nothing after. So the group of the earlier day knows nothing of year 2.
--
-- The rules are those of step 2B.1, with the same four limits from dbt_project.yml, and they
-- are counted here in the same way for both days. "The last 52 weeks" are the 52 weeks
-- before the day. The first rule that fits gives the group:
--
--   8  No purchase yet   no purchase before the day
--   7  Gone              bought before, but not in the last 52 weeks
--   6  Slipping away     bought in the last 52 weeks, but not in the last 26
--   4  New               every purchase of the last 52 weeks was in the last 13 weeks, and
--                        there is none before the 52 weeks
--   5  Back              every purchase of the last 52 weeks was in the last 13 weeks, and
--                        the customer had bought before the 52 weeks
--   1  Frequent          bought in 12 or more of the last 52 weeks
--   2  Regular           bought in 4 to 11 of the last 52 weeks
--   3  Occasional        bought in 1 to 3 of the last 52 weeks
--
-- On the earlier day two pairs of groups are one group each. The data starts six days
-- before year 1, so on that day almost nothing is known from before the 52 weeks, and that
-- is what tells New from Back, and Gone from No purchase yet:
--
--   4  New or Back               every purchase of the last 52 weeks was in the last 13
--   7  Gone or No purchase yet   no purchase in the last 52 weeks
--
-- So the earlier day has six groups and the later day has eight.
--
-- How to read "Gone or No purchase yet". The customer file is one list for the whole time of
-- the data. A customer of the file who did not buy in year 1 either first bought in year 2,
-- or bought only in the six days before year 1, or has no purchase in the data at all. The
-- file lists nobody who never became a customer. So this group says how the file is made
-- up, and nothing about what people do who have not bought yet.
--
-- One row per customer of dim_customers:
--
--   earlier_day, later_day        the two days, the same in every row
--   earlier_group_order           the group on the earlier day: 1, 2, 3, 4, 6 or 7
--   earlier_group                 its name
--   later_group_order             the group on the later day: 1 to 8
--   later_group                   its name
--   weeks_with_purchase_year_1    in how many of the 52 weeks before the earlier day the
--                                 customer bought
--   weeks_with_purchase_year_2    in how many of the 52 weeks between the two days
--   pieces_year_1, pieces_year_2  how many pieces the customer bought in each year
--   spend_in_billionths_year_1, spend_in_billionths_year_2
--                                 what they spent in each year, as a whole number of
--                                 billionths of a price unit. It is not an amount in a
--                                 currency.
--
-- Every figure is a whole number, so a customer gets the same groups on every build.
--
-- A customer is a number in this table, never a name or an id. The table is still about
-- single customers, so nothing public reads it. The result tables that are built from it
-- hold totals only (models/reporting, the tables whose names start with "customer_moves").
with customer_weeks as (
    select
        customer_key,
        -- 1 for the last week of the data, which ends on the day before the later day. 52 for
        -- the first week of year 2, 53 for the last week of year 1, 104 for its first week,
        -- and 105 for the six days before year 1.
        cast(
            {{ dbt.datediff('week_start', later_day_of_the_moves(), 'day') }} / 7 as int64
        ) as weeks_before_the_later_day,
        pieces,
        spend_in_billionths
    from {{ ref('fct_customer_week') }}
    where week_start < {{ later_day_of_the_moves() }}
),

-- The two days, and how many weeks each lies before the later one.
days as (
    select
        'earlier' as which_day,
        52 as weeks_back
    union all
    select
        'later' as which_day,
        0 as weeks_back
),

-- Every customer-week once for each day that it lies before, with the number of weeks
-- between the two: 1 for the week that ends on the day before the day. A week of year 2 lies
-- before the later day only, so the earlier day does not see it.
seen_from_a_day as (
    select
        days.which_day,
        customer_weeks.customer_key,
        customer_weeks.weeks_before_the_later_day - days.weeks_back as weeks_before,
        customer_weeks.pieces,
        customer_weeks.spend_in_billionths
    from customer_weeks
    cross join days
    where customer_weeks.weeks_before_the_later_day - days.weeks_back >= 1
),

-- What the rules ask about a customer on a day. A customer who did not buy before the day
-- has no row for it.
counted as (
    select
        which_day,
        customer_key,
        sum(case when weeks_before <= 52 then 1 else 0 end) as weeks_with_purchase,
        sum(case when weeks_before <= {{ var('recent_weeks') }} then 1 else 0 end)
            as weeks_with_purchase_lately,
        -- How many weeks before the day the first purchase of the 52 weeks was.
        max(case when weeks_before <= 52 then weeks_before end) as weeks_since_first_purchase,
        max(case when weeks_before > 52 then 1 else 0 end) as bought_before_the_52_weeks,
        sum(case when weeks_before <= 52 then pieces else 0 end) as pieces,
        sum(case when weeks_before <= 52 then spend_in_billionths else 0 end)
            as spend_in_billionths
    from seen_from_a_day
    group by which_day, customer_key
),

-- The same rules for both days.
sorted as (
    select
        which_day,
        customer_key,
        case
            when weeks_with_purchase = 0 then 7
            when weeks_with_purchase_lately = 0 then 6
            when
                weeks_since_first_purchase <= {{ var('new_within_weeks') }}
                and bought_before_the_52_weeks = 0
                then 4
            when weeks_since_first_purchase <= {{ var('new_within_weeks') }} then 5
            when weeks_with_purchase >= {{ var('frequent_from_weeks') }} then 1
            when weeks_with_purchase >= {{ var('regular_from_weeks') }} then 2
            else 3
        end as group_order,
        weeks_with_purchase,
        pieces,
        spend_in_billionths
    from counted
),

both_days as (
    select
        customers.customer_key,
        -- A customer without a row for a day had not bought before it: "No purchase yet".
        coalesce(earlier.group_order, 8) as earlier_group_by_the_rules,
        coalesce(later.group_order, 8) as later_group_by_the_rules,
        coalesce(earlier.weeks_with_purchase, 0) as weeks_with_purchase_year_1,
        coalesce(later.weeks_with_purchase, 0) as weeks_with_purchase_year_2,
        coalesce(earlier.pieces, 0) as pieces_year_1,
        coalesce(later.pieces, 0) as pieces_year_2,
        coalesce(earlier.spend_in_billionths, 0) as spend_in_billionths_year_1,
        coalesce(later.spend_in_billionths, 0) as spend_in_billionths_year_2
    from {{ ref('dim_customers') }} as customers
    left join sorted as earlier
        on customers.customer_key = earlier.customer_key
        and earlier.which_day = 'earlier'
    left join sorted as later
        on customers.customer_key = later.customer_key
        and later.which_day = 'later'
),

-- On the earlier day New and Back are one group, and so are Gone and No purchase yet.
with_the_six_groups as (
    select
        customer_key,
        cast(case earlier_group_by_the_rules
            when 5 then 4
            when 8 then 7
            else earlier_group_by_the_rules
        end as int64) as earlier_group_order,
        cast(later_group_by_the_rules as int64) as later_group_order,
        weeks_with_purchase_year_1,
        weeks_with_purchase_year_2,
        pieces_year_1,
        pieces_year_2,
        spend_in_billionths_year_1,
        spend_in_billionths_year_2
    from both_days
)

select
    customer_key,
    {{ earlier_day_of_the_moves() }} as earlier_day,
    {{ later_day_of_the_moves() }} as later_day,
    earlier_group_order,
    {{ earlier_group_name('earlier_group_order') }} as earlier_group,
    later_group_order,
    {{ customer_group_name('later_group_order') }} as later_group,
    weeks_with_purchase_year_1,
    weeks_with_purchase_year_2,
    pieces_year_1,
    pieces_year_2,
    spend_in_billionths_year_1,
    spend_in_billionths_year_2
from with_the_six_groups
