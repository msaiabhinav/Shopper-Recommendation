-- Step 2.2: every scored customer of a selection week or a judging week, and where they
-- stand in a line of customers, best first.
--
-- A marketing team that can reach only some of its customers has to decide who comes first.
-- This query puts the scored customers of a week in a line in three ways:
--
--   by the model           the highest score first (ml.propensity_scores). The best model of
--                          the comparison gives a score for the judging weeks only.
--   bought most often      the most weeks with a purchase in the last 52 weeks first. Among
--                          customers with equally many, the most recent purchase first.
--   bought most recently   the fewest days since the last purchase first. Among customers
--                          with equally many, the most weeks with a purchase first.
--
-- The last two are the simple rules: they need no model. Customers who are still level
-- stand in the order of their customer number. The number says nothing about buying, and it
-- makes the line come out the same on every build.
--
-- Each line is cut into 100 parts of equal size. Part 1 is the first hundredth of the line,
-- part 100 the last. If the customers of a week cannot be divided by 100, the first parts
-- hold one customer more.
--
-- One row per customer and week:
--
--   is_judging_week       true for a judging week, false for a selection week
--   bought                did the customer buy in the week (labels_customer_week)
--   part_by_model         the part of the line in which the customer stands, by the model.
--                         Empty in a selection week.
--   part_by_most_often    the same, by "bought most often"
--   part_by_most_recent   the same, by "bought most recently"
--
-- The job that compares the models cuts its lines in the same way, in Python
-- (src/retail/propensity/measure.py). A check compares what the two count for the simple
-- rules in the selection weeks.
with scored as (
    select
        features.week_start,
        features.customer_key,
        weeks.is_judging_week,
        features.weeks_with_purchase_last_52,
        features.days_since_last_purchase,
        labels.bought,
        scores.score_in_millionths
    from {{ ref('features_customer_week') }} as features
    inner join {{ ref('int_target_weeks') }} as weeks
        on features.week_start = weeks.week_start
    inner join {{ ref('labels_customer_week') }} as labels
        on features.customer_key = labels.customer_key
        and features.week_start = labels.week_start
    -- A check makes sure that every scored customer of a judging week has exactly one score
    -- (dbt/tests/every_scored_customer_of_a_judging_week_has_one_score.sql).
    left join {{ source('ml', 'propensity_scores') }} as scores
        on features.customer_key = scores.customer_key
        and features.week_start = scores.week_start
    where weeks.is_selection_week or weeks.is_judging_week
)

select
    week_start,
    customer_key,
    is_judging_week,
    bought,
    case
        when is_judging_week
            then ntile(100) over (
                partition by week_start
                order by score_in_millionths desc, customer_key
            )
    end as part_by_model,
    ntile(100) over (
        partition by week_start
        order by weeks_with_purchase_last_52 desc, days_since_last_purchase, customer_key
    ) as part_by_most_often,
    ntile(100) over (
        partition by week_start
        order by days_since_last_purchase, weeks_with_purchase_last_52 desc, customer_key
    ) as part_by_most_recent
from scored
