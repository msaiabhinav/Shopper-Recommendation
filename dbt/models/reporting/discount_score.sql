-- Step 3.3: the discount score over the 12 live weeks together.
--
-- Four rows. Each is a group of customer-weeks: a scored customer in a live week. A
-- customer who has a score in all 12 weeks counts 12 times.
--
--   1  All scored customers   every scored customer of every live week
--   2  Yes by the score       the customer-weeks in which the answer of the discount score
--                             is yes ("give a discount")
--   3  No by the score        the ones in which it is no ("no discount needed")
--   4  Yes by part 2 alone    the customers that a simple rule would pick in place of the
--                             score: as many as the score gives a yes in the week, by their
--                             part 2 only (intermediate/int_discount_customer_weeks.sql)
--
--   customer_weeks                   how many customer-weeks the group has
--   share_of_scored_customer_weeks   that number divided by the customer-weeks of row 1
--   customer_weeks_that_bought       in how many of them the customer bought in the week
--   share_that_bought                the second count divided by the first
--   pieces                           the pieces that these customers bought in those weeks,
--                                    of products that had a regular price on the first day
--                                    of the week (marts/fct_discount_outcomes.sql)
--   reduced_pieces                   how many of those pieces were bought at a reduced price
--   reduced_share                    reduced_pieces divided by pieces
--
-- The two pass lines of the test are judged week by week (discount_score_weekly and
-- discount_score_lines). This table adds the weeks up, so that the page can say how large
-- the differences are.
--
-- A count of 1 to 9 customer-weeks is left empty, together with the figures that rest on it
-- (the setting "smallest_group" in dbt_project.yml).
with who as (
    {{ whole_numbers(1, 4, 'who_order') }}
),

scored as (
    select
        is_yes,
        is_yes_by_part_2_alone,
        bought,
        priced_pieces,
        reduced_pieces
    from {{ ref('int_discount_customer_weeks') }}
),

-- Every customer-week is counted in row 1, in row 2 or 3, and in row 4 if the simple rule
-- picks it.
counted as (
    select
        who.who_order,
        count(*) as customer_weeks,
        sum(case when scored.bought then 1 else 0 end) as customer_weeks_that_bought,
        sum(scored.priced_pieces) as pieces,
        sum(scored.reduced_pieces) as reduced_pieces
    from scored
    cross join who
    where
        who.who_order = 1
        or (who.who_order = 2 and scored.is_yes)
        or (who.who_order = 3 and not scored.is_yes)
        or (who.who_order = 4 and scored.is_yes_by_part_2_alone)
    group by who.who_order
),

-- Every group has a row, also one without a customer-week.
complete as (
    select
        who.who_order,
        coalesce(counted.customer_weeks, 0) as customer_weeks,
        coalesce(counted.customer_weeks_that_bought, 0) as customer_weeks_that_bought,
        coalesce(counted.pieces, 0) as pieces,
        coalesce(counted.reduced_pieces, 0) as reduced_pieces
    from who
    left join counted
        on who.who_order = counted.who_order
),

with_the_rule as (
    select
        complete.*,
        max(case when who_order = 1 then customer_weeks end) over ()
            as scored_customer_weeks,
        {{ count_may_be_shown('customer_weeks') }} as group_is_shown,
        {{ count_may_be_shown('customer_weeks_that_bought') }} as buyers_are_shown
    from complete
)

select
    who_order,
    {{ discount_who_name('who_order') }} as who,
    case when group_is_shown then customer_weeks end as customer_weeks,
    case when group_is_shown then customer_weeks / nullif(scored_customer_weeks, 0) end
        as share_of_scored_customer_weeks,
    case when group_is_shown and buyers_are_shown then customer_weeks_that_bought end
        as customer_weeks_that_bought,
    case
        when group_is_shown and buyers_are_shown
            then customer_weeks_that_bought / nullif(customer_weeks, 0)
    end as share_that_bought,
    case when group_is_shown and buyers_are_shown then pieces end as pieces,
    case when group_is_shown and buyers_are_shown then reduced_pieces end as reduced_pieces,
    case
        when group_is_shown and buyers_are_shown then reduced_pieces / nullif(pieces, 0)
    end as reduced_share
from with_the_rule
