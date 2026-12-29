-- Stage 3, step 3.2: where each customer of the voucher test stands in each of the three
-- orders, and what that means for their answer.
--
-- The voucher test is not H&M's data (docs/data_card.md). No table joins it with an H&M
-- table.
--
-- The job that learns the rule (src/retail/discount/learn_voucher_rule.py) gives every
-- customer of the random part three scores, one for each order of macros/voucher_rule.sql.
-- A score comes from models that learned from the other three quarters of the test, so a
-- score of one quarter cannot be set against a score of another quarter. That is why the
-- customers are put in order inside their quarter:
--
--   the highest score comes first
--   customers with the same score stand in the order of their tie_code, which has nothing
--   to do with the file, the voucher or the response
--
-- The customer at place p of the n customers of a quarter stands in the tenth
-- floor((p - 1) * 10 / n) + 1. The first tenth holds the highest scores. The table of the
-- rule turns the tenth into a yes or a no.
--
-- One row per order and customer. Not stored: dbt pastes this query into the tables that
-- use it. It is about single customers of the test, so nothing public reads it.
with customers as (
    select
        data_id,
        test_quarter,
        got_voucher,
        responded,
        tie_code
    from {{ ref('dim_voucher_customers') }}
),

scores as (
    select
        data_id,
        two_models_in_billionths,
        x_learner_in_billionths,
        likely_to_respond_in_billionths
    from {{ source('ml', 'voucher_scores') }}
),

scored as (
    select
        customers.data_id,
        customers.test_quarter,
        customers.got_voucher,
        customers.responded,
        customers.tie_code,
        scores.two_models_in_billionths,
        scores.x_learner_in_billionths,
        scores.likely_to_respond_in_billionths
    from customers
    inner join scores
        on customers.data_id = scores.data_id
),

by_rule as (
    select
        1 as rule_order,
        data_id,
        test_quarter,
        got_voucher,
        responded,
        tie_code,
        two_models_in_billionths as score_in_billionths
    from scored
    union all
    select
        2 as rule_order,
        data_id,
        test_quarter,
        got_voucher,
        responded,
        tie_code,
        x_learner_in_billionths as score_in_billionths
    from scored
    union all
    select
        3 as rule_order,
        data_id,
        test_quarter,
        got_voucher,
        responded,
        tie_code,
        likely_to_respond_in_billionths as score_in_billionths
    from scored
),

placed as (
    select
        rule_order,
        data_id,
        test_quarter,
        got_voucher,
        responded,
        row_number() over (
            partition by rule_order, test_quarter
            order by score_in_billionths desc, tie_code asc
        ) as place,
        count(*) over (partition by rule_order, test_quarter) as customers_of_the_quarter
    from by_rule
)

select
    rule_order,
    data_id,
    test_quarter,
    got_voucher,
    responded,
    place,
    customers_of_the_quarter,
    cast(floor((place - 1) * 10 / customers_of_the_quarter) as int64) + 1 as tenth
from placed
