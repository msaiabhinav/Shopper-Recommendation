-- discount_effect says what the voucher changed in each part of the voucher test: the
-- difference of the two shares who responded, with its range. This check works every
-- figure out a second time from the four rows of discount_readout. It returns a row for
-- every part where something cannot be right:
--
--   the table does not have exactly its two rows, each part once, under its own name
--   the customers of the part are not the customers of its two groups, or the share with a
--   voucher is not what they give
--   a share is not the share of its group, or the difference is not the one minus the other
--   an end of the range is not where the rule of the range puts it (Newcombe's range, from
--   the ranges of the two shares)
--   the range does not hold its difference, or it is wider than the two ranges of the
--   shares allow: the difference can never be smaller than the lowest share with a voucher
--   minus the highest share without, nor larger than the highest with minus the lowest
--   without
--   a figure is shown although discount_readout says nothing about one of the groups
with readout as (
    select * from {{ ref('discount_readout') }}
),

second_count as (
    select
        with_voucher.part_order,
        with_voucher.part,
        with_voucher.customers + without_voucher.customers as customers,
        with_voucher.customers / nullif(with_voucher.customers + without_voucher.customers, 0)
            as share_of_customers_with_voucher,
        with_voucher.share_responded as share_with_voucher,
        without_voucher.share_responded as share_without_voucher,
        with_voucher.share_lowest as lowest_with_voucher,
        with_voucher.share_highest as highest_with_voucher,
        without_voucher.share_lowest as lowest_without_voucher,
        without_voucher.share_highest as highest_without_voucher
    from readout as with_voucher
    inner join readout as without_voucher
        on with_voucher.part_order = without_voucher.part_order
    where with_voucher.group_order = 1 and without_voucher.group_order = 2
),

with_the_range as (
    select
        *,
        share_with_voucher - share_without_voucher as difference,
        share_with_voucher - share_without_voucher - sqrt(
            power(share_with_voucher - lowest_with_voucher, 2)
            + power(highest_without_voucher - share_without_voucher, 2)
        ) as difference_lowest,
        share_with_voucher - share_without_voucher + sqrt(
            power(highest_with_voucher - share_with_voucher, 2)
            + power(share_without_voucher - lowest_without_voucher, 2)
        ) as difference_highest
    from second_count
),

effect as (
    select * from {{ ref('discount_effect') }}
)

select coalesce(with_the_range.part_order, effect.part_order) as part_order
from with_the_range
full join effect
    on
        with_the_range.part_order = effect.part_order
        and with_the_range.part = effect.part
where
    with_the_range.part_order is null
    or effect.part_order is null
    -- A figure is there on one side only.
    or (with_the_range.customers is null) != (effect.customers is null)
    or (with_the_range.share_of_customers_with_voucher is null)
    != (effect.share_of_customers_with_voucher is null)
    or (with_the_range.share_with_voucher is null) != (effect.share_with_voucher is null)
    or (with_the_range.share_without_voucher is null) != (effect.share_without_voucher is null)
    or (with_the_range.difference is null) != (effect.difference is null)
    or (with_the_range.difference_lowest is null) != (effect.difference_lowest is null)
    or (with_the_range.difference_highest is null) != (effect.difference_highest is null)
    -- A figure is another one.
    or with_the_range.customers != effect.customers
    or abs(
        with_the_range.share_of_customers_with_voucher - effect.share_of_customers_with_voucher
    ) > 1e-12
    or abs(with_the_range.share_with_voucher - effect.share_with_voucher) > 1e-12
    or abs(with_the_range.share_without_voucher - effect.share_without_voucher) > 1e-12
    or abs(with_the_range.difference - effect.difference) > 1e-12
    or abs(with_the_range.difference_lowest - effect.difference_lowest) > 1e-12
    or abs(with_the_range.difference_highest - effect.difference_highest) > 1e-12
    -- The range and its difference do not fit together.
    or effect.difference_lowest > effect.difference
    or effect.difference_highest < effect.difference
    or effect.difference_lowest
    < with_the_range.lowest_with_voucher - with_the_range.highest_without_voucher - 1e-12
    or effect.difference_highest
    > with_the_range.highest_with_voucher - with_the_range.lowest_without_voucher + 1e-12

union all

select part_order
from effect
group by part_order
having count(*) > 1
