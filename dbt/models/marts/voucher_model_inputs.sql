-- Stage 3, step 3.2: everything that the job may read which learns the yes or no rule on
-- the voucher test, and nothing else.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). No table joins it with an H&M table.
--
-- One row is one customer of the random part of the test.
--
--   test_quarter   which quarter of the test the customer belongs to. A model that scores
--                  a quarter learned from the other three.
--   got_voucher    1 or 0. Chance decided it.
--   responded      1 or 0. The models learn from it. The answer of a customer is never an
--                  input for their own score: their quarter is scored by models that did
--                  not see it.
--   f...           the facts about the customer that a model may read, as the file writes
--                  them. They are the facts in the setting voucher_rule_inputs.
--
-- Of the 83 facts of the file, 26 are left out. One has the same value for everybody. The
-- other 25 differ between the customers with a voucher and those without by more than
-- chance gives in 95 of 100 draws (step 3.1, the table discount_balance). Such a fact may
-- have been measured after the vouchers went out. A model that reads it would look ahead,
-- and a yes or no built on it could not be judged. docs/decisions.md has the rule.
--
-- A view: it stores nothing, and the job reads it once.
{{ config(materialized='view') }}

select
    customers.data_id,
    customers.test_quarter,
    customers.got_voucher,
    customers.responded,
    {% for number in var('voucher_rule_inputs') -%}
    as_written.f{{ number }}{{ "," if not loop.last else "" }}
    {% endfor -%}
from {{ ref('dim_voucher_customers') }} as customers
inner join {{ ref('stg_voucher_random_as_written') }} as as_written
    on customers.data_id = as_written.data_id
