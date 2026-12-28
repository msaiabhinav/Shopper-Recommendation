-- Stage 3, step 3.1: what the voucher changed, in each part of the voucher test.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022), and docs/data_card.md has the source. This table is built from
-- discount_readout, which has the two groups of each part.
--
-- One row per part of the test, two in all. Only the row of the random part is the effect
-- of the voucher: there chance decided who got one. In the targeted part the shop chose,
-- so its difference also holds whatever made the shop choose those customers.
--
--   customers                         how many customers the part has, both groups together
--   share_of_customers_with_voucher   how many of them got a voucher, as a share
--   share_with_voucher                the share who responded among those with a voucher
--   share_without_voucher             the same among those without
--   difference                        the first share minus the second. 0.01 is one
--                                     percentage point.
--   difference_lowest, difference_highest
--                                     the range in which the true difference lies with 95
--                                     percent confidence
--
-- The range of the difference is Newcombe's, built from the ranges of the two shares in
-- discount_readout. Write p1, l1 and u1 for the share with a voucher and the two ends of
-- its range, and p0, l0 and u0 for the share without. Then the range runs from
-- (p1 - p0) - sqrt((p1 - l1)^2 + (u0 - p0)^2) to (p1 - p0) + sqrt((u1 - p1)^2 + (p0 - l0)^2).
-- docs/decisions.md says why this one was chosen.
--
-- Where discount_readout says nothing about a group, because of the rule on small groups or
-- because nobody is in it, this table says nothing about the part.
with readout as (
    select * from {{ ref('discount_readout') }}
),

with_voucher as (
    select * from readout
    where group_order = 1
),

without_voucher as (
    select * from readout
    where group_order = 2
)

select
    with_voucher.part_order,
    with_voucher.part,
    with_voucher.customers + without_voucher.customers as customers,
    with_voucher.customers / nullif(with_voucher.customers + without_voucher.customers, 0)
        as share_of_customers_with_voucher,
    with_voucher.share_responded as share_with_voucher,
    without_voucher.share_responded as share_without_voucher,
    with_voucher.share_responded - without_voucher.share_responded as difference,
    with_voucher.share_responded - without_voucher.share_responded - sqrt(
        power(with_voucher.share_responded - with_voucher.share_lowest, 2)
        + power(without_voucher.share_highest - without_voucher.share_responded, 2)
    ) as difference_lowest,
    with_voucher.share_responded - without_voucher.share_responded + sqrt(
        power(with_voucher.share_highest - with_voucher.share_responded, 2)
        + power(without_voucher.share_responded - without_voucher.share_lowest, 2)
    ) as difference_highest
from with_voucher
inner join without_voucher
    on with_voucher.part_order = without_voucher.part_order
