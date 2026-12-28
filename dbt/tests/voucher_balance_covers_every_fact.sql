-- discount_balance compares the two groups of the random part of the voucher test in each
-- of the 83 facts about a customer. This check makes sure that the table has every fact
-- once and that the figures of a fact fit together. It returns a row for every fact where
-- something cannot be right:
--
--   a fact of the files is missing from the table, stands there twice, or has another
--   name or another place than in the files (f0 is the first, f82 the last)
--   one of the two figures of a fact is empty and the other is not: both are empty exactly
--   when the values of the fact do not spread in either group
--   the two figures point in opposite directions, though both divide the same difference
--   of the two averages by something above zero
--   a fact with one value only has a figure, or a fact is said to take no value at all
with expected as (
    {% for number in range(var('voucher_test_facts')) -%}
    select
        {{ number + 1 }} as fact_order,
        'f{{ number }}' as fact
    {{ "union all" if not loop.last else "" }}
    {% endfor -%}
),

balance as (
    select * from {{ ref('discount_balance') }}
)

select coalesce(expected.fact_order, balance.fact_order) as fact_order
from expected
full join balance
    on
        expected.fact_order = balance.fact_order
        and expected.fact = balance.fact
where
    expected.fact_order is null
    or balance.fact_order is null
    or (balance.standardised_difference is null)
    != (balance.difference_in_standard_errors is null)
    or (balance.standardised_difference > 0 and balance.difference_in_standard_errors < 0)
    or (balance.standardised_difference < 0 and balance.difference_in_standard_errors > 0)
    or (balance.different_values = 1 and balance.standardised_difference is not null)
    or balance.different_values < 1

union all

select fact_order
from balance
group by fact_order
having count(*) > 1
