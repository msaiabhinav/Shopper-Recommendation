-- discount_score_weekly holds the test of the discount score week by week (step 3.3). This
-- check counts every figure of it a second time, straight from the two stored tables
-- fct_discount_scores and fct_discount_outcomes, and returns every live week in which the
-- table cannot be right:
--
--   the table does not have exactly the live weeks, each once
--   a count is not what this check counts
--   a count of 1 to 9 customers is shown, or a figure that rests on one
--   a share is not its count divided by the whole
--   one of the two pass lines does not say what the counts say
--
-- How this check counts, where it can take another way than the table:
--
--   The answer. The table says yes if part 1 times part 2 is at least 5,000. This check
--   works out the score first and says yes if the score is at least 50.
--   The simple rule "part 2 alone". The table numbers the customers of a week with
--   row_number(). This check counts how many customers have each part 2 and each number of
--   pieces, adds those counts up from the top, and numbers the customers only inside each
--   such group.
--   Four weeks later. The table looks every yes customer up in the later week and counts
--   the ones it does not find. This check counts the ones it finds, and takes them from
--   the yes customers.
{%- set yes_from = var('discount_yes_from_score') %}
{%- set days_later = 7 * var('discount_steady_weeks_later') %}

with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

scored as (
    select
        scores.week_start,
        scores.customer_key,
        scores.part_2,
        scores.pieces_last_52,
        {{ discount_score('scores.part_1', 'scores.part_2') }} >= {{ yes_from }} as is_yes,
        outcomes.customer_key is not null as bought,
        coalesce(outcomes.pieces_with_regular_price, 0) as priced_pieces,
        coalesce(outcomes.reduced_pieces, 0) as reduced_pieces
    from {{ ref('fct_discount_scores') }} as scores
    left join {{ ref('fct_discount_outcomes') }} as outcomes
        on scores.week_start = outcomes.week_start
        and scores.customer_key = outcomes.customer_key
),

-- The simple rule. How many customers of a week have each part 2 and each number of pieces.
levels as (
    select
        week_start,
        part_2,
        pieces_last_52,
        count(*) as customers
    from scored
    group by week_start, part_2, pieces_last_52
),

-- The customers who stand before a group: a higher part 2, or the same part 2 and more
-- pieces.
before_the_level as (
    select
        week_start,
        part_2,
        pieces_last_52,
        sum(customers) over (
            partition by week_start
            order by part_2 desc, pieces_last_52 desc
            rows between unbounded preceding and current row
        ) - customers as customers_before
    from levels
),

placed as (
    select
        scored.week_start,
        scored.is_yes,
        scored.bought,
        scored.priced_pieces,
        scored.reduced_pieces,
        before_the_level.customers_before + row_number() over (
            partition by scored.week_start, scored.part_2, scored.pieces_last_52
            order by scored.customer_key
        ) as place_by_part_2
    from scored
    inner join before_the_level
        on scored.week_start = before_the_level.week_start
        and scored.part_2 = before_the_level.part_2
        and scored.pieces_last_52 = before_the_level.pieces_last_52
),

yes_of_the_week as (
    select
        week_start,
        sum(case when is_yes then 1 else 0 end) as yes_customers
    from scored
    group by week_start
),

counted as (
    select
        placed.week_start,
        count(*) as scored_customers,
        sum(case when placed.bought then 1 else 0 end) as scored_customers_who_bought,
        min(yes_of_the_week.yes_customers) as yes_customers,
        sum(case when placed.is_yes and placed.bought then 1 else 0 end)
            as yes_customers_who_bought,
        sum(case when placed.is_yes then placed.priced_pieces else 0 end) as yes_pieces,
        sum(case when placed.is_yes then placed.reduced_pieces else 0 end)
            as yes_reduced_pieces,
        sum(case when placed.is_yes then 0 else placed.priced_pieces end) as no_pieces,
        sum(case when placed.is_yes then 0 else placed.reduced_pieces end)
            as no_reduced_pieces,
        sum(
            case
                when placed.place_by_part_2 <= yes_of_the_week.yes_customers and placed.bought
                    then 1
                else 0
            end
        ) as part_2_alone_customers_who_bought,
        sum(
            case
                when placed.place_by_part_2 <= yes_of_the_week.yes_customers
                    then placed.priced_pieces
                else 0
            end
        ) as part_2_alone_pieces,
        sum(
            case
                when placed.place_by_part_2 <= yes_of_the_week.yes_customers
                    then placed.reduced_pieces
                else 0
            end
        ) as part_2_alone_reduced_pieces
    from placed
    inner join yes_of_the_week
        on placed.week_start = yes_of_the_week.week_start
    group by placed.week_start
),

-- The yes customers of a week who have a score again four weeks later.
found_later as (
    select
        earlier.week_start,
        count(*) as with_a_score_later,
        sum(
            case
                when
                    {{ discount_score('later.part_1', 'later.part_2') }} >= {{ yes_from }}
                    then 1
                else 0
            end
        ) as still_yes_later
    from scored as earlier
    inner join {{ ref('fct_discount_scores') }} as later
        on earlier.customer_key = later.customer_key
        and later.week_start = earlier.week_start + {{ days_later }}
    where earlier.is_yes
    group by earlier.week_start
),

expected as (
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
        coalesce(found_later.still_yes_later, 0) as yes_customers_still_yes_later,
        coalesce(found_later.with_a_score_later, 0) - coalesce(found_later.still_yes_later, 0)
            as yes_customers_with_a_no_later,
        coalesce(counted.yes_customers, 0) - coalesce(found_later.with_a_score_later, 0)
            as yes_customers_without_a_score_later
    from live_weeks
    left join live_weeks as later_weeks
        on later_weeks.week_start = live_weeks.week_start + {{ days_later }}
    left join counted
        on live_weeks.week_start = counted.week_start
    left join found_later
        on live_weeks.week_start = found_later.week_start
),

-- What may be said about each group of customers of a week.
allowed as (
    select
        expected.week_start,
        {{ count_may_be_shown('scored_customers') }} as scored_ok,
        {{ count_may_be_shown('scored_customers') }} and {{ count_may_be_shown('scored_customers_who_bought') }}
            as scored_buyers_ok,
        {{ count_may_be_shown('scored_customers') }} and {{ count_may_be_shown('yes_customers') }} as yes_ok,
        {{ count_may_be_shown('scored_customers') }} and {{ count_may_be_shown('yes_customers') }}
        and {{ count_may_be_shown('yes_customers_who_bought') }} as yes_buyers_ok,
        {{ count_may_be_shown('scored_customers') }} and {{ count_may_be_shown('scored_customers_who_bought') }}
        and {{ count_may_be_shown('yes_customers') }} and {{ count_may_be_shown('yes_customers_who_bought') }}
        and {{ count_may_be_shown('scored_customers_who_bought - yes_customers_who_bought') }}
            as no_buyers_ok,
        {{ count_may_be_shown('scored_customers') }} and {{ count_may_be_shown('yes_customers') }}
        and {{ count_may_be_shown('part_2_alone_customers_who_bought') }} as part_2_alone_ok,
        {{ count_may_be_shown('scored_customers') }} and {{ count_may_be_shown('yes_customers') }} and has_a_later_week
            as later_ok
    from expected
),

found as (
    select *
    from {{ ref('discount_score_weekly') }}
),

how_often as (
    select
        week_start,
        count(*) as how_often
    from found
    group by week_start
)

select coalesce(expected.week_start, how_often.week_start) as week_start
from expected
full outer join how_often
    on expected.week_start = how_often.week_start
left join allowed
    on expected.week_start = allowed.week_start
left join found
    on expected.week_start = found.week_start
where expected.week_start is null
    or how_often.week_start is null
    or how_often.how_often != 1
    or found.last_day is distinct from expected.week_start + 6
    or {{ count_differs('scored_customers', 'allowed.scored_ok') }}
    or {{ count_differs('scored_customers_who_bought', 'allowed.scored_buyers_ok') }}
    or {{ share_differs(
        'share_of_scored_customers_who_bought',
        'scored_customers_who_bought',
        'scored_customers',
        'allowed.scored_buyers_ok',
    ) }}
    or {{ count_differs('yes_customers', 'allowed.yes_ok') }}
    or {{ share_differs(
        'share_of_scored_customers_with_a_yes',
        'yes_customers',
        'scored_customers',
        'allowed.yes_ok',
    ) }}
    or {{ count_differs('yes_customers_who_bought', 'allowed.yes_buyers_ok') }}
    or {{ share_differs(
        'share_of_yes_customers_who_bought',
        'yes_customers_who_bought',
        'yes_customers',
        'allowed.yes_buyers_ok',
    ) }}
    or found.bought_anyway_holds is distinct from (
        case
            when allowed.yes_buyers_ok and allowed.scored_buyers_ok
                then
                    expected.yes_customers > 0
                    and expected.yes_customers_who_bought * expected.scored_customers
                    < expected.scored_customers_who_bought * expected.yes_customers
        end
    )
    or {{ count_differs('yes_pieces', 'allowed.yes_buyers_ok') }}
    or {{ count_differs('yes_reduced_pieces', 'allowed.yes_buyers_ok') }}
    or {{ share_differs(
        'yes_reduced_share', 'yes_reduced_pieces', 'yes_pieces', 'allowed.yes_buyers_ok'
    ) }}
    or {{ count_differs('no_pieces', 'allowed.no_buyers_ok') }}
    or {{ count_differs('no_reduced_pieces', 'allowed.no_buyers_ok') }}
    or {{ share_differs(
        'no_reduced_share', 'no_reduced_pieces', 'no_pieces', 'allowed.no_buyers_ok'
    ) }}
    or found.reduced_share_later_holds is distinct from (
        case
            when allowed.yes_buyers_ok and allowed.no_buyers_ok
                then
                    expected.yes_pieces > 0
                    and expected.no_pieces > 0
                    and expected.yes_reduced_pieces * expected.no_pieces
                    > expected.no_reduced_pieces * expected.yes_pieces
        end
    )
    or {{ count_differs('part_2_alone_customers_who_bought', 'allowed.part_2_alone_ok') }}
    or {{ share_differs(
        'share_of_part_2_alone_customers_who_bought',
        'part_2_alone_customers_who_bought',
        'yes_customers',
        'allowed.part_2_alone_ok',
    ) }}
    or {{ count_differs('part_2_alone_pieces', 'allowed.part_2_alone_ok') }}
    or {{ count_differs('part_2_alone_reduced_pieces', 'allowed.part_2_alone_ok') }}
    or {{ share_differs(
        'part_2_alone_reduced_share',
        'part_2_alone_reduced_pieces',
        'part_2_alone_pieces',
        'allowed.part_2_alone_ok',
    ) }}
    or {{ count_differs(
        'yes_customers_still_yes_later',
        'allowed.later_ok and ' ~ count_may_be_shown('expected.yes_customers_still_yes_later'),
    ) }}
    or {{ share_differs(
        'share_of_yes_customers_still_yes_later',
        'yes_customers_still_yes_later',
        'yes_customers',
        'allowed.later_ok and ' ~ count_may_be_shown('expected.yes_customers_still_yes_later'),
    ) }}
    or {{ count_differs(
        'yes_customers_with_a_no_later',
        'allowed.later_ok and ' ~ count_may_be_shown('expected.yes_customers_with_a_no_later'),
    ) }}
    or {{ count_differs(
        'yes_customers_without_a_score_later',
        'allowed.later_ok and ' ~ count_may_be_shown('expected.yes_customers_without_a_score_later'),
    ) }}
