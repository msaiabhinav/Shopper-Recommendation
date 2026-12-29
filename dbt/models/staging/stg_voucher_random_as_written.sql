-- Stage 3, step 3.2: the random part of the voucher test with its facts as the file writes
-- them, and two codes that are worked out from that text.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). docs/data_card.md has the source.
--
-- One row is one customer of the test, as in stg_voucher_random. That view turns the facts
-- into numbers. This one leaves them as text, for two uses that need the text itself.
--
--   facts_code   one code for all 83 facts of a customer. Two customers have the same code
--                exactly if the file writes all their facts alike. The code decides which
--                quarter of the test a customer belongs to (macros/voucher_rule.sql), so
--                customers who are alike in every fact are never split between the
--                customers a model learns from and the customers it is judged on.
--   tie_code     a code from the number of the row. It puts customers with the same score
--                in an order that has nothing to do with the file.
--
-- The job that learns the rule reads the facts from here as well, as text: the numbers then
-- reach the model exactly as the authors wrote them.
select
    data_id,
    {{ facts_code_of_a_voucher_customer() }} as facts_code,
    {{ tie_code_of_a_voucher_customer('data_id') }} as tie_code,
    {% for number in range(var('voucher_test_facts')) -%}
    f{{ number }}{{ "," if not loop.last else "" }}
    {% endfor -%}
from {{ source('voucher_test', 'random_part') }}
