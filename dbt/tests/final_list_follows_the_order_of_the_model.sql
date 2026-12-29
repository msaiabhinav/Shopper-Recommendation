-- The final list (fct_final_list, step 5.1) puts its customers in the order of the purchase
-- model. The job wrote one score for each customer (ml.final_scores). This check works out
-- a second time what the list reads from those scores, without the functions that the
-- table uses, and returns a row if
--
--   a customer is not in all three: the features of the final week, the scores, and the
--     list, each with exactly one row,
--   a score is not a whole number of millionths between 0 and 1,000,000, or a row of the
--     scores is for another week than the week of the list,
--   the places are not the whole numbers from 1 to the number of customers,
--   two neighbours in the order stand the wrong way round: the higher score comes first,
--     and of two customers with the same score the one with the lower customer number,
--   the top tenth is not the first ten of 100 equal parts of the order. If the customers
--     cannot be divided by 100, the first parts hold one customer more, or
--   part 1 does not follow its rule: 100 times the customers with a higher score, divided
--     by all other customers of the list, rounded down. It is counted here without a
--     division.

with final_week as (
    select week_start
    from {{ ref('int_final_list_weeks') }}
),

scores as (
    select
        week_start,
        customer_key,
        score_in_millionths
    from {{ source('ml', 'final_scores') }}
),

-- One row for each customer in any of the three, with how often they are in each.
all_three as (
    select
        week_start,
        customer_key,
        1 as with_features,
        0 as with_a_score,
        0 as on_the_list
    from {{ ref('features_final_week') }}
    union all
    select
        week_start,
        customer_key,
        0 as with_features,
        1 as with_a_score,
        0 as on_the_list
    from scores
    union all
    select
        week_start,
        customer_key,
        0 as with_features,
        0 as with_a_score,
        1 as on_the_list
    from {{ ref('fct_final_list') }}
),

per_customer as (
    select
        week_start,
        customer_key,
        sum(with_features) as with_features,
        sum(with_a_score) as with_a_score,
        sum(on_the_list) as on_the_list
    from all_three
    group by week_start, customer_key
),

-- How many customers have a higher score, counted level by level.
levels as (
    select
        week_start,
        score_in_millionths,
        count(*) as customers
    from scores
    group by week_start, score_in_millionths
),

above as (
    select
        week_start,
        score_in_millionths,
        sum(customers) over (
            partition by week_start
            order by score_in_millionths desc
        ) - customers as customers_above,
        sum(customers) over (partition by week_start) as scored_customers
    from levels
),

in_line as (
    select
        final_list.week_start,
        final_list.customer_key,
        final_list.place_by_the_model,
        final_list.in_top_tenth,
        final_list.part_1,
        scores.score_in_millionths,
        above.customers_above,
        above.scored_customers
    from {{ ref('fct_final_list') }} as final_list
    inner join scores
        on final_list.week_start = scores.week_start
        and final_list.customer_key = scores.customer_key
    inner join above
        on scores.week_start = above.week_start
        and scores.score_in_millionths = above.score_in_millionths
),

the_places as (
    select
        week_start,
        count(*) as customers,
        count(distinct place_by_the_model) as different_places,
        min(place_by_the_model) as first_place,
        max(place_by_the_model) as last_place
    from in_line
    group by week_start
)

select
    per_customer.week_start,
    per_customer.customer_key,
    'a customer is not exactly once in the features, the scores and the list'
        as what_is_wrong
from per_customer
where per_customer.with_features != 1
    or per_customer.with_a_score != 1
    or per_customer.on_the_list != 1

union all

select
    scores.week_start,
    scores.customer_key,
    'a score is no number of millionths, or it is for another week' as what_is_wrong
from scores
left join final_week
    on scores.week_start = final_week.week_start
where final_week.week_start is null
    or scores.score_in_millionths < 0
    or scores.score_in_millionths > 1000000

union all

select
    the_places.week_start,
    cast(null as int64) as customer_key,
    'the places are not the whole numbers from 1 to the number of customers'
        as what_is_wrong
from the_places
where the_places.different_places != the_places.customers
    or the_places.first_place != 1
    or the_places.last_place != the_places.customers

union all

select
    ahead.week_start,
    ahead.customer_key,
    'two neighbours in the order of the model stand the wrong way round' as what_is_wrong
from in_line as ahead
inner join in_line as behind
    on ahead.week_start = behind.week_start
    and ahead.place_by_the_model + 1 = behind.place_by_the_model
where ahead.score_in_millionths < behind.score_in_millionths
    or (
        ahead.score_in_millionths = behind.score_in_millionths
        and ahead.customer_key >= behind.customer_key
    )

union all

select
    in_line.week_start,
    in_line.customer_key,
    'the top tenth is not the first ten of 100 equal parts of the order' as what_is_wrong
from in_line
where in_line.in_top_tenth != (
    in_line.place_by_the_model
    <= 10 * cast(floor(in_line.scored_customers / 100) as int64)
    + least(mod(in_line.scored_customers, 100), 10)
)

union all

select
    in_line.week_start,
    in_line.customer_key,
    'part 1 does not follow its rule' as what_is_wrong
from in_line
where in_line.part_1 < 0
    or in_line.part_1 > 100
    or (in_line.scored_customers = 1 and in_line.part_1 != 0)
    or (
        in_line.scored_customers > 1
        and (
            in_line.part_1 * (in_line.scored_customers - 1) > 100 * in_line.customers_above
            or (in_line.part_1 + 1) * (in_line.scored_customers - 1)
            <= 100 * in_line.customers_above
        )
    )
