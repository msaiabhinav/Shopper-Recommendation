-- Step 3.3: the test of the discount score, week by week.
--
-- One row per live week. Every scored customer of a week got a discount score on its first
-- morning, from what was known before (marts/fct_discount_scores.sql). The answer is yes
-- ("give a discount") from a score of 50 on. This table sets the answers against what
-- happened in the week. The rules of the test were written down before any score was
-- worked out from the real data: docs/decisions.md, "Step 3.3".
--
-- How many customers, and how many of them bought in the week:
--
--   scored_customers                       customers with a score for the week
--   scored_customers_who_bought            how many of them bought in the week
--   share_of_scored_customers_who_bought   the second divided by the first
--   yes_customers                          customers whose answer is yes
--   share_of_scored_customers_with_a_yes   that number divided by scored_customers
--   yes_customers_who_bought               how many of the yes customers bought in the week
--   share_of_yes_customers_who_bought      that number divided by yes_customers
--
-- The first pass line, "Bought anyway". A discount for a customer who buys anyway is given
-- away. So fewer of the yes customers should buy in the week than of the scored customers
-- in general.
--
--   bought_anyway_holds   true if share_of_yes_customers_who_bought is lower than
--                         share_of_scored_customers_who_bought. False if not, and in a week
--                         without a yes customer. Empty if a count it needs is not shown.
--
-- This line was foreseeable, and the rules say so: a yes needs a high part 1, and part 1 is
-- the order of the purchase model, which was judged in step 2.3. The line makes sure that
-- the answer was put together as designed.
--
-- The second pass line, "Reduced share later". When they buy, do the yes customers buy more
-- at reduced prices than the no customers? The pieces are those bought in the week of
-- products that had a regular price on its first day (marts/fct_discount_outcomes.sql).
--
--   yes_pieces, yes_reduced_pieces   such pieces bought by yes customers, and how many of
--                                    them were reduced
--   yes_reduced_share                the second divided by the first
--   no_pieces, no_reduced_pieces,    the same for the scored customers whose answer is no
--   no_reduced_share
--   reduced_share_later_holds        true if yes_reduced_share is higher than
--                                    no_reduced_share. False if not, and in a week in which
--                                    one of the two groups bought no such piece. Empty if a
--                                    count it needs is not shown.
--
-- Against a simple rule, without a pass line. "Part 2 alone" picks as many customers as the
-- score gives a yes, by their part 2 only (intermediate/int_discount_customer_weeks.sql).
--
--   part_2_alone_customers_who_bought            how many of them bought in the week
--   share_of_part_2_alone_customers_who_bought   that number divided by yes_customers
--   part_2_alone_pieces, ..._reduced_pieces,     what they bought, as for the yes customers
--   part_2_alone_reduced_share
--
-- Steady, without a pass line. Is a customer with a yes still a yes four weeks later? The
-- columns are filled for the weeks whose fourth week after is a live week as well, and
-- empty for the last four.
--
--   yes_customers_still_yes_later            yes customers whose answer is yes four weeks
--                                            later
--   share_of_yes_customers_still_yes_later   that number divided by yes_customers
--   yes_customers_with_a_no_later            yes customers whose answer is no then
--   yes_customers_without_a_score_later      yes customers without a score then: they did
--                                            not buy in the 52 weeks before the later week
--
-- Every comparison of two shares is made with whole numbers, by multiplying crosswise, so
-- no decimal number decides whether a line holds.
--
-- A count of 1 to 9 customers is left empty, together with the figures that rest on it (the
-- setting "smallest_group" in dbt_project.yml).
{%- set weeks_later = var('discount_steady_weeks_later') %}

with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

customer_weeks as (
    select
        week_start,
        customer_key,
        is_yes,
        bought,
        priced_pieces,
        reduced_pieces,
        is_yes_by_part_2_alone
    from {{ ref('int_discount_customer_weeks') }}
),

counted as (
    select
        week_start,
        count(*) as scored_customers,
        sum(case when bought then 1 else 0 end) as scored_customers_who_bought,
        sum(case when is_yes then 1 else 0 end) as yes_customers,
        sum(case when is_yes and bought then 1 else 0 end) as yes_customers_who_bought,
        sum(case when is_yes then priced_pieces else 0 end) as yes_pieces,
        sum(case when is_yes then reduced_pieces else 0 end) as yes_reduced_pieces,
        sum(case when not is_yes then priced_pieces else 0 end) as no_pieces,
        sum(case when not is_yes then reduced_pieces else 0 end) as no_reduced_pieces,
        sum(case when is_yes_by_part_2_alone and bought then 1 else 0 end)
            as part_2_alone_customers_who_bought,
        sum(case when is_yes_by_part_2_alone then priced_pieces else 0 end)
            as part_2_alone_pieces,
        sum(case when is_yes_by_part_2_alone then reduced_pieces else 0 end)
            as part_2_alone_reduced_pieces
    from customer_weeks
    group by week_start
),

-- The yes customers of a week, looked up again four weeks later. A customer without a
-- score in the later week has no row there.
steady as (
    select
        earlier.week_start,
        sum(
            case
                when {{ is_a_yes('later.part_1', 'later.part_2') }} then 1
                else 0
            end
        ) as yes_customers_still_yes_later,
        sum(
            case
                when
                    later.customer_key is not null
                    and not {{ is_a_yes('later.part_1', 'later.part_2') }}
                    then 1
                else 0
            end
        ) as yes_customers_with_a_no_later,
        sum(case when later.customer_key is null then 1 else 0 end)
            as yes_customers_without_a_score_later
    from customer_weeks as earlier
    left join {{ ref('fct_discount_scores') }} as later
        on earlier.customer_key = later.customer_key
        and later.week_start = earlier.week_start + {{ 7 * weeks_later }}
    where earlier.is_yes
    group by earlier.week_start
),

-- Every live week has a row, also a week in which nobody had a score. The steady columns
-- stay empty for a week whose fourth week after is not a live week.
together as (
    select
        live_weeks.week_start,
        later_weeks.week_start is not null as has_a_later_week,
        coalesce(counted.scored_customers, 0) as scored_customers,
        coalesce(counted.scored_customers_who_bought, 0) as scored_customers_who_bought,
        coalesce(counted.yes_customers, 0) as yes_customers,
        coalesce(counted.yes_customers_who_bought, 0) as yes_customers_who_bought,
        coalesce(counted.yes_pieces, 0) as yes_pieces,
        coalesce(counted.yes_reduced_pieces, 0) as yes_reduced_pieces,
        coalesce(counted.no_pieces, 0) as no_pieces,
        coalesce(counted.no_reduced_pieces, 0) as no_reduced_pieces,
        coalesce(counted.part_2_alone_customers_who_bought, 0)
            as part_2_alone_customers_who_bought,
        coalesce(counted.part_2_alone_pieces, 0) as part_2_alone_pieces,
        coalesce(counted.part_2_alone_reduced_pieces, 0) as part_2_alone_reduced_pieces,
        coalesce(steady.yes_customers_still_yes_later, 0) as yes_customers_still_yes_later,
        coalesce(steady.yes_customers_with_a_no_later, 0) as yes_customers_with_a_no_later,
        coalesce(steady.yes_customers_without_a_score_later, 0)
            as yes_customers_without_a_score_later
    from live_weeks
    left join live_weeks as later_weeks
        on later_weeks.week_start = live_weeks.week_start + {{ 7 * weeks_later }}
    left join counted
        on live_weeks.week_start = counted.week_start
    left join steady
        on live_weeks.week_start = steady.week_start
),

-- A count may be shown if it is nobody or at least as many as the smallest group that a
-- result may speak of. The scored customers whose answer is no and who bought are the
-- scored buyers without the yes buyers.
with_the_rule as (
    select
        together.*,
        scored_customers_who_bought - yes_customers_who_bought as no_customers_who_bought,
        {{ count_may_be_shown('scored_customers') }} as scored_is_shown,
        {{ count_may_be_shown('scored_customers_who_bought') }} as scored_buyers_are_shown,
        {{ count_may_be_shown('yes_customers') }} as yes_is_shown,
        {{ count_may_be_shown('yes_customers_who_bought') }} as yes_buyers_are_shown,
        {{ count_may_be_shown('scored_customers_who_bought - yes_customers_who_bought') }}
            as no_buyers_are_shown,
        {{ count_may_be_shown('part_2_alone_customers_who_bought') }}
            as part_2_alone_buyers_are_shown,
        {{ count_may_be_shown('yes_customers_still_yes_later') }} as still_yes_is_shown,
        {{ count_may_be_shown('yes_customers_with_a_no_later') }} as a_no_later_is_shown,
        {{ count_may_be_shown('yes_customers_without_a_score_later') }}
            as without_a_score_is_shown
    from together
),

-- What may be said about each group of customers of the week.
allowed as (
    select
        with_the_rule.*,
        scored_is_shown and scored_buyers_are_shown as says_scored_buyers,
        scored_is_shown and yes_is_shown as says_yes,
        scored_is_shown and yes_is_shown and yes_buyers_are_shown as says_yes_buyers,
        scored_is_shown and scored_buyers_are_shown and yes_is_shown
        and yes_buyers_are_shown and no_buyers_are_shown as says_no_buyers,
        scored_is_shown and yes_is_shown and part_2_alone_buyers_are_shown
            as says_part_2_alone_buyers,
        scored_is_shown and yes_is_shown and has_a_later_week as says_later
    from with_the_rule
)

select
    week_start,
    week_start + 6 as last_day,
    case when scored_is_shown then scored_customers end as scored_customers,
    case when says_scored_buyers then scored_customers_who_bought end
        as scored_customers_who_bought,
    case
        when says_scored_buyers
            then scored_customers_who_bought / nullif(scored_customers, 0)
    end as share_of_scored_customers_who_bought,
    case when says_yes then yes_customers end as yes_customers,
    case when says_yes then yes_customers / nullif(scored_customers, 0) end
        as share_of_scored_customers_with_a_yes,
    case when says_yes_buyers then yes_customers_who_bought end as yes_customers_who_bought,
    case
        when says_yes_buyers then yes_customers_who_bought / nullif(yes_customers, 0)
    end as share_of_yes_customers_who_bought,
    -- yes buyers / yes customers < scored buyers / scored customers, multiplied crosswise.
    case
        when says_yes_buyers and says_scored_buyers
            then
                yes_customers > 0
                and yes_customers_who_bought * scored_customers
                < scored_customers_who_bought * yes_customers
    end as bought_anyway_holds,
    case when says_yes_buyers then yes_pieces end as yes_pieces,
    case when says_yes_buyers then yes_reduced_pieces end as yes_reduced_pieces,
    case when says_yes_buyers then yes_reduced_pieces / nullif(yes_pieces, 0) end
        as yes_reduced_share,
    case when says_no_buyers then no_pieces end as no_pieces,
    case when says_no_buyers then no_reduced_pieces end as no_reduced_pieces,
    case when says_no_buyers then no_reduced_pieces / nullif(no_pieces, 0) end
        as no_reduced_share,
    -- yes reduced / yes pieces > no reduced / no pieces, multiplied crosswise.
    case
        when says_yes_buyers and says_no_buyers
            then
                yes_pieces > 0
                and no_pieces > 0
                and yes_reduced_pieces * no_pieces > no_reduced_pieces * yes_pieces
    end as reduced_share_later_holds,
    case when says_part_2_alone_buyers then part_2_alone_customers_who_bought end
        as part_2_alone_customers_who_bought,
    case
        when says_part_2_alone_buyers
            then part_2_alone_customers_who_bought / nullif(yes_customers, 0)
    end as share_of_part_2_alone_customers_who_bought,
    case when says_part_2_alone_buyers then part_2_alone_pieces end as part_2_alone_pieces,
    case when says_part_2_alone_buyers then part_2_alone_reduced_pieces end
        as part_2_alone_reduced_pieces,
    case
        when says_part_2_alone_buyers
            then part_2_alone_reduced_pieces / nullif(part_2_alone_pieces, 0)
    end as part_2_alone_reduced_share,
    case when says_later and still_yes_is_shown then yes_customers_still_yes_later end
        as yes_customers_still_yes_later,
    case
        when says_later and still_yes_is_shown
            then yes_customers_still_yes_later / nullif(yes_customers, 0)
    end as share_of_yes_customers_still_yes_later,
    case when says_later and a_no_later_is_shown then yes_customers_with_a_no_later end
        as yes_customers_with_a_no_later,
    case
        when says_later and without_a_score_is_shown
            then yes_customers_without_a_score_later
    end as yes_customers_without_a_score_later
from allowed
