-- Step 3.3: every scored customer of a live week with their discount score, their answer,
-- their note, and what happened in the week. The result tables of the discount score all
-- count from this list.
--
-- One row for each scored customer and live week:
--
--   week_start, customer_key   the week and the customer
--   pieces_last_52             the pieces the customer bought in the 52 weeks before
--   part_1, part_2             the two parts of the score (marts/fct_discount_scores.sql)
--   discount_score             part 1 times part 2, divided by 100 and rounded down
--   is_yes                     true if the answer is yes: the score is 50 or more
--   note_order                 the number of the customer's note, 1 to 4
--   bought                     true if the customer bought in the week
--   priced_pieces              the pieces bought in the week of products that had a regular
--                              price on its first day. 0 if the customer did not buy.
--   reduced_pieces             how many of those were bought at a reduced price
--   is_yes_by_part_2_alone     true for the customers that a simple rule would pick in
--                              place of the score. It is explained below.
--
-- The simple rule "part 2 alone". The score uses the purchase model for its first part. A
-- rule without that model takes the customers who bought most at reduced prices. So that
-- the two can be compared, it takes exactly as many customers as the score gives a yes in
-- that week: the ones with the highest part 2. Between customers with the same part 2,
-- the one who bought more pieces comes first, and then the one with the lower number.
--
-- The first five columns are known before the week. The columns "bought", "priced_pieces"
-- and "reduced_pieces" say what happened in it (marts/fct_discount_outcomes.sql). They are
-- only ever counted next to an answer, and never used to give one.
--
-- dbt does not store this query as a table. It pastes it into every table that uses it.
with scored as (
    select
        scores.week_start,
        scores.customer_key,
        scores.pieces_last_52,
        scores.part_1,
        scores.part_2,
        {{ discount_score('scores.part_1', 'scores.part_2') }} as discount_score,
        {{ is_a_yes('scores.part_1', 'scores.part_2') }} as is_yes,
        {{ discount_note_order('scores.part_1', 'scores.part_2') }} as note_order,
        outcomes.customer_key is not null as bought,
        coalesce(outcomes.pieces_with_regular_price, 0) as priced_pieces,
        coalesce(outcomes.reduced_pieces, 0) as reduced_pieces
    from {{ ref('fct_discount_scores') }} as scores
    left join {{ ref('fct_discount_outcomes') }} as outcomes
        on scores.week_start = outcomes.week_start
        and scores.customer_key = outcomes.customer_key
),

in_line as (
    select
        week_start,
        customer_key,
        pieces_last_52,
        part_1,
        part_2,
        discount_score,
        is_yes,
        note_order,
        bought,
        priced_pieces,
        reduced_pieces,
        row_number() over (
            partition by week_start
            order by part_2 desc, pieces_last_52 desc, customer_key
        ) as place_by_part_2,
        sum(case when is_yes then 1 else 0 end) over (
            partition by week_start
        ) as yes_customers_of_the_week
    from scored
)

select
    week_start,
    customer_key,
    pieces_last_52,
    part_1,
    part_2,
    discount_score,
    is_yes,
    note_order,
    bought,
    priced_pieces,
    reduced_pieces,
    place_by_part_2 <= yes_customers_of_the_week as is_yes_by_part_2_alone
from in_line
