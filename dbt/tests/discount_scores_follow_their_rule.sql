-- fct_discount_scores holds the two parts of the discount score for every scored customer of
-- a live week (step 3.3). This check works both parts out a second time, in another way,
-- and returns every customer and week for which the table cannot be right:
--
--   a scored customer of a live week has no row, or more than one
--   a row belongs to nobody who has a score for that week
--   the customer has no piece in the 52 weeks, or more reduced pieces than pieces
--   a part is not between 0 and 100
--   part 1 is not what the order of the purchase model gives
--   part 2 is not what the pieces of the customer and of all scored customers give
--
-- "Scored customer" means: the replay of step 2.3 wrote a score for the customer and the
-- week (ml.replay_scores).
--
-- How this check counts. The table ranks the customers of a week with rank(). This check
-- counts how many customers have each score, adds those counts up from the highest score
-- down, and so finds how many customers stand above a score.
--
-- The table divides and rounds down. This check does not divide at all. "Part is the
-- result of top / bottom, rounded down" means the same as: part times bottom is at most
-- top, and (part + 1) times bottom is more than top. Both are sums of whole numbers.
--
-- The pieces themselves are counted a second time by another check
-- (discount_scores_count_only_earlier_purchases.sql).
{%- set pull = var('discount_pull_pieces') %}

with scores as (
    select
        week_start,
        customer_key,
        score_in_millionths
    from {{ source('ml', 'replay_scores') }}
),

-- How many customers of a week have each score.
levels as (
    select
        week_start,
        score_in_millionths,
        count(*) as customers
    from scores
    group by week_start, score_in_millionths
),

-- Add the customers up from the highest score down. Without the customers of the score
-- itself, that is the number of customers who stand above it.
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

expected as (
    select
        scores.week_start,
        scores.customer_key,
        count(*) as scores_of_the_customer,
        min(above.customers_above) as customers_above,
        min(above.scored_customers) as scored_customers
    from scores
    inner join above
        on scores.week_start = above.week_start
        and scores.score_in_millionths = above.score_in_millionths
    group by scores.week_start, scores.customer_key
),

found as (
    select
        week_start,
        customer_key,
        count(*) as how_often,
        min(pieces_last_52) as pieces,
        min(reduced_pieces_last_52) as reduced_pieces,
        min(part_1) as part_1,
        min(part_2) as part_2
    from {{ ref('fct_discount_scores') }}
    group by week_start, customer_key
),

-- All scored customers of a week together.
all_together as (
    select
        week_start,
        sum(pieces_last_52) as pieces_of_all,
        sum(reduced_pieces_last_52) as reduced_pieces_of_all
    from {{ ref('fct_discount_scores') }}
    group by week_start
),

side_by_side as (
    select
        coalesce(expected.week_start, found.week_start) as week_start,
        coalesce(expected.customer_key, found.customer_key) as customer_key,
        expected.customer_key is not null as is_scored,
        found.customer_key is not null as has_a_row,
        found.how_often,
        found.pieces,
        found.reduced_pieces,
        found.part_1,
        found.part_2,
        expected.customers_above,
        expected.scored_customers,
        -- The top and the bottom of part 2, as whole numbers.
        100 * (
            found.reduced_pieces * all_together.pieces_of_all
            + {{ pull }} * all_together.reduced_pieces_of_all
        ) as top_of_part_2,
        (found.pieces + {{ pull }}) * all_together.pieces_of_all as bottom_of_part_2
    from expected
    full outer join found
        on expected.week_start = found.week_start
        and expected.customer_key = found.customer_key
    left join all_together
        on found.week_start = all_together.week_start
),

judged as (
    select
        week_start,
        customer_key,
        case
            when not has_a_row then 'a scored customer has no row'
            when not is_scored then 'a row belongs to nobody with a score'
            when how_often != 1 then 'a customer has more than one row for a week'
            when pieces < 1 or reduced_pieces < 0 or reduced_pieces > pieces
                then 'the pieces cannot be right'
            when part_1 < 0 or part_1 > 100 or part_2 < 0 or part_2 > 100
                then 'a part is not between 0 and 100'
            when scored_customers = 1 and part_1 != 0
                then 'part 1 is not 0 in a week with one scored customer'
            when
                scored_customers > 1
                and (
                    part_1 * (scored_customers - 1) > 100 * customers_above
                    or (part_1 + 1) * (scored_customers - 1) <= 100 * customers_above
                )
                then 'part 1 does not follow its rule'
            when
                part_2 * bottom_of_part_2 > top_of_part_2
                or (part_2 + 1) * bottom_of_part_2 <= top_of_part_2
                then 'part 2 does not follow its rule'
        end as what_is_wrong
    from side_by_side
)

select
    week_start,
    customer_key,
    what_is_wrong
from judged
where what_is_wrong is not null
