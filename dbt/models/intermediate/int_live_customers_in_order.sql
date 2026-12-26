-- Step 2.3: every scored customer of a live week, what they bought in the week, and where
-- they stand in a line of customers, best first.
--
-- The live weeks are the last 12 weeks of the data. Nothing about what happened in them was
-- looked at while the model was built. The replay of step 2.3 gave every scored customer of
-- these weeks a score first (ml.replay_scores) and read what happened afterwards.
--
-- The scored customers of a week stand in a line in three ways, exactly as in step 2.2
-- (int_customers_in_order.sql):
--
--   by the model           the highest score first
--   bought most often      the most weeks with a purchase in the last 52 weeks first. Among
--                          customers with equally many, the most recent purchase first.
--   bought most recently   the fewest days since the last purchase first. Among customers
--                          with equally many, the most weeks with a purchase first.
--
-- Customers who are still level stand in the order of their customer number. Each line is
-- cut into 100 parts of equal size. Part 1 is the first hundredth of the line. If the
-- customers of a week cannot be divided by 100, the first parts hold one customer more.
--
-- One row per customer and week:
--
--   bought                did the customer buy in the week (labels_customer_week)
--   score_in_millionths   the chance to buy that the model gave, in millionths
--   pieces                how many pieces the customer bought in the week. 0 if none.
--   spend_in_billionths   what the customer spent in the week, as a whole number of
--                         billionths of a price unit. 0 if nothing.
--   part_by_model         the part of the line in which the customer stands, by the model
--   part_by_most_often    the same, by "bought most often"
--   part_by_most_recent   the same, by "bought most recently"
--
-- The spend is taken as a whole number, because a sum of whole numbers comes out the same on
-- every build (fct_customer_week.sql says why).
--
-- The replay job cuts its lines in the same way, in Python (src/retail/replay/live_weeks.py).
-- A check compares what the two count in every live week.
with scored as (
    select
        features.week_start,
        features.customer_key,
        features.weeks_with_purchase_last_52,
        features.days_since_last_purchase,
        labels.bought,
        scores.score_in_millionths,
        coalesce(sales.pieces, 0) as pieces,
        coalesce(sales.spend_in_billionths, 0) as spend_in_billionths
    from {{ ref('features_customer_week') }} as features
    inner join {{ ref('int_target_weeks') }} as weeks
        on features.week_start = weeks.week_start
    inner join {{ ref('labels_customer_week') }} as labels
        on features.customer_key = labels.customer_key
        and features.week_start = labels.week_start
    -- A check makes sure that every scored customer of a live week has exactly one score
    -- (dbt/tests/every_scored_customer_of_a_live_week_has_one_score.sql).
    left join {{ source('ml', 'replay_scores') }} as scores
        on features.customer_key = scores.customer_key
        and features.week_start = scores.week_start
    -- A customer who did not buy in the week has no row here.
    left join {{ ref('fct_customer_week') }} as sales
        on features.customer_key = sales.customer_key
        and features.week_start = sales.week_start
    where weeks.is_live_week
)

select
    week_start,
    customer_key,
    bought,
    score_in_millionths,
    pieces,
    spend_in_billionths,
    ntile(100) over (
        partition by week_start
        order by score_in_millionths desc, customer_key
    ) as part_by_model,
    ntile(100) over (
        partition by week_start
        order by weeks_with_purchase_last_52 desc, days_since_last_purchase, customer_key
    ) as part_by_most_often,
    ntile(100) over (
        partition by week_start
        order by days_since_last_purchase, weeks_with_purchase_last_52 desc, customer_key
    ) as part_by_most_recent
from scored
