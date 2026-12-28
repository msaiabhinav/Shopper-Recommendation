-- Step 3.3: the two parts of the discount score, for every scored customer of a live week.
--
-- The question of stage 3 is: who really needs a discount? H&M's data cannot answer it
-- fully, because it never says who was offered a discount. What the data can say about a
-- customer on the first morning of a week is two things, and the score is built from them:
--
--   part 1   Is the customer unlikely to buy in the week on their own? A discount for
--            somebody who buys anyway is money given away.
--   part 2   Did the customer buy at reduced prices before? Somebody who mostly pays the
--            regular price shows no sign that a lower price moves them.
--
-- The owner approved this design on 28 Dec 2026. docs/decisions.md has the rules under
-- "Step 3.3", and they were written down before any score was worked out from real data.
--
-- One row for each scored customer and live week. A customer has a score of the purchase
-- model for a week if they bought in the 52 weeks before it. The replay of step 2.3 wrote
-- those scores (ml.replay_scores), and this table has exactly the same rows.
--
--   week_start               the Wednesday that starts the live week. It is the cut-off
--                            date: everything in a row is known before this day.
--   customer_key             the customer
--   pieces_last_52           how many pieces the customer bought in the 52 weeks before
--                            the week. At least 1.
--   reduced_pieces_last_52   how many of them cost 95 percent or less of the regular price
--                            that their product had on the first day of the week
--                            (intermediate/int_regular_prices_before.sql)
--   part_1                   0 to 100. The scored customers of the week stand in the order
--                            of the purchase model, the most likely buyer first. Part 1 is
--                            100 times the number of customers who stand above this one,
--                            divided by the number of all others, rounded down. The most
--                            likely buyer has 0. Customers with the same score of the
--                            model have the same part 1.
--   part_2                   0 to 100. The share of the customer's pieces that were
--                            reduced, pulled towards the share of all scored customers of
--                            the week: 100 times (reduced pieces + 10 times the average
--                            share), divided by (pieces + 10), rounded down. The average
--                            share is the reduced pieces of all scored customers of the
--                            week, divided by all their pieces. The 10 is the setting
--                            discount_pull_pieces.
--
-- The score, the answer and the note are not stored. They follow from the two parts by the
-- rules in macros/discount_score.sql: the score is part 1 times part 2, divided by 100 and
-- rounded down, and the answer is yes from a score of 50 on.
--
-- Why part 2 is pulled. A customer with one piece, bought at a reduced price, has a share
-- of 100 percent, and that says little. With the pull, the customer counts as somebody who
-- bought ten pieces more at the average share. The more pieces a customer has bought, the
-- less the pull changes.
--
-- Whole numbers only. Part 2 is worked out without the average share as a decimal number:
-- 100 * (reduced * P + 10 * R) / ((pieces + 10) * P), where P is all pieces and R all
-- reduced pieces of the scored customers of the week. Every number in it is whole and far
-- below the size at which a computer stops being exact, so the result is the same on every
-- build and is never a hair's breadth off a whole number.
--
-- Nothing in this table looks ahead. The order of the model was written down before the
-- week was read (step 2.3), the pieces are those of earlier weeks, and the regular price is
-- found from earlier prices. A check counts every row a second time
-- (tests/discount_scores_count_only_earlier_purchases.sql).
--
-- The label "reduced" is a guess: the markdown check of step 1.3 said that a reduced price
-- cannot be read from the prices reliably. The owner allowed it here as an exception.
--
-- A customer is a number in this table, never a name or an id. The table is still about
-- single customers, so nothing public reads it. The result tables that are built from it
-- hold totals only (models/reporting, the tables whose names start with "discount_score").
with scores as (
    select
        week_start,
        customer_key,
        score_in_millionths
    from {{ source('ml', 'replay_scores') }}
),

-- The order of the purchase model. rank() gives the place of a customer in the line, the
-- highest score first, and the same place to customers with the same score. One less than
-- that is the number of customers who stand above.
in_order as (
    select
        week_start,
        customer_key,
        rank() over (
            partition by week_start
            order by score_in_millionths desc
        ) - 1 as customers_above,
        count(*) over (partition by week_start) as scored_customers
    from scores
),

-- Every piece that a scored customer bought in the 52 weeks before the week, with the
-- regular price that its product had on the first day of the week.
pieces_before as (
    select
        scores.week_start,
        scores.customer_key,
        count(*) as pieces_last_52,
        sum(
            case
                when
                    cast(round(100 * purchases.price / regular.regular_price) as int64)
                    <= {{ var('reduced_at_most_percent') }}
                    then 1
                else 0
            end
        ) as reduced_pieces_last_52
    from scores
    inner join {{ ref('fct_purchases') }} as purchases
        on scores.customer_key = purchases.customer_key
        -- Only pieces that were bought before the cut-off date, ...
        and purchases.week_start < scores.week_start
        -- ... and at most 52 weeks before it.
        and purchases.week_start >= scores.week_start - {{ 7 * 52 }}
    -- Every such piece was sold before the week, so its product has a regular price.
    inner join {{ ref('int_regular_prices_before') }} as regular
        on scores.week_start = regular.week_start
        and purchases.article_id = regular.article_id
    group by scores.week_start, scores.customer_key
),

-- All scored customers of a week together: P and R of the formula above.
all_together as (
    select
        week_start,
        sum(pieces_last_52) as pieces_of_all,
        sum(reduced_pieces_last_52) as reduced_pieces_of_all
    from pieces_before
    group by week_start
),

-- A scored customer always has a piece in the 52 weeks. Should one have none, the row
-- stays, with no pieces, and a check reports it.
counted as (
    select
        in_order.week_start,
        in_order.customer_key,
        in_order.customers_above,
        in_order.scored_customers,
        coalesce(pieces_before.pieces_last_52, 0) as pieces_last_52,
        coalesce(pieces_before.reduced_pieces_last_52, 0) as reduced_pieces_last_52,
        all_together.pieces_of_all,
        all_together.reduced_pieces_of_all
    from in_order
    left join pieces_before
        on in_order.week_start = pieces_before.week_start
        and in_order.customer_key = pieces_before.customer_key
    left join all_together
        on in_order.week_start = all_together.week_start
)

select
    week_start,
    customer_key,
    pieces_last_52,
    reduced_pieces_last_52,
    -- A week with one scored customer has nobody to stand above anybody.
    case
        when scored_customers > 1
            then cast(floor(100 * customers_above / (scored_customers - 1)) as int64)
        else 0
    end as part_1,
    coalesce(
        cast(
            floor(
                100 * (
                    reduced_pieces_last_52 * pieces_of_all
                    + {{ var('discount_pull_pieces') }} * reduced_pieces_of_all
                )
                / nullif((pieces_last_52 + {{ var('discount_pull_pieces') }}) * pieces_of_all, 0)
            ) as int64
        ),
        0
    ) as part_2
from counted
