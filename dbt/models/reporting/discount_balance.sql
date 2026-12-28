-- Stage 3, step 3.1: are the two groups of the random part alike?
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022), and docs/data_card.md has the source.
--
-- In the random part chance decided who got a voucher. If that is so, the customers with a
-- voucher and those without should be alike in everything that was known of them, apart
-- from chance. The files hold 83 facts about each customer, in the columns f0 to f82. The
-- authors do not say what a fact means, nor when it was measured. This table compares the
-- two groups fact by fact. One row per fact, 83 in all.
--
--   different_values                 how many different values the fact takes among all
--                                    customers of the random part. A fact with one value
--                                    only cannot differ between the groups.
--   standardised_difference          the average of the fact among the customers with a
--                                    voucher, minus the average among those without,
--                                    divided by how far the values of the fact spread
--                                    (the square root of the mean of the two variances).
--                                    It has no unit, so facts on any scale can be set next
--                                    to each other. Rounded to six places.
--   difference_in_standard_errors    the same difference of the two averages, divided by
--                                    what chance alone would make of it at these group
--                                    sizes (the square root of the two variances, each
--                                    divided by the size of its group, added up). Beyond
--                                    1.96 in either direction is more than chance gives in
--                                    95 of 100 draws. Rounded to four places.
--
-- A fact whose values do not spread at all in either group has neither figure: there is
-- nothing to divide by. That is decided by counting the different values in each group,
-- and not by a spread of zero, because a spread worked out from decimal numbers can miss
-- zero by a hair.
--
-- The averages are averages of decimal numbers, and BigQuery adds decimal numbers in
-- another order on every build. So their last digits can differ from build to build. The
-- two figures are rounded for that reason, and nothing here is sorted, ranked or cut by
-- them.
--
-- The rule on small groups (docs/decisions.md): if one of the two groups has 1 to 9
-- customers, the table says nothing about any fact.
with facts as (
    {% for number in range(var('voucher_test_facts')) -%}
    select
        {{ number + 1 }} as fact_order,
        got_voucher,
        f{{ number }} as value_of_the_fact
    from {{ ref('stg_voucher_random') }}
    {{ "union all" if not loop.last else "" }}
    {% endfor -%}
),

-- One row per fact: what it looks like in each of the two groups.
by_fact as (
    select
        fact_order,
        count(distinct value_of_the_fact) as different_values,
        count(distinct case when got_voucher = 1 then value_of_the_fact end)
            as different_values_with_voucher,
        count(distinct case when got_voucher = 0 then value_of_the_fact end)
            as different_values_without_voucher,
        count(case when got_voucher = 1 then 1 end) as customers_with_voucher,
        count(case when got_voucher = 0 then 1 end) as customers_without_voucher,
        avg(case when got_voucher = 1 then value_of_the_fact end) as average_with_voucher,
        avg(case when got_voucher = 0 then value_of_the_fact end) as average_without_voucher,
        var_samp(case when got_voucher = 1 then value_of_the_fact end)
            as variance_with_voucher,
        var_samp(case when got_voucher = 0 then value_of_the_fact end)
            as variance_without_voucher
    from facts
    group by fact_order
),

-- Every fact has its row, also when the random part holds nobody.
all_facts as (
    {% for number in range(var('voucher_test_facts')) -%}
    select
        {{ number + 1 }} as fact_order,
        'f{{ number }}' as fact
    {{ "union all" if not loop.last else "" }}
    {% endfor -%}
),

side_by_side as (
    select
        all_facts.fact_order,
        all_facts.fact,
        by_fact.different_values,
        (
            by_fact.different_values_with_voucher > 1
            or by_fact.different_values_without_voucher > 1
        ) as the_values_spread,
        by_fact.average_with_voucher - by_fact.average_without_voucher
            as difference_of_the_averages,
        sqrt((by_fact.variance_with_voucher + by_fact.variance_without_voucher) / 2) as spread,
        sqrt(
            by_fact.variance_with_voucher / nullif(by_fact.customers_with_voucher, 0)
            + by_fact.variance_without_voucher / nullif(by_fact.customers_without_voucher, 0)
        ) as standard_error,
        (
            coalesce(by_fact.customers_with_voucher, 0) = 0
            or by_fact.customers_with_voucher >= {{ var('smallest_group') }}
        )
        and (
            coalesce(by_fact.customers_without_voucher, 0) = 0
            or by_fact.customers_without_voucher >= {{ var('smallest_group') }}
        ) as is_shown
    from all_facts
    left join by_fact
        on all_facts.fact_order = by_fact.fact_order
)

select
    fact_order,
    fact,
    case when is_shown then different_values end as different_values,
    case
        when is_shown and the_values_spread
            then round(difference_of_the_averages / nullif(spread, 0), 6)
    end as standardised_difference,
    case
        when is_shown and the_values_spread
            then round(difference_of_the_averages / nullif(standard_error, 0), 4)
    end as difference_in_standard_errors
from side_by_side
