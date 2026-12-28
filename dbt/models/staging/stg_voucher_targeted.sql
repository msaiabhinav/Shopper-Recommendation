-- The targeted part of the voucher test with proper types. One row is one customer of the
-- test.
--
-- This is not H&M's data. The online shop Lazada published it with the research paper DESCN
-- (KDD 2022), and docs/data_card.md has the source. In this part the shop chose who got a
-- voucher, so the two groups differ in more than the voucher. Step 3.1 shows it next to the
-- random part for that reason only. No table joins it with an H&M table.
--
-- What changes against the raw table:
--
--   got_voucher   1 or 0 as a number, from the text in is_treat.
--   responded     1 or 0 as a number, from the text in label.
--
-- No row is dropped and none is added. The 83 facts about a customer are not in the raw
-- table of this part: the load job left them out.
select
    data_id,
    cast(cast(is_treat as float64) as int64) as got_voucher,
    cast(cast(label as float64) as int64) as responded
from {{ source('voucher_test', 'targeted_part') }}
