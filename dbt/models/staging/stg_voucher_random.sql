-- The random part of the voucher test with proper types. One row is one customer of the test.
--
-- This is not H&M's data. The online shop Lazada published it with the research paper DESCN
-- (KDD 2022), and docs/data_card.md has the source. In this part chance decided who got a
-- voucher. No table joins it with an H&M table.
--
-- What changes against the raw table:
--
--   got_voucher   1 or 0 as a number, from the text in is_treat.
--   responded     1 or 0 as a number, from the text in label. The authors do not say what
--                 counts as a response.
--   f0 to f82     The 83 facts about a customer as numbers. The authors do not say what a
--                 fact means, nor when it was measured.
--
-- No row is dropped and none is added. The load job made sure that every value is written
-- as a plain number. A value that is none would stop the build here, and that is wanted.
-- The two checks on the raw columns is_treat and label make sure that they hold nothing
-- but 1 and 0, so nothing is rounded on the way.
select
    data_id,
    cast(cast(is_treat as float64) as int64) as got_voucher,
    cast(cast(label as float64) as int64) as responded,
    {% for number in range(var('voucher_test_facts')) -%}
    cast(f{{ number }} as float64) as f{{ number }}{{ "," if not loop.last else "" }}
    {% endfor -%}
from {{ source('voucher_test', 'random_part') }}
