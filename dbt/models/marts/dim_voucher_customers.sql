-- Stage 3, step 3.2: the customers of the random part of the voucher test, each with the
-- quarter of the test they belong to.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). No table joins it with an H&M table.
--
-- One row is one row of the file, which counts as one customer, as in step 3.1.
--
-- Step 3.2 learns a rule that says yes or no to a voucher, and judges it on the same test.
-- A rule may not be judged on the customers it learned from. So the customers are cut into
-- four quarters, and each quarter is judged by models that learned from the other three.
--
--   test_quarter                 1 to 4, from the code of the customer's 83 facts
--                                (macros/voucher_rule.sql). Nothing else decides it: not
--                                the voucher, not the response, not the place in the file.
--   customers_with_these_facts   how many customers of the random part are written alike
--                                in all 83 facts, this one included. They share a code, so
--                                they share a quarter. If one customer of the shop stands
--                                in several rows with the same facts, no model is judged on
--                                a copy of a row that it learned from.
--   tie_code                     puts customers with the same score in an order
--
-- The table is about single customers of the test, so nothing public reads it.
with customers as (
    select
        data_id,
        got_voucher,
        responded
    from {{ ref('stg_voucher_random') }}
),

codes as (
    select
        data_id,
        facts_code,
        tie_code
    from {{ ref('stg_voucher_random_as_written') }}
),

sets_of_facts as (
    select
        facts_code,
        count(*) as customers_with_these_facts
    from codes
    group by facts_code
)

select
    customers.data_id,
    customers.got_voucher,
    customers.responded,
    codes.facts_code,
    sets_of_facts.customers_with_these_facts,
    {{ quarter_of_the_voucher_test('codes.facts_code') }} as test_quarter,
    codes.tie_code
from customers
inner join codes
    on customers.data_id = codes.data_id
inner join sets_of_facts
    on codes.facts_code = sets_of_facts.facts_code
