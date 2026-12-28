-- discount_readout counts the customers of the voucher test group by group. This check
-- counts them a second time, straight from the two raw tables, where every value is still
-- the text of the file. It returns a row for everything that cannot be right:
--
--   the table does not have exactly its four rows: each part with each group, once, under
--   its own names
--   a count of a group is not what the raw table holds
--   a row that would count 1 to 9 customers says something, or a row that may be shown
--   has an empty count
--
-- The two groups of a part hold every row of its raw table between them: two checks on the
-- raw columns make sure that is_treat and label are never empty and hold nothing but 1 and
-- 0.
with raw_rows as (
    select
        1 as part_order,
        is_treat,
        label
    from {{ source('voucher_test', 'random_part') }}
    union all
    select
        2 as part_order,
        is_treat,
        label
    from {{ source('voucher_test', 'targeted_part') }}
),

counted as (
    select
        part_order,
        case when is_treat in ('1', '1.0') then 1 else 2 end as group_order,
        count(*) as customers,
        sum(case when label in ('1', '1.0') then 1 else 0 end) as customers_who_responded
    from raw_rows
    group by part_order, case when is_treat in ('1', '1.0') then 1 else 2 end
),

expected as (
    select
        1 as part_order,
        'Random part' as part,
        1 as group_order,
        'With a voucher' as voucher_group
    union all
    select
        1 as part_order,
        'Random part' as part,
        2 as group_order,
        'Without a voucher' as voucher_group
    union all
    select
        2 as part_order,
        'Targeted part' as part,
        1 as group_order,
        'With a voucher' as voucher_group
    union all
    select
        2 as part_order,
        'Targeted part' as part,
        2 as group_order,
        'Without a voucher' as voucher_group
),

second_count as (
    select
        expected.part_order,
        expected.part,
        expected.group_order,
        expected.voucher_group,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_who_responded, 0) as customers_who_responded
    from expected
    left join counted
        on
            expected.part_order = counted.part_order
            and expected.group_order = counted.group_order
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
        ) as may_be_shown
    from second_count
),

readout as (
    select * from {{ ref('discount_readout') }}
)

select
    coalesce(with_the_rule.part_order, readout.part_order) as part_order,
    coalesce(with_the_rule.group_order, readout.group_order) as group_order
from with_the_rule
full join readout
    on
        with_the_rule.part_order = readout.part_order
        and with_the_rule.group_order = readout.group_order
        and with_the_rule.part = readout.part
        and with_the_rule.voucher_group = readout.voucher_group
where
    with_the_rule.part_order is null
    or readout.part_order is null
    or (
        with_the_rule.may_be_shown
        and (
            readout.customers is null
            or readout.customers != with_the_rule.customers
            or readout.customers_who_responded is null
            or readout.customers_who_responded != with_the_rule.customers_who_responded
        )
    )
    or (
        not with_the_rule.may_be_shown
        and (
            readout.customers is not null
            or readout.customers_who_responded is not null
            or readout.share_responded is not null
            or readout.share_lowest is not null
            or readout.share_highest is not null
        )
    )

union all

select
    part_order,
    group_order
from readout
group by part_order, group_order
having count(*) > 1
