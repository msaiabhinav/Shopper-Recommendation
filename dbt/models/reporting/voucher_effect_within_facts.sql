-- Stage 3, step 3.2: the effect of the voucher worked out a second time, among customers
-- who are alike in the facts that differ most between the two groups of the test.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). docs/data_card.md has the source.
--
-- Step 3.1 found that the voucher raised the response, and a caution with it: a few facts
-- differ between the customers with a voucher and those without by far more than chance
-- gives. One reading of that: the two groups were not alike before the vouchers went out,
-- and a part of the difference in the response comes from that. This table looks at that
-- reading. It decides nothing.
--
-- The facts in the setting voucher_facts_held_fixed are the ones that lay furthest out in
-- step 3.1. The customers are put in cells: one cell for each combination of values of
-- those facts. Inside a cell the customers with a voucher and those without are alike in
-- these facts. The effect is worked out in each cell, and the cells are put together, each
-- weighted with its share of the customers.
--
-- One row, about the random part of the test.
--
--   facts_held_fixed       how many facts make the cells
--   cells                  how many combinations of their values there are
--   cells_compared         how many of them hold both customers with a voucher and
--                          customers without. Only those can be compared.
--   customers              the customers of the random part
--   customers_left_out     the customers of the cells that cannot be compared
--   difference             the share who responded with a voucher minus the share without,
--                          inside the cells, weighted by the customers of each cell
--   difference_lowest, difference_highest
--                          its range: Newcombe's range of each cell, and the cells put
--                          together by squaring and adding
--
-- How to read it. If the facts were known before the vouchers went out, this difference is
-- the fairer one: it compares like with like. If they were measured afterwards, the voucher
-- itself may have moved them, and holding them fixed takes away a part of what the voucher
-- did, or adds to it. The files do not say which is the case.
--
-- A sum of decimal numbers can differ in its last digits from one build to the next,
-- because the warehouse adds in another order. So the three figures are rounded to eight
-- places. Nothing is sorted, ranked or cut by them.
--
-- The rule on small groups (docs/decisions.md): a count of 1 to 9 customers is left empty.
{% set facts = [] %}
{% for number in var('voucher_facts_held_fixed') %}
    {% do facts.append('f' ~ number) %}
{% endfor %}

with customers as (
    select
        got_voucher,
        responded,
        {{ facts | join(', ') }}
    from {{ ref('stg_voucher_random') }}
),

cells as (
    select
        {{ facts | join(', ') }},
        sum(got_voucher) as with_voucher,
        sum(got_voucher * responded) as with_voucher_responded,
        sum(1 - got_voucher) as without_voucher,
        sum((1 - got_voucher) * responded) as without_voucher_responded
    from customers
    group by {{ facts | join(', ') }}
),

all_cells as (
    select
        count(*) as cells,
        coalesce(sum(with_voucher + without_voucher), 0) as customers,
        coalesce(
            sum(
                case
                    when with_voucher = 0 or without_voucher = 0
                        then with_voucher + without_voucher
                    else 0
                end
            ),
            0
        ) as customers_left_out
    from cells
),

-- The cells that can be compared, each with its two shares and their ranges.
compared as (
    select
        with_voucher + without_voucher as customers,
        with_voucher_responded / nullif(with_voucher, 0) as share_with,
        {{ wilson_lowest('with_voucher_responded', 'with_voucher') }} as lowest_with,
        {{ wilson_highest('with_voucher_responded', 'with_voucher') }} as highest_with,
        without_voucher_responded / nullif(without_voucher, 0) as share_without,
        {{ wilson_lowest('without_voucher_responded', 'without_voucher') }} as lowest_without,
        {{ wilson_highest('without_voucher_responded', 'without_voucher') }} as highest_without
    from cells
    where with_voucher > 0 and without_voucher > 0
),

-- Each cell counts with its customers. The sums are divided by all compared customers
-- below, which turns the customers of a cell into its weight.
put_together as (
    select
        count(*) as cells_compared,
        sum(customers) as customers_compared,
        sum(customers * (share_with - share_without)) as weighted_difference,
        sum(
            power(customers, 2) * (
                power(share_with - lowest_with, 2) + power(highest_without - share_without, 2)
            )
        ) as weighted_reach_down,
        sum(
            power(customers, 2) * (
                power(highest_with - share_with, 2) + power(share_without - lowest_without, 2)
            )
        ) as weighted_reach_up
    from compared
)

select
    1 as part_order,
    'Random part' as part,
    {{ facts | length }} as facts_held_fixed,
    all_cells.cells,
    put_together.cells_compared,
    case when {{ may_be_said('all_cells.customers') }} then all_cells.customers end as customers,
    case
        when
            {{ may_be_said('all_cells.customers') }}
            and {{ may_be_said('all_cells.customers_left_out') }}
            then all_cells.customers_left_out
    end as customers_left_out,
    round(
        put_together.weighted_difference / nullif(put_together.customers_compared, 0), 8
    ) as difference,
    round(
        (
            put_together.weighted_difference
            - sqrt(put_together.weighted_reach_down)
        ) / nullif(put_together.customers_compared, 0),
        8
    ) as difference_lowest,
    round(
        (
            put_together.weighted_difference
            + sqrt(put_together.weighted_reach_up)
        ) / nullif(put_together.customers_compared, 0),
        8
    ) as difference_highest
from all_cells
cross join put_together
