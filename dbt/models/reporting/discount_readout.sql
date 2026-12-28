-- Stage 3, step 3.1: the read-out of the voucher test, group by group.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022): some customers got a voucher and some did not, and the files say
-- who responded. docs/data_card.md has the source. The project only reads those published
-- results.
--
-- One row per part of the test and per group, four in all.
--
--   Random part      chance decided who got a voucher. This is the test itself: here the
--                    two groups differ in nothing but the voucher, apart from chance.
--   Targeted part    the shop chose who got a voucher. It is shown next to the random part
--                    to see what a comparison without chance would have said.
--
--   customers                  how many customers are in the group. One row of a file
--                              counts as one customer.
--   customers_who_responded    how many of them responded. The authors do not say what
--                              counts as a response.
--   share_responded            the second as a share of the first
--   share_lowest, share_highest
--                              the range in which the true share lies with 95 percent
--                              confidence
--
-- The range is the Wilson score interval. For a share p of n customers and the number z
-- that belongs to 95 percent (dbt_project.yml), its middle is (p + z*z/(2n)) / (1 + z*z/n),
-- and it reaches z * sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n) to each side. Unlike the
-- simplest range, it never leaves the space between 0 and 1 and it also works for a small
-- share. docs/decisions.md says why this one was chosen.
--
-- A group that nobody is in keeps its row, with a count of nobody and no share.
--
-- The rule on small groups (docs/decisions.md): a row says nothing if it would count 1 to 9
-- customers. That holds for the customers of the group, for those who responded, and for
-- those who did not, because the last number is the first minus the second.
{% set z = var('z_of_95_percent') %}

with customers as (
    select
        1 as part_order,
        got_voucher,
        responded
    from {{ ref('stg_voucher_random') }}
    union all
    select
        2 as part_order,
        got_voucher,
        responded
    from {{ ref('stg_voucher_targeted') }}
),

counted as (
    select
        part_order,
        got_voucher,
        count(*) as customers,
        sum(responded) as customers_who_responded
    from customers
    group by part_order, got_voucher
),

parts as (
    select
        1 as part_order,
        'Random part' as part
    union all
    select
        2 as part_order,
        'Targeted part' as part
),

voucher_groups as (
    select
        1 as group_order,
        'With a voucher' as voucher_group,
        1 as got_voucher
    union all
    select
        2 as group_order,
        'Without a voucher' as voucher_group,
        0 as got_voucher
),

-- Every part and every group has its row, also a group that nobody is in.
all_groups as (
    select
        parts.part_order,
        parts.part,
        voucher_groups.group_order,
        voucher_groups.voucher_group,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_who_responded, 0) as customers_who_responded
    from parts
    cross join voucher_groups
    left join counted
        on
            parts.part_order = counted.part_order
            and voucher_groups.got_voucher = counted.got_voucher
),

with_the_rule as (
    select
        *,
        (customers = 0 or customers >= {{ var('smallest_group') }})
        and (
            customers_who_responded = 0
            or customers_who_responded >= {{ var('smallest_group') }}
        )
        and (
            customers - customers_who_responded = 0
            or customers - customers_who_responded >= {{ var('smallest_group') }}
        ) as is_shown
    from all_groups
),

-- The share, and the two pieces of its range: the middle and how far it reaches.
with_the_range as (
    select
        *,
        customers_who_responded / nullif(customers, 0) as share_responded,
        (
            customers_who_responded / nullif(customers, 0)
            + {{ z }} * {{ z }} / nullif(2 * customers, 0)
        ) / (1 + {{ z }} * {{ z }} / nullif(customers, 0)) as middle,
        {{ z }} * sqrt(
            (customers_who_responded / nullif(customers, 0))
            * (1 - customers_who_responded / nullif(customers, 0))
            / nullif(customers, 0)
            + {{ z }} * {{ z }} / nullif(4.0 * customers * customers, 0)
        ) / (1 + {{ z }} * {{ z }} / nullif(customers, 0)) as reach
    from with_the_rule
)

select
    part_order,
    part,
    group_order,
    voucher_group,
    case when is_shown then customers end as customers,
    case when is_shown then customers_who_responded end as customers_who_responded,
    case when is_shown then share_responded end as share_responded,
    -- If nobody responded, or everybody, the range ends at 0 or at 1. The last digit of a
    -- decimal number can fall a hair outside there, so it is put back. A group
    -- that nobody is in has no range: "customers > 0" says so in every warehouse, because
    -- they do not agree on what the larger of a number and nothing is.
    case when is_shown and customers > 0 then greatest(middle - reach, 0) end as share_lowest,
    case when is_shown and customers > 0 then least(middle + reach, 1) end as share_highest
from with_the_range
